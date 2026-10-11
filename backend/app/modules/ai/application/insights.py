"""Dashboard insights. Rule-based signals are always available; when AI is on, a model rewrites them into
a short, prioritised read, which is checked against the user's figures before it's kept.

Paid users get an AI version only when they ask (and pay); unmetered roles also get one automatically on
their first view and from the weekly job."""

import hashlib
import json
import logging
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.ai.application import metering
from app.modules.ai.application.facts import fact_sheet
from app.modules.ai.domain.features import FEATURES
from app.modules.ai.domain.guardrails import RULES, grounded_set, ungrounded
from app.modules.ai.infrastructure import gateway
from app.modules.ai.infrastructure.models import AIInsight
from app.modules.ai.schemas.ai import InsightItemOut, InsightsDraft, InsightsOut
from app.modules.dashboard.domain.signals import ACTION, THRESHOLDS, Facts, Signal, signals
from app.platform.audit.service import record
from app.platform.deps import CurrentUser
from app.platform.rate_limit import hit
from app.platform.rbac import Permission

log = logging.getLogger(__name__)

FEATURE = FEATURES["insights.refresh"]
STALE_AFTER = timedelta(days=7)
REFRESH_TIMEOUT = timedelta(minutes=5)

INSTRUCTIONS = [
    *RULES,
    "Write this person's financial check-in for their dashboard from the figures and signals given.",
    "headline: one plain sentence on where they stand overall. summary: two or three sentences on what "
    "matters most right now.",
    "items: up to six, most urgent first, each about one area. Start from the signals: keep each "
    "signal's tone, explain why it matters for this person, and say what to do next. Merge or skip "
    "signals that say the same thing.",
    "Address the reader as 'you'. No greetings, no markdown, no emoji.",
]


def _now() -> datetime:
    return datetime.now(UTC)


def _hash(facts: Facts) -> str:
    return hashlib.sha256(json.dumps(asdict(facts), default=str, sort_keys=True).encode()).hexdigest()


def rules_payload(sigs: list[Signal]) -> dict[str, Any]:
    act = sum(s.tone == "act" for s in sigs)
    watch = sum(s.tone == "watch" for s in sigs)
    headline = (
        f"{act} {'thing needs' if act == 1 else 'things need'} your attention"
        if act
        else "A few things to keep an eye on"
        if watch
        else "You're in good shape"
    )
    return {
        "headline": headline,
        "summary": "A quick check across your cash flow, savings, debt, investments, goals, insurance and "
        "tax, from the figures you've entered.",
        "items": [{"area": s.area, "tone": s.tone, "title": s.title, "detail": s.message} for s in sigs[:6]],
    }


async def _ai_payload(
    session: AsyncSession, user: CurrentUser, data: dict[str, Any], sigs: list[Signal]
) -> tuple[dict[str, Any], str, int]:
    """Runs the agent, keeps only what's grounded and charges for it. Returns (payload, model, items
    dropped). Raises AIBlocked or AIUnavailable, both free."""
    access = await metering.check(session, user, FEATURE.key)
    a = gateway.agent(FEATURE, instructions=INSTRUCTIONS, output_schema=InsightsDraft)
    message = f"<figures>\n{json.dumps(data, indent=1)}\n</figures>\nWrite the check-in."
    out, usage = await gateway.run(session, user, FEATURE, a, message)
    draft = out.content
    if not isinstance(draft, InsightsDraft):  # Agno hands back text when the schema didn't parse
        draft = InsightsDraft.model_validate_json(str(draft))
    allowed = grounded_set([data, [str(t) for t in THRESHOLDS]])
    fallback = rules_payload(sigs)
    items = [
        i.model_dump()
        for i in draft.items
        if not ungrounded(i.title, allowed) and not ungrounded(i.detail, allowed)
    ]
    dropped = len(draft.items) - len(items)
    if not items:
        raise gateway.AIUnavailable("No usable insights")
    await metering.charge(session, user, usage, access.price)
    return (
        {
            "headline": fallback["headline"] if ungrounded(draft.headline, allowed) else draft.headline,
            "summary": fallback["summary"] if ungrounded(draft.summary, allowed) else draft.summary,
            "items": items,
        },
        a.model.id if a.model else "unknown",
        dropped,
    )


