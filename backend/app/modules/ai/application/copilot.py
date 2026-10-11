"""Copilot chat. The model answers from read-only tools that are closures over the requesting user: no tool
takes a user id, so nothing the model (or text injected into its context) says can reach another user's
data or change anything."""

import asyncio
import json
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from agno.models.message import Message
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.ai.application import metering
from app.modules.ai.application.facts import fact_sheet
from app.modules.ai.domain.features import FEATURES
from app.modules.ai.domain.guardrails import RULES, grounded_set, scrub, ungrounded
from app.modules.ai.infrastructure import gateway
from app.modules.ai.infrastructure.models import ChatMessage, Conversation
from app.modules.ai.schemas.ai import (
    AskIn,
    AskOut,
    ConversationDetail,
    ConversationOut,
    CopilotDraft,
    MessageOut,
)
from app.modules.calculators.application.registry import CATALOGUE
from app.modules.calculators.application.service import calculator, run_raw
from app.modules.tax_planner.application import service as tax
from app.modules.tax_planner.domain.rules import current_year
from app.modules.wealth.application import goals, insurance, networth, portfolio
from app.platform.audit.service import record
from app.platform.deps import CurrentUser
from app.platform.rate_limit import hit
from app.shared.errors import AppError, Conflict, NotFound

FEATURE = FEATURES["copilot.chat"]
HISTORY = 12
"""Earlier messages sent with each question."""
MAX_MESSAGES = 200
MAX_CONVERSATIONS = 50
"""Older conversations beyond this are deleted."""

TOOL_LABELS = {
    "get_financial_overview": "Overview",
    "get_net_worth": "Net worth",
    "get_portfolio": "Portfolio",
    "get_goals": "Goals",
    "get_insurance": "Insurance",
    "get_tax_plan": "Tax plan",
    "list_calculators": "Calculators",
    "run_calculator": "Calculator",
}

INSTRUCTIONS = [
    *RULES,
    "Use the tools to look up the person's figures before answering; don't guess. Start with "
    "get_financial_overview when unsure which applies.",
    "For projections or what-ifs (SIP growth, EMIs, retirement corpus, tax under a change), call "
    "list_calculators once to find the right one, then run_calculator. Fill inputs from their figures "
    "where you can and say which assumptions you used.",
    "Keep answers short and concrete: lead with the answer, then the figures behind it. Plain text, "
    "short paragraphs or '-' lists, no tables or headings.",
]


def _dump(value: Any) -> str:
    return json.dumps(value, default=str, separators=(",", ":"))


def _rows(models: list[Any], keep: set[str], names: str = "name") -> list[dict[str, Any]]:
    out = []
    for m in models:
        row = m.model_dump(mode="json", include=keep) if isinstance(m, BaseModel) else dict(m)
        if row.get(names):
            row[names] = scrub(row[names])
        out.append(row)
    return out


