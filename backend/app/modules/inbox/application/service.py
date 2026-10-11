"""The inbox: nudges from the triggers, kept in step with the person's figures, plus their weekly digest.

Nudges are re-evaluated whenever the inbox is read, so fixing a goal clears its nudge on the next look;
the weekly digest job re-evaluates them too before writing."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import ColumnElement, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.ai.domain.guardrails import DISCLAIMER
from app.modules.inbox.domain import triggers
from app.modules.inbox.infrastructure.models import InboxSettings, Notification
from app.modules.inbox.schemas.inbox import InboxOut, InboxSettingsIn, InboxSettingsOut, NotificationOut
from app.modules.profile.application.service import get_profile
from app.modules.tax_planner.application import service as tax
from app.modules.tax_planner.domain.rules import current_year
from app.modules.wealth.application import goals, insurance, portfolio
from app.modules.wealth.infrastructure.models import NetWorthItem, NetWorthSnapshot
from app.platform.audit.service import record
from app.platform.deps import CurrentUser
from app.shared.errors import NotFound

DIGEST = "digest"
LIMIT = 50


def _now() -> datetime:
    return datetime.now(UTC)


async def facts(session: AsyncSession, user: CurrentUser) -> triggers.Facts:
    """What the triggers look at, read through each module's own service."""
    today = tax.today()
    gl = await goals.list_goals(session, user)
    ins = await insurance.get_insurance(session, user)
    pf = await portfolio.get_portfolio(session, user)
    profile = await get_profile(session, user.id)
    year = current_year(today)
    plan = await tax.get_plan(session, user, year.code)
    items = await session.scalar(select(func.count()).where(NetWorthItem.user_id == user.id))
    last = await session.scalar(
        select(func.max(NetWorthSnapshot.as_of)).where(NetWorthSnapshot.user_id == user.id)
    )

    tax_fact = None
    if plan.saved:
        adv = plan.report.advance_tax
        rec = next((r for r in plan.report.recommendations if r.key == "80c"), None)
        tax_fact = triggers.TaxFact(
            code=year.code,
            label=year.label,
            ends=year.ends,
            advance_paid=adv.paid,
            instalments=tuple(
                triggers.InstalmentFact(i.due, i.cumulative_amount, i.status) for i in adv.instalments
            ),
            unused_80c=rec.amount if rec else None,
            saving_80c=rec.saving if rec else None,
        )
    return triggers.Facts(
        today=today,
        goals=tuple(
            triggers.GoalFact(
                str(g.id),
                g.name,
                g.status,
                g.monthly_contribution,
                g.projected_value,
                g.shortfall,
                g.required_monthly,
                g.target_date,
            )
            for g in gl
        ),
        policies=tuple(
            triggers.PolicyFact(str(p.id), str(p.policy_type), p.insurer, p.end_date, p.renewal_status)
            for p in ins.policies
        ),
        cover=tuple(triggers.CoverFact(str(c.policy_type), c.status, c.gap) for c in ins.cover),
        tax=tax_fact,
        net_worth_items=(items or 0) + len(pf.holdings),
        last_snapshot=last,
        holdings=len(pf.holdings),
        equity_pct=pf.equity_pct,
        risk_appetite=profile.risk_appetite,
    )


async def sync(session: AsyncSession, user: CurrentUser) -> None:
    """Brings the stored nudges in line with what the triggers say now. A nudge that has come back after
    being resolved is treated as new: unread, undismissed and dated now."""
    nudges = {n.key: n for n in triggers.evaluate(await facts(session, user))}
    rows = {
        r.key: r
        for r in await session.scalars(
            select(Notification).where(Notification.user_id == user.id, Notification.area != DIGEST)
        )
    }
    now = _now()
    for key, n in nudges.items():
        text = {
            "area": n.area,
            "tone": n.tone,
            "title": n.title,
            "body": n.body,
            "subject": n.subject,
            "fix": n.fix,
        }
        row = rows.get(key)
        if row is None:
            # Two tabs can sync at once; the unique key makes the second insert a no-op.
            await session.execute(
                insert(Notification)
                .values(id=uuid.uuid4(), user_id=user.id, tenant_id=user.tenant_id, key=key, **text)
                .on_conflict_do_nothing(index_elements=["user_id", "key"])
            )
            continue
        for k, v in text.items():
            setattr(row, k, v)
        if row.resolved_at is not None:
            row.resolved_at = row.read_at = row.dismissed_at = None
            row.created_at = now
    for key, row in rows.items():
        if key not in nudges and row.resolved_at is None:
            row.resolved_at = now
    await session.flush()


