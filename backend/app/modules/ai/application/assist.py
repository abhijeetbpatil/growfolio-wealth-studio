"""AI features for staff: blog drafts, Smart Pick write-ups, audit search and sales questions. Each drafts or
explains; nothing is saved or changed until a person does it through the normal admin screens."""

import asyncio
import json
import re
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from agno.run.agent import RunOutput
from pydantic import BaseModel, ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import REPORT_TZ
from app.modules.ai.application import metering
from app.modules.ai.domain import compliance
from app.modules.ai.domain.access import Access
from app.modules.ai.domain.features import FEATURES
from app.modules.ai.domain.guardrails import ADMIN_RULES, grounded_set, scrub, ungrounded
from app.modules.ai.infrastructure import gateway
from app.modules.ai.infrastructure.models import AIUsage
from app.modules.ai.schemas.admin import (
    AdminQuestionIn,
    AnswerDraft,
    AuditFilters,
    AuditQueryDraft,
    AuditSearchOut,
    FaqSuggestionOut,
    FaqSuggestionsDraft,
    FaqSuggestionsOut,
    FindingOut,
    PickDraft,
    PickDraftIn,
    PickDraftOut,
    PostDraft,
    PostDraftIn,
    PostDraftOut,
    SalesAnswerOut,
)
from app.modules.content.application import faqs, help_search
from app.modules.marketplace.application import sales
from app.platform.audit.models import AuditLog
from app.platform.audit.service import record
from app.platform.deps import CurrentUser
from app.platform.rbac import scoped_tenant
from app.shared.errors import AppError, Conflict

MAX_AUDIT_DAYS = 366
DAILY_SALES_UP_TO = 92
"""Longer ranges leave out the day-by-day figures to keep the model's input small."""
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


@dataclass
class Generated[T]:
    draft: T
    usage: AIUsage
    access: Access
    out: RunOutput


async def _generate[M: BaseModel](
    session: AsyncSession,
    user: CurrentUser,
    key: str,
    schema: type[M],
    instructions: list[str],
    message: str,
    tools: list[Callable[..., Any]] | None = None,
) -> Generated[M]:
    access = await metering.check(session, user, key)
    feature = FEATURES[key]
    a = gateway.agent(
        feature, instructions=instructions, output_schema=schema, tools=tools or [], tool_call_limit=6
    )
    out, usage = await gateway.run(session, user, feature, a, message)
    try:
        draft = (
            out.content if isinstance(out.content, schema) else schema.model_validate_json(str(out.content))
        )
    except ValidationError as e:
        usage.ok, usage.error_code = False, "bad_output"
        await session.commit()
        raise gateway.AIUnavailable("The AI couldn't produce a usable result. Try again.") from e
    return Generated(draft, usage, access, out)


async def _finish(
    session: AsyncSession, user: CurrentUser, g: Generated[Any], action: str, data: dict[str, Any]
) -> None:
    record(
        session,
        action,
        actor_id=user.id,
        tenant_id=user.tenant_id,
        entity_type="ai_usage",
        entity_id=g.usage.id,
        data=data,
    )
    await metering.charge(session, user, g.usage, g.access.price)
    await session.commit()


def _findings(found: list[compliance.Finding]) -> list[FindingOut]:
    return [FindingOut(code=f.code, message=f.message, excerpt=f.excerpt) for f in found]


def _today() -> date:
    return datetime.now(ZoneInfo(REPORT_TZ)).date()


# ---- Blog post draft ------------------------------------------------------------------------

POST_INSTRUCTIONS = [
    *ADMIN_RULES,
    "Draft a blog post for Indian retail readers on the topic given, covering the editor's notes.",
    "Plain, friendly language. Explain terms the first time they appear. Use Markdown headings and "
    "short paragraphs; no tables.",
    "If the post discusses mutual funds, stocks or other market investments, end with: "
    f"{compliance.MARKET_RISK}",
    "Don't invent statistics. Put every fact, figure, tax limit, rate or date you state into "
    "claims_to_verify so an editor checks it before publishing.",
    "tags: up to five short lowercase topics.",
]