def tools_for(session: AsyncSession, user: CurrentUser) -> list[Callable[..., Any]]:
    """Read-only tools bound to `user`. Agno may run tool calls in parallel; one session can't, so a lock
    serialises database reads."""
    lock = asyncio.Lock()

    async def get_financial_overview() -> str:
        """Headline figures across net worth, cash flow, emergency fund, portfolio, goals, insurance and
        this year's tax, plus rule-based health signals. Start here."""
        async with lock:
            data, _ = await fact_sheet(session, user)
        return _dump(data)

    async def get_net_worth() -> str:
        """Assets and loans by category and item, debt ratio, and month-end net worth for the past year."""
        async with lock:
            nw = await networth.get_net_worth(session, user)
            history = await networth.history(session, user, 365)
        monthly: dict[str, Any] = {}
        for s in history:
            monthly[s.as_of.strftime("%Y-%m")] = str(s.net_worth)  # last snapshot of each month wins
        return _dump(
            {
                **nw.model_dump(
                    mode="json", include={"assets", "liabilities", "net_worth", "debt_ratio_pct", "breakdown"}
                ),
                "items": _rows(nw.items, {"kind", "category", "name", "amount"}),
                "net_worth_by_month": monthly,
            }
        )

    async def get_portfolio() -> str:
        """Investments: totals, overall XIRR, allocation by asset type, portfolio observations, and each
        holding's invested amount, value and returns."""
        async with lock:
            pf = await portfolio.get_portfolio(session, user)
        return _dump(
            {
                **pf.model_dump(mode="json", exclude={"holdings"}),
                "holdings": _rows(
                    pf.holdings,
                    {
                        "asset_type",
                        "name",
                        "amount_invested",
                        "current_value",
                        "purchase_date",
                        "gain",
                        "gain_pct",
                        "cagr_pct",
                    },
                ),
            }
        )

    async def get_goals() -> str:
        """Each goal's target, date, saved amount, monthly contribution, projection, shortfall, the monthly
        amount needed to reach it, and whether it's on track."""
        async with lock:
            gl = await goals.list_goals(session, user)
        return _dump(
            _rows(gl, set(type(gl[0]).model_fields) - {"id", "notes", "updated_at"} if gl else set())
        )

    async def get_insurance() -> str:
        """Policies in force (type, insurer, cover, premium, renewal), and cover against what's suggested
        for life and health, with the basis for each suggestion."""
        async with lock:
            ins = await insurance.get_insurance(session, user)
        return _dump(
            {
                "annual_premium": str(ins.annual_premium),
                "cover": _rows(ins.cover, set(type(ins.cover[0]).model_fields) if ins.cover else set()),
                "policies": _rows(
                    ins.policies,
                    {
                        "policy_type",
                        "insurer",
                        "sum_insured",
                        "annual_premium",
                        "end_date",
                        "renewal_status",
                        "days_to_renewal",
                    },
                    names="insurer",
                ),
            }
        )

    async def get_tax_plan(financial_year: str = "") -> str:
        """Income tax under the new and old regimes for a financial year (e.g. "2026-27"; blank for the
        current one), which is lower, ways to pay less, and advance tax due. Uses their saved plan, or
        figures from their profile if they haven't saved one."""
        code = financial_year or current_year(tax.today()).code
        try:
            async with lock:
                plan = await tax.get_plan(session, user, code)
        except AppError as e:
            return _dump({"error": e.message})
        r = plan.report
        return _dump(
            {
                "financial_year": code,
                "saved": plan.saved,
                "chosen_regime": plan.regime,
                "inputs": plan.inputs.model_dump(mode="json"),
                **{
                    k: getattr(r, k).model_dump(
                        mode="json",
                        include={"gross_income", "total_deductions", "total_income", "total_tax"},
                    )
                    | {"effective_rate_pct": str(getattr(r, k).effective_rate_pct)}
                    for k in ("new", "old")
                },
                "lower_regime": r.better,
                "difference": str(r.difference),
                "break_even_deductions": str(r.break_even_deductions),
                "ways_to_pay_less": _rows(r.recommendations, {"title", "detail", "saving", "amount"}),
                "advance_tax": r.advance_tax.model_dump(mode="json"),
            }
        )

    def list_calculators() -> str:
        """Every calculator: key, what it does, and its inputs (name, type, unit, limits) with defaults."""
        return _dump(
            [
                {
                    "key": c.key,
                    "name": c.name,
                    "summary": c.summary,
                    "inputs": [
                        {
                            k: v
                            for k, v in f.model_dump(include={"name", "type", "unit", "min", "max"}).items()
                            if v
                        }
                        for f in c.fields
                    ],
                    "defaults": c.defaults,
                }
                for c in CATALOGUE
            ]
        )

    def run_calculator(key: str, inputs: dict[str, Any]) -> str:
        """Runs a calculator by key. Inputs you leave out take the calculator's defaults. Returns its
        results and notes, or what was wrong with the inputs."""
        try:
            _, result = run_raw(calculator(key), inputs)
        except RequestValidationError as e:
            problems = [f"{'.'.join(map(str, err['loc'][2:]))}: {err['msg']}" for err in e.errors()]
            return _dump({"error": "invalid inputs", "problems": problems})
        except AppError as e:
            return _dump({"error": e.message})
        return _dump(
            {
                "results": [{"label": m.label, "value": m.value, "kind": m.kind} for m in result.metrics],
                "notes": result.notes,
            }
        )

    return [
        get_financial_overview,
        get_net_worth,
        get_portfolio,
        get_goals,
        get_insurance,
        get_tax_plan,
        list_calculators,
        run_calculator,
    ]


def _now() -> datetime:
    return datetime.now(UTC)


def _message_out(m: ChatMessage) -> MessageOut:
    return MessageOut(
        id=m.id,
        role="assistant" if m.role == "assistant" else "user",
        content=m.content,
        created_at=m.created_at,
        follow_ups=m.meta.get("follow_ups", []),
        tools=m.meta.get("tools", []),
        unverified=m.meta.get("unverified", []),
        usage_id=m.meta.get("usage_id"),
    )


def _conversation_out(c: Conversation) -> ConversationOut:
    return ConversationOut(id=c.id, title=c.title, updated_at=c.updated_at)


async def _owned(session: AsyncSession, user: CurrentUser, conversation_id: uuid.UUID) -> Conversation:
    c = await session.get(Conversation, conversation_id)
    if c is None or c.user_id != user.id:
        raise NotFound("Conversation not found")
    return c


