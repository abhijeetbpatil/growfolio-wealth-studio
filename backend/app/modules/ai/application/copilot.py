"""Copilot chat. The model answers from tools that are closures over the requesting user: no tool takes a
user id, so nothing the model (or text injected into its context) says can reach another user's data.

Tools read, or draft a change for the person to confirm (proposals.py). None writes anything: drafts are
stored with the answer and applied only when the person confirms them."""

import asyncio
import inspect
import json
import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any

from agno.models.message import Message
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, ValidationError
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.ai.application import metering, proposals, subjects, whatif
from app.modules.ai.application.facts import fact_sheet
from app.modules.ai.application.proposals import Draft
from app.modules.ai.application.routing import stated_numbers
from app.modules.ai.domain.features import FEATURES
from app.modules.ai.domain.guardrails import RULES, grounded_set, scrub, ungrounded
from app.modules.ai.domain.whatif import Change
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
from app.modules.ai.schemas.explain import SubjectIn
from app.modules.ai.schemas.proposals import ProposalOut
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
    "compare_scenario": "What-if",
}
"""propose_* tools show as "Suggestion"."""

INSTRUCTIONS = [
    *RULES,
    "Use the tools to look up the person's figures before answering; don't guess. Start with "
    "get_financial_overview when unsure which applies.",
    "For projections or what-ifs (SIP growth, EMIs, retirement corpus), call list_calculators once to "
    "find the right one, then run_calculator. Fill inputs from their figures where you can and say which "
    "assumptions you used.",
    "For a what-if on one of their goals or their tax ('what if I retire at 57', 'what if I add 50k to "
    "NPS'), use compare_scenario: it works out the figures before and after. Only values they stated are "
    "used; never work one out yourself.",
    "Keep answers short and concrete: lead with the answer, then the figures behind it. Plain text, "
    "short paragraphs or '-' lists, no tables or headings.",
    "When the person asks you to set up or change a goal, a net-worth item or a holding, save a calculator "
    "result as a plan, or save a tax plan, use the matching propose_ tool (at most three per answer). It "
    "only drafts the change: they see it as a card to confirm or dismiss, so say it's ready to confirm, "
    "never that it's done. Use ids from the get_ tools for changes. Only propose what they asked for or "
    "clearly agreed to.",
    "You can't delete anything, move money, buy, change roles or edit the profile; say where in the app "
    "they can do it.",
    "If the person is asking from a page, its figures are in the context: answer about those first.",
    "If that page is a Smart Pick they bought, answer from its research notes and say when the notes don't "
    "cover something. Never say whether to buy more of it, sell it or hold it; point them to a "
    "SEBI-registered adviser for that.",
]


def _label(tool: str) -> str:
    return "Suggestion" if tool.startswith("propose_") else TOOL_LABELS.get(tool, "Other")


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


def _problems(e: ValidationError | RequestValidationError) -> list[str]:
    skip = ("body", "inputs")
    return [f"{'.'.join(str(x) for x in err['loc'] if x not in skip)}: {err['msg']}" for err in e.errors()]


def _money(v: float | None) -> str | None:
    return None if v is None else str(v)