async def draft_post(session: AsyncSession, user: CurrentUser, body: PostDraftIn) -> PostDraftOut:
    message = f"<topic>{scrub(body.topic)}</topic>\n<notes>\n{scrub(body.notes) or 'None.'}\n</notes>"
    g = await _generate(session, user, "admin.blog.draft", PostDraft, POST_INSTRUCTIONS, message)
    d = g.draft
    found = compliance.lint_post(f"{d.title}\n{d.summary}\n{d.body}")
    await _finish(session, user, g, "ai.blog.drafted", {"findings": [f.code for f in found]})
    return PostDraftOut(
        draft=d, findings=_findings(found), usage_id=g.usage.id, charged_inr=g.usage.charge_inr
    )


# ---- Smart Pick write-up --------------------------------------------------------------------

PICK_INSTRUCTIONS = [
    *ADMIN_RULES,
    "Write up a Smart Pick for the platform's paid research shelf from the analyst's notes only.",
    "summary: a teaser for the catalogue that says what kind of investment it is and who it suits, "
    "without naming the instrument. thesis: why it fits, from the notes. risks: what could go wrong, "
    "at least one. exit_plan: when to sell, switch or review. horizon: how long to hold.",
    "Use only figures that appear in the notes. Put every fact or figure into claims_to_verify.",
]


async def draft_pick(session: AsyncSession, user: CurrentUser, body: PickDraftIn) -> PickDraftOut:
    notes = scrub(body.notes)
    message = (
        f"<kind>{body.kind.value}</kind>\n<instrument>{scrub(body.instrument)}</instrument>\n"
        f"<notes>\n{notes}\n</notes>"
    )
    g = await _generate(session, user, "admin.pick.draft", PickDraft, PICK_INSTRUCTIONS, message)
    d = g.draft
    text = "\n".join([d.title, d.summary, d.thesis, *d.risks, d.exit_plan, d.horizon])
    found = compliance.lint_pick(text, d.risks, d.exit_plan)
    unverified = ungrounded(text, grounded_set([notes, body.instrument]))
    await _finish(
        session,
        user,
        g,
        "ai.pick.drafted",
        {"findings": [f.code for f in found], "unverified": len(unverified)},
    )
    return PickDraftOut(
        draft=d,
        findings=_findings(found),
        unverified=unverified,
        usage_id=g.usage.id,
        charged_inr=g.usage.charge_inr,
    )


# ---- FAQ suggestions ------------------------------------------------------------------------

FAQ_INSTRUCTIONS = [
    *ADMIN_RULES,
    "Below are questions people asked the help bot that the help pages couldn't answer, numbered, and the "
    "FAQs that already exist. Group the questions by what people actually want to know.",
    "For up to five groups, most asked first, suggest an FAQ: a general question as a reader would ask it, "
    "and a short plain answer for the editor to start from. Skip groups the existing FAQs already cover, "
    "and questions that aren't about using the app or personal finance.",
    "asked: the numbers of the questions in the group. category: an existing section if one fits.",
    "Never put anything that could identify a person into a suggestion: no names, emails, phone numbers, "
    "account numbers or personal amounts.",
    "You don't know how Growfolio works beyond these questions. Put every statement about how the app "
    "works, and every fact, figure or tax rule, into claims_to_verify.",
]
EXAMPLES = 3