async def _messages(
    session: AsyncSession, conversation_id: uuid.UUID, limit: int | None = None
) -> list[ChatMessage]:
    q = select(ChatMessage).where(ChatMessage.conversation_id == conversation_id)
    if limit is None:
        return list(await session.scalars(q.order_by(ChatMessage.created_at, ChatMessage.role.desc())))
    rows = await session.scalars(q.order_by(ChatMessage.created_at.desc()).limit(limit))
    return list(rows)[::-1]


async def ask(session: AsyncSession, user: CurrentUser, body: AskIn) -> AskOut:
    access = await metering.check(session, user, FEATURE.key)
    await hit(f"ai:copilot:{user.id}", limit=30, window_seconds=3600)

    conv = await _owned(session, user, body.conversation_id) if body.conversation_id else None
    history: list[ChatMessage] = []
    if conv is not None:
        count = await session.scalar(
            select(func.count()).select_from(ChatMessage).where(ChatMessage.conversation_id == conv.id)
        )
        if (count or 0) >= MAX_MESSAGES:
            raise Conflict("This conversation is full. Start a new one to keep going.")
        history = await _messages(session, conv.id, HISTORY)

    question = scrub(body.message)
    asked_at = _now()
    a = gateway.agent(
        FEATURE,
        instructions=INSTRUCTIONS,
        tools=tools_for(session, user),
        output_schema=CopilotDraft,
        tool_call_limit=8,
    )
    prompt = [Message(role=m.role, content=m.content) for m in history]
    out, usage = await gateway.run(
        session, user, FEATURE, a, [*prompt, Message(role="user", content=question)]
    )
    draft = (
        out.content
        if isinstance(out.content, CopilotDraft)
        else CopilotDraft.model_validate_json(str(out.content))
    )

    calls = out.tools or []
    tools = list(dict.fromkeys(TOOL_LABELS.get(t.tool_name or "", "Other") for t in calls))
    allowed = grounded_set([t.result for t in calls] + [question] + [m.content for m in history])
    unverified = ungrounded(draft.answer, allowed)

    if conv is None:
        title = question if len(question) <= 80 else question[:79].rstrip() + "…"
        conv = Conversation(user_id=user.id, tenant_id=user.tenant_id, title=title)
        session.add(conv)
        await session.flush()
        keep = (
            select(Conversation.id)
            .where(Conversation.user_id == user.id)
            .order_by(Conversation.updated_at.desc(), Conversation.created_at.desc())
            .limit(MAX_CONVERSATIONS)
        )
        await session.execute(
            delete(Conversation).where(Conversation.user_id == user.id, Conversation.id.not_in(keep))
        )
    conv.updated_at = _now()
    q = ChatMessage(conversation_id=conv.id, role="user", content=question, meta={}, created_at=asked_at)
    ans = ChatMessage(
        conversation_id=conv.id,
        role="assistant",
        content=draft.answer,
        meta={
            "follow_ups": draft.follow_ups,
            "tools": tools,
            "unverified": unverified,
            "usage_id": str(usage.id),
        },
        created_at=_now(),
    )
    session.add_all([q, ans])
    await session.flush()
    record(
        session,
        "ai.copilot.answered",
        actor_id=user.id,
        tenant_id=user.tenant_id,
        entity_type="ai_conversation",
        entity_id=conv.id,
        data={"tools": [t.tool_name for t in calls], "unverified": len(unverified)},
    )
    await metering.charge(session, user, usage, access.price)
    await session.commit()
    return AskOut(
        conversation=_conversation_out(conv),
        question=_message_out(q),
        answer=_message_out(ans),
        charged_inr=usage.charge_inr,
    )


async def list_conversations(session: AsyncSession, user: CurrentUser) -> list[ConversationOut]:
    rows = await session.scalars(
        select(Conversation).where(Conversation.user_id == user.id).order_by(Conversation.updated_at.desc())
    )
    return [_conversation_out(c) for c in rows]


async def get_conversation(
    session: AsyncSession, user: CurrentUser, conversation_id: uuid.UUID
) -> ConversationDetail:
    c = await _owned(session, user, conversation_id)
    return ConversationDetail(
        **_conversation_out(c).model_dump(),
        messages=[_message_out(m) for m in await _messages(session, c.id)],
    )


async def delete_conversation(session: AsyncSession, user: CurrentUser, conversation_id: uuid.UUID) -> None:
    c = await _owned(session, user, conversation_id)
    await session.delete(c)
    record(
        session,
        "ai.conversation.deleted",
        actor_id=user.id,
        tenant_id=user.tenant_id,
        entity_type="ai_conversation",
        entity_id=c.id,
    )
    await session.commit()