def _visible(user: CurrentUser) -> tuple[ColumnElement[bool], ...]:
    return (
        Notification.user_id == user.id,
        Notification.dismissed_at.is_(None),
        Notification.resolved_at.is_(None),
    )


async def active(session: AsyncSession, user: CurrentUser, *, digest: bool = True) -> list[Notification]:
    q = select(Notification).where(*_visible(user))
    if not digest:
        q = q.where(Notification.area != DIGEST)
    # Most urgent first ("act" sorts before "watch"), then newest.
    order = (Notification.tone, Notification.created_at.desc(), Notification.key)
    rows = await session.scalars(q.order_by(*order).limit(LIMIT))
    return list(rows)


async def digest_enabled(session: AsyncSession, user_id: uuid.UUID) -> bool:
    row = await session.get(InboxSettings, user_id)
    return row is not None and row.weekly_digest


def _out(n: Notification) -> NotificationOut:
    fields = {c: getattr(n, c) for c in NotificationOut.model_fields if c != "read"}
    return NotificationOut.model_validate({**fields, "read": n.read_at is not None})


async def inbox(session: AsyncSession, user: CurrentUser) -> InboxOut:
    await sync(session, user)
    rows = await active(session, user)
    await session.commit()
    return InboxOut(
        items=[_out(r) for r in rows],
        unread=sum(r.read_at is None for r in rows),
        weekly_digest=await digest_enabled(session, user.id),
        disclaimer=DISCLAIMER,
    )


async def _own(session: AsyncSession, user: CurrentUser, notification_id: uuid.UUID) -> Notification:
    row = await session.get(Notification, notification_id)
    if row is None or row.user_id != user.id:
        raise NotFound("Notification not found")
    return row


async def mark_read(session: AsyncSession, user: CurrentUser, notification_id: uuid.UUID) -> None:
    row = await _own(session, user, notification_id)
    row.read_at = row.read_at or _now()
    await session.commit()


async def mark_all_read(session: AsyncSession, user: CurrentUser) -> None:
    await session.execute(
        update(Notification).where(*_visible(user), Notification.read_at.is_(None)).values(read_at=_now())
    )
    await session.commit()


async def dismiss(session: AsyncSession, user: CurrentUser, notification_id: uuid.UUID) -> None:
    row = await _own(session, user, notification_id)
    if row.dismissed_at is None:
        row.dismissed_at = _now()
        record(
            session,
            "inbox.dismissed",
            actor_id=user.id,
            tenant_id=user.tenant_id,
            entity_type="notification",
            entity_id=row.id,
            data={"key": row.key},
        )
    await session.commit()


async def set_settings(session: AsyncSession, user: CurrentUser, body: InboxSettingsIn) -> InboxSettingsOut:
    row = await session.get(InboxSettings, user.id)
    before = row is not None and row.weekly_digest
    if row is None:
        row = InboxSettings(user_id=user.id)
        session.add(row)
    row.weekly_digest = body.weekly_digest
    if before != body.weekly_digest:
        record(
            session,
            "inbox.settings_changed",
            actor_id=user.id,
            tenant_id=user.tenant_id,
            entity_type="inbox_settings",
            entity_id=user.id,
            data={"weekly_digest": body.weekly_digest},
        )
    await session.commit()
    return InboxSettingsOut(weekly_digest=body.weekly_digest)