async def suggest_faqs(
    session: AsyncSession, user: CurrentUser, tenant_id: uuid.UUID | None
) -> FaqSuggestionsOut:
    open_qs = await help_search.open_questions(session, user, tenant_id)
    if not open_qs:
        raise Conflict("There are no unanswered help questions to work from yet.", code="nothing_to_suggest")
    existing = await faqs.admin_list(session, user, tenant_id)
    numbered = [{"n": i, "question": scrub(q.question)} for i, q in enumerate(open_qs, 1)]
    known = [{"question": f.question, "section": f.category} for f in existing]
    message = (
        f"<unanswered>\n{json.dumps(numbered, indent=1)}\n</unanswered>\n"
        f"<existing_faqs>\n{json.dumps(known, indent=1)}\n</existing_faqs>"
    )
    g = await _generate(session, user, "admin.faq.suggest", FaqSuggestionsDraft, FAQ_INSTRUCTIONS, message)

    out = []
    for s in g.draft.suggestions:
        covered = [open_qs[i - 1] for i in dict.fromkeys(s.asked) if 1 <= i <= len(open_qs)]
        if not covered:  # a suggestion must come from real questions
            continue
        # Scrubbed again: the questions were, but a model can still write an identifier back out.
        question, answer = scrub(s.question), scrub(s.answer)
        out.append(
            FaqSuggestionOut(
                question=question,
                answer=answer,
                category=scrub(s.category) if s.category else None,
                question_ids=[q.id for q in covered],
                examples=[scrub(q.question) for q in covered[:EXAMPLES]],
                claims_to_verify=s.claims_to_verify,
                findings=_findings(compliance.language(f"{question}\n{answer}")),
            )
        )
    out.sort(key=lambda x: -len(x.question_ids))
    await _finish(
        session,
        user,
        g,
        "ai.faqs.suggested",
        {"questions": len(open_qs), "suggestions": len(out), "dropped": len(g.draft.suggestions) - len(out)},
    )
    return FaqSuggestionsOut(suggestions=out, usage_id=g.usage.id, charged_inr=g.usage.charge_inr)


# ---- Audit search ---------------------------------------------------------------------------

AUDIT_INSTRUCTIONS = [
    *ADMIN_RULES,
    "Turn the staff member's question about the audit log into filters. You only choose filters; you "
    "never see or describe log entries.",
    "action: one action from the list, or a group prefix ending in '.' such as 'wallet.'. Leave it empty "
    "if none fits. actor: part of the email of the person who acted; if the question names an email it "
    "appears as [email], so use [email]. start and end: dates (YYYY-MM-DD) when the question gives a "
    "period, worked out from today's date.",
]


def _valid_filters(d: AuditQueryDraft, known: list[str], emails: list[str]) -> tuple[AuditFilters, list[str]]:
    """Keeps only what the audit list endpoint accepts and that can match something."""
    dropped = []
    action = d.action.strip() if d.action else None
    if action and not (
        action in known or (action.endswith(".") and any(k.startswith(action) for k in known))
    ):
        dropped.append(f"action “{action}” isn't in the log")
        action = None
    actor = d.actor.strip() if d.actor else None
    if actor == "[email]":
        actor = emails[0] if emails else None
    elif actor and "[" in actor:
        dropped.append("an actor that couldn't be read")
        actor = None
    start, end = d.start, d.end
    if start and end and start > end:
        dropped.append("dates in the wrong order")
        start = end = None
    if start and end and (end - start).days >= MAX_AUDIT_DAYS:
        dropped.append(f"a range longer than {MAX_AUDIT_DAYS} days")
        start = None
    return AuditFilters(action=action, actor=actor, start=start, end=end), dropped


async def search_audit(session: AsyncSession, user: CurrentUser, body: AdminQuestionIn) -> AuditSearchOut:
    tid = scoped_tenant(user.role, user.tenant_id, None)
    known = list(
        await session.scalars(
            select(AuditLog.action)
            .distinct()
            .where(*([AuditLog.tenant_id == tid] if tid else []))
            .order_by(AuditLog.action)
            .limit(300)
        )
    )
    emails = _EMAIL.findall(body.question)
    message = (
        f"<today>{_today().isoformat()}</today>\n<actions>{', '.join(known)}</actions>\n"
        f"<question>{scrub(body.question)}</question>"
    )
    g = await _generate(session, user, "admin.audit.search", AuditQueryDraft, AUDIT_INSTRUCTIONS, message)
    filters, dropped = _valid_filters(g.draft, known, emails)
    await _finish(
        session,
        user,
        g,
        "ai.audit.searched",
        {"filters": [k for k, v in filters.model_dump().items() if v], "dropped": len(dropped)},
    )
    return AuditSearchOut(
        filters=filters,
        explanation=g.draft.explanation,
        dropped=dropped,
        usage_id=g.usage.id,
        charged_inr=g.usage.charge_inr,
    )