def tools_for(
    session: AsyncSession, user: CurrentUser, drafts: list[Draft] | None = None, question: str = ""
) -> list[Callable[..., Any]]:
    """Tools bound to `user`: read-only lookups, and propose tools that add to `drafts` (nothing is
    written). Agno may run tool calls in parallel; one session can't, so a lock serialises database reads.
    `question` is the person's message: a what-if uses only the figures it states."""
    lock = asyncio.Lock()
    found: list[Draft] = [] if drafts is None else drafts

    async def _propose(make: Callable[[], Draft | Awaitable[Draft]]) -> str:
        if len(found) >= proposals.MAX_PER_ANSWER:
            return _dump({"error": f"At most {proposals.MAX_PER_ANSWER} suggestions per answer."})
        try:
            async with lock:
                made = make()
                d = await made if inspect.isawaitable(made) else made
        except (ValidationError, RequestValidationError) as e:
            return _dump({"error": "invalid values", "problems": _problems(e)})
        except AppError as e:
            return _dump({"error": e.message})
        found.append(d)
        return _dump(
            {"proposed": d.title, "status": "Waiting for the person to confirm. Nothing has changed."}
        )

    async def _change(kind: str, raw_id: str, noun: str, values: dict[str, Any]) -> str:
        def make() -> Awaitable[Draft]:
            try:
                target = uuid.UUID(raw_id)
            except ValueError:
                raise NotFound(f"{noun} not found") from None
            return proposals.draft_update(session, user, kind, target, values)

        return await _propose(make)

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
                "items": _rows(nw.items, {"id", "kind", "category", "name", "amount"}),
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
                        "id",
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
        return _dump(_rows(gl, set(type(gl[0]).model_fields) - {"notes", "updated_at"} if gl else set()))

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

    async def compare_scenario(subject: str, changes: list[dict[str, Any]], subject_id: str = "") -> str:
        """Works out what would happen if some of the person's figures changed, beside how things are now.
        subject: goal (subject_id from get_goals) or tax (subject_id: the financial year, blank for the
        current one). changes: [{"field": ..., "value": ..., "mode": "set" or "add"}], with values as the
        person stated them. Goal fields: target_amount, target_date (YYYY-MM-DD), target_age,
        monthly_contribution, current_amount, expected_return_pct. Tax fields: the inputs get_tax_plan
        shows. For a calculator, run_calculator twice instead."""
        if subject not in ("goal", "tax"):
            return _dump({"error": "subject must be goal or tax"})
        try:
            asked = [
                Change(str(c["field"]), str(c["value"]), "add" if c.get("mode") == "add" else "set")
                for c in changes
            ]
            async with lock:
                sc = await whatif.load(session, user, SubjectIn(kind=subject, id=subject_id or None))
                baseline = sc.run({})
        except (KeyError, TypeError):
            return _dump({"error": "each change needs a field and a value"})
        except (ValidationError, AppError) as e:
            return _dump({"error": e.message if isinstance(e, AppError) else "invalid subject"})
        t, dropped = whatif.tried(sc, baseline, "What if", asked, stated_numbers(question, {}))
        return _dump(
            {
                "subject": sc.title,
                "now": [{"label": d.label, "value": d.value} for d in baseline],
                "what_if": [{"label": c.label, "value": c.value, "change": c.change} for c in t.figures]
                if t
                else None,
                "changed": t.changed if t else {},
                "left_out": dropped,
            }
        )

    async def propose_new_goal(
        goal_type: str,
        name: str,
        target_amount: float,
        target_date: str,
        current_amount: float = 0,
        monthly_contribution: float = 0,
    ) -> str:
        """Drafts a new goal for the person to confirm. goal_type: emergency_fund, retirement,
        child_education, house, car, marriage, travel, wealth_building or other. target_date: YYYY-MM-DD,
        in the future. Amounts in rupees."""
        values = {
            "goal_type": goal_type,
            "name": name,
            "target_amount": _money(target_amount),
            "target_date": target_date,
            "current_amount": _money(current_amount),
            "monthly_contribution": _money(monthly_contribution),
        }
        return await _propose(lambda: proposals.draft_create("goal.create", values))

    async def propose_goal_change(
        goal_id: str,
        target_amount: float | None = None,
        target_date: str | None = None,
        monthly_contribution: float | None = None,
    ) -> str:
        """Drafts a change to one of the person's goals (id from get_goals) for them to confirm. Give only
        what changes: target amount, target date (YYYY-MM-DD) or monthly contribution."""
        values = {
            "target_amount": _money(target_amount),
            "target_date": target_date,
            "monthly_contribution": _money(monthly_contribution),
        }
        return await _change("goal.update", goal_id, "Goal", values)

    async def propose_new_net_worth_item(category: str, name: str, amount: float) -> str:
        """Drafts a new asset or loan for the person's net worth, for them to confirm. category as in
        get_net_worth (e.g. cash, fixed_deposit, gold, home_loan, car_loan, credit_card). Amount in
        rupees."""
        values = {"category": category, "name": name, "amount": _money(amount)}
        return await _propose(lambda: proposals.draft_create("net_worth_item.create", values))

    async def propose_net_worth_item_change(
        item_id: str, amount: float | None = None, name: str | None = None
    ) -> str:
        """Drafts a new amount or name for one of the person's net-worth items (id from get_net_worth), for
        them to confirm."""
        values = {"amount": _money(amount), "name": name}
        return await _change("net_worth_item.update", item_id, "Item", values)

    async def propose_new_holding(
        asset_type: str, name: str, amount_invested: float, current_value: float, purchase_date: str
    ) -> str:
        """Drafts a new investment holding for the person to confirm. asset_type as in get_portfolio (e.g.
        mutual_fund, stock, gold). purchase_date: YYYY-MM-DD, not in the future."""
        values = {
            "asset_type": asset_type,
            "name": name,
            "amount_invested": _money(amount_invested),
            "current_value": _money(current_value),
            "purchase_date": purchase_date,
        }
        return await _propose(lambda: proposals.draft_create("holding.create", values))

    async def propose_holding_change(
        holding_id: str, current_value: float | None = None, amount_invested: float | None = None
    ) -> str:
        """Drafts a new current value or invested amount for one of the person's holdings (id from
        get_portfolio), for them to confirm."""
        values = {"current_value": _money(current_value), "amount_invested": _money(amount_invested)}
        return await _change("holding.update", holding_id, "Holding", values)

    async def propose_saved_plan(calculator: str, name: str, inputs: dict[str, Any]) -> str:
        """Drafts saving a calculator run (key and inputs as for run_calculator) as a named plan, for the
        person to confirm."""
        values = {"calculator": calculator, "name": name, "inputs": inputs}
        return await _propose(lambda: proposals.draft_create("plan.create", values))

    async def propose_tax_plan(
        financial_year: str = "", regime: str = "", changes: dict[str, Any] | None = None
    ) -> str:
        """Drafts saving the person's tax plan for a financial year (blank for the current one), for them
        to confirm: the regime (new or old) and/or changed inputs, by the names get_tax_plan shows."""
        return await _propose(
            lambda: proposals.draft_tax(session, user, financial_year, regime or None, changes or {})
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
        compare_scenario,
        propose_new_goal,
        propose_goal_change,
        propose_new_net_worth_item,
        propose_net_worth_item_change,
        propose_new_holding,
        propose_holding_change,
        propose_saved_plan,
        propose_tax_plan,
    ]