async def _row(session: AsyncSession, user: CurrentUser) -> AIInsight | None:
    return await session.scalar(select(AIInsight).where(AIInsight.user_id == user.id))


def _out(row: AIInsight, current_hash: str) -> InsightsOut:
    p = row.payload
    requested = row.refresh_requested_at
    return InsightsOut(
        source="ai" if row.source == "ai" else "rules",
        headline=p["headline"],
        summary=p["summary"],
        items=[InsightItemOut(**i, action=ACTION[i["area"]]) for i in p["items"]],
        generated_at=row.generated_at,
        stale=row.facts_hash != current_hash,
        # The worker clears the request when it finishes; the timeout covers a worker that never did.
        refreshing=requested is not None and _now() - requested < REFRESH_TIMEOUT,
        ai_enabled=gateway.enabled(),
    )


def _enqueue(user: CurrentUser) -> None:
    from app.worker.tasks import refresh_insights  # the worker imports this module

    refresh_insights.delay(str(user.id))


async def get_insights(session: AsyncSession, user: CurrentUser) -> InsightsOut:
    """Stored insights. Rule-based ones are rebuilt whenever figures change (free); AI ones are kept until
    a refresh, and flagged stale meanwhile. An unmetered user's first view queues an AI version."""
    _, facts = await fact_sheet(session, user)
    h = _hash(facts)
    row = await _row(session, user)
    auto = row is None and await _automatic(session, user)
    if row is None or (row.source == "rules" and row.facts_hash != h):
        if row is None:
            row = AIInsight(user_id=user.id, tenant_id=user.tenant_id)
            session.add(row)
        row.source, row.model, row.facts_hash, row.generated_at = "rules", None, h, _now()
        row.payload = rules_payload(signals(facts))
        if auto:
            row.refresh_requested_at = _now()
        await session.commit()
        if auto:
            _enqueue(user)
    return _out(row, h)


async def _automatic(session: AsyncSession, user: CurrentUser) -> bool:
    if Permission.AI_UNMETERED not in user.permissions:
        return False
    return (await metering.evaluate(session, user, FEATURE.key)).allowed


async def request_refresh(session: AsyncSession, user: CurrentUser) -> InsightsOut:
    """Queues an AI version. Access is checked now so the person hears at once if they can't have one;
    the worker checks again and charges only if the write-up is kept."""
    await metering.check(session, user, FEATURE.key)
    await hit(f"ai:insights:{user.id}", limit=5, window_seconds=3600)
    current = await get_insights(session, user)
    if current.refreshing:
        return current
    row = await _row(session, user)
    assert row is not None  # get_insights created it
    row.refresh_requested_at = _now()
    await session.commit()
    _enqueue(user)
    return current.model_copy(update={"refreshing": True})


async def refresh(session: AsyncSession, user: CurrentUser) -> None:
    """Worker side: write AI insights, or rule-based ones if the model fails. Never raises for AI errors."""
    data, facts = await fact_sheet(session, user)
    sigs = signals(facts)
    try:
        payload, model, dropped = await _ai_payload(session, user, data, sigs)
        source = "ai"
    except (gateway.AIUnavailable, metering.AIBlocked):
        payload, model, dropped, source = rules_payload(sigs), None, 0, "rules"
    row = await _row(session, user)
    if row is None:
        row = AIInsight(user_id=user.id, tenant_id=user.tenant_id)
        session.add(row)
    row.source, row.model, row.payload, row.facts_hash = source, model, payload, _hash(facts)
    row.generated_at, row.refresh_requested_at = _now(), None
    await session.flush()
    record(
        session,
        "ai.insights.generated",
        actor_id=user.id,
        tenant_id=user.tenant_id,
        entity_type="ai_insights",
        entity_id=row.id,
        data={"source": source, "model": model, "items": len(payload["items"]), "dropped": dropped},
    )
    await session.commit()