# ---- Sales questions ------------------------------------------------------------------------

SALES_INSTRUCTIONS = [
    *ADMIN_RULES,
    "Answer the staff member's question about Smart Picks sales using the sales tools. Look figures up; "
    "don't guess. Use compare_sales for any change between periods; never work out differences or "
    "percentages yourself.",
    "Revenue is what buyers paid after offers and coupons. Quote amounts as the tools give them.",
    "If the question isn't about sales, say you can only answer questions about sales.",
]

KPIS = ("revenue", "orders", "customers", "items_sold", "average_order", "coupon_discounts")


def change(a: dict[str, Any], b: dict[str, Any]) -> dict[str, dict[str, str | None]]:
    """Each KPI in two periods, with the change from the first to the second and as a percentage."""
    out = {}
    for k in KPIS:
        x, y = Decimal(str(a[k])), Decimal(str(b[k]))
        pct = ((y - x) / x * 100).quantize(Decimal("0.1")) if x else None
        out[k] = {
            "first": str(x),
            "second": str(y),
            "change": str(y - x),
            "change_pct": str(pct) if pct is not None else None,
        }
    return out


def sales_tools(session: AsyncSession, user: CurrentUser) -> list[Callable[..., Any]]:
    """Aggregates only: no customer names or emails ever reach the model. Scoped like the sales report."""
    lock = asyncio.Lock()

    async def _report(start: str, end: str) -> dict[str, Any]:
        async with lock:
            r = await sales.report(session, user, None, date.fromisoformat(start), date.fromisoformat(end))
        data = r.model_dump(mode="json", exclude={"by_recommendation": {"__all__": {"recommendation_id"}}})
        data["by_recommendation"] = data["by_recommendation"][:10]
        if (r.end - r.start).days >= DAILY_SALES_UP_TO:
            del data["by_day"]
        return data

    async def get_sales(start: str, end: str) -> str:
        """Sales between two dates (YYYY-MM-DD, inclusive, at most 366 days): revenue, orders, customers,
        items sold, average order value, coupon discounts, the ten best-selling Smart Picks, and daily
        revenue for ranges up to 92 days."""
        try:
            return json.dumps(await _report(start, end))
        except (ValueError, AppError) as e:
            return json.dumps({"error": getattr(e, "message", "Dates must be YYYY-MM-DD")})

    async def compare_sales(first_start: str, first_end: str, second_start: str, second_end: str) -> str:
        """Headline sales figures for two periods (dates YYYY-MM-DD) side by side, with the change from the
        first period to the second as an amount and a percentage."""
        try:
            a = (await _report(first_start, first_end))["kpis"]
            b = (await _report(second_start, second_end))["kpis"]
        except (ValueError, AppError) as e:
            return json.dumps({"error": getattr(e, "message", "Dates must be YYYY-MM-DD")})
        return json.dumps(change(a, b))

    return [get_sales, compare_sales]


async def ask_sales(session: AsyncSession, user: CurrentUser, body: AdminQuestionIn) -> SalesAnswerOut:
    question = scrub(body.question)
    message = f"<today>{_today().isoformat()}</today>\n<question>{question}</question>"
    g = await _generate(
        session,
        user,
        "admin.sales.ask",
        AnswerDraft,
        SALES_INSTRUCTIONS,
        message,
        tools=sales_tools(session, user),
    )
    calls = g.out.tools or []
    unverified = ungrounded(g.draft.answer, grounded_set([t.result for t in calls] + [question]))
    await _finish(
        session,
        user,
        g,
        "ai.sales.answered",
        {"tools": [t.tool_name for t in calls], "unverified": len(unverified)},
    )
    return SalesAnswerOut(
        answer=g.draft.answer,
        follow_ups=g.draft.follow_ups,
        unverified=unverified,
        usage_id=g.usage.id,
        charged_inr=g.usage.charge_inr,
    )