def _now() -> datetime:
    return datetime.now(UTC)


def _message_out(m: ChatMessage, found: list[ProposalOut] | None = None) -> MessageOut:
    return MessageOut(
        id=m.id,
        role="assistant" if m.role == "assistant" else "user",
        content=m.content,
        created_at=m.created_at,
        follow_ups=m.meta.get("follow_ups", []),
        tools=m.meta.get("tools", []),
        unverified=m.meta.get("unverified", []),
        usage_id=m.meta.get("usage_id"),
        context=m.meta.get("context"),
        proposals=found or [],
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

    # The page they're asking from, loaded here: figures from the browser are never trusted.
    page = await subjects.load(session, user, body.context) if body.context else None
    question = scrub(body.message)
    asked_at = _now()
    drafts: list[Draft] = []
    a = gateway.agent(
        FEATURE,
        instructions=INSTRUCTIONS,
        tools=tools_for(session, user, drafts, question),
        output_schema=CopilotDraft,
        tool_call_limit=8,
        additional_context=f"The person is asking from this page: {_dump(page.for_model())}"
        if page
        else None,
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
    tools = list(dict.fromkeys(_label(t.tool_name or "") for t in calls))
    sources: list[Any] = [t.result for t in calls] + [question] + [m.content for m in history]
    allowed = grounded_set([*sources, page.for_model()] if page else sources)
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
    meta = {"context": {"kind": body.context.kind, "title": page.title}} if body.context and page else {}
    q = ChatMessage(conversation_id=conv.id, role="user", content=question, meta=meta, created_at=asked_at)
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
    saved = await proposals.save(session, user, drafts, ans.id, usage.id)
    record(
        session,
        "ai.copilot.answered",
        actor_id=user.id,
        tenant_id=user.tenant_id,
        entity_type="ai_conversation",
        entity_id=conv.id,
        data={
            "tools": [t.tool_name for t in calls],
            "unverified": len(unverified),
            "proposals": [p.kind for p in saved],
            "context": body.context.kind if body.context else None,
        },
    )
    await metering.charge(session, user, usage, access.price)
    await session.commit()
    return AskOut(
        conversation=_conversation_out(conv),
        question=_message_out(q),
        answer=_message_out(ans, [proposals.out(p) for p in saved]),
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
    messages = await _messages(session, c.id)
    found = await proposals.for_messages(session, [m.id for m in messages if m.role == "assistant"])
    return ConversationDetail(
        **_conversation_out(c).model_dump(),
        messages=[_message_out(m, found.get(m.id)) for m in messages],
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
