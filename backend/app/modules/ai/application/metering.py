"""Who may use which AI feature, what it costs them, and what they did with the result.

Every AI feature follows the same three steps:

    access = await metering.check(session, user, "copilot.chat")   # raises AIBlocked; nothing spent
    out, usage = await gateway.run(session, user, feature, agent, message)
    ...validate the output...
    await metering.charge(session, user, usage, access.price)       # only once the output is kept
"""

import logging
import uuid
from datetime import UTC, date, datetime, time
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.ai.domain.access import MESSAGES, Access, Limits, Reason, decide
from app.modules.ai.domain.features import FEATURES, Feature
from app.modules.ai.infrastructure import gateway
from app.modules.ai.infrastructure.models import AIEvent, AIFeatureSetting, AISettings, AIUsage
from app.modules.wallet.application.service import lock_wallet, post_entry
from app.modules.wallet.domain.ledger import EntryKind
from app.modules.wallet.infrastructure.models import Wallet
from app.platform.deps import CurrentUser
from app.shared.errors import AppError, NotFound

log = logging.getLogger(__name__)

STATUS: dict[Reason, tuple[int, str]] = {
    # ai_off keeps the code the app has always used for "AI isn't available".
    "ai_off": (503, "ai_unavailable"),
    "feature_off": (503, "ai_feature_off"),
    "no_permission": (403, "ai_no_permission"),
    "budget": (503, "ai_budget"),
    "daily_limit": (429, "ai_daily_limit"),
    "top_up": (402, "ai_top_up"),
}


class AIBlocked(AppError):
    def __init__(self, reason: Reason, price: Decimal) -> None:
        self.status_code, code = STATUS[reason]
        super().__init__(MESSAGES[reason], code=code, details={"reason": reason, "price": str(price)})
        self.reason = reason


def feature(key: str) -> Feature:
    f = FEATURES.get(key)
    if f is None:
        raise NotFound("Unknown AI feature")
    return f


async def platform(session: AsyncSession) -> AISettings:
    row = await session.get(AISettings, 1)
    return (
        row if row is not None else AISettings(id=1, enabled=True, monthly_budget_usd=20, user_daily_limit=50)
    )


async def overrides(session: AsyncSession) -> dict[str, AIFeatureSetting]:
    return {r.feature: r for r in await session.scalars(select(AIFeatureSetting))}


def _midnight(d: date) -> datetime:
    return datetime.combine(d, time(), tzinfo=UTC)


async def month_cost(session: AsyncSession) -> Decimal:
    """Model spend so far this calendar month (UTC), across every tenant: the budget is the provider bill."""
    today = datetime.now(UTC).date()
    total = await session.scalar(
        select(func.sum(AIUsage.cost_usd)).where(AIUsage.created_at >= _midnight(today.replace(day=1)))
    )
    return total or Decimal(0)


async def access_all(session: AsyncSession, user: CurrentUser) -> dict[str, Access]:
    """The decision for every feature, from one read of each input."""
    settings = await platform(session)
    custom = await overrides(session)
    spent = await month_cost(session)
    today = _midnight(datetime.now(UTC).date())
    calls = await session.scalar(
        select(func.count()).where(AIUsage.user_id == user.id, AIUsage.created_at >= today)
    )
    balance = await session.scalar(select(Wallet.balance).where(Wallet.user_id == user.id))
    out = {}
    for key, f in FEATURES.items():
        o = custom.get(key)
        limits = Limits(
            ai_on=gateway.enabled() and settings.enabled,
            feature_on=o.enabled if o else True,
            price=o.price_inr if o else f.price,
            month_cost_usd=spent,
            monthly_budget_usd=settings.monthly_budget_usd,
            calls_today=calls or 0,
            daily_limit=settings.user_daily_limit,
        )
        out[key] = decide(f, user.permissions, balance or Decimal(0), limits)
    return out


async def evaluate(session: AsyncSession, user: CurrentUser, key: str) -> Access:
    feature(key)
    # ponytail: reads every feature's override to decide one; split if the catalogue grows large.
    return (await access_all(session, user))[key]


async def check(session: AsyncSession, user: CurrentUser, key: str) -> Access:
    """The access decision, or AIBlocked. A block is recorded (and committed, since the request then fails)
    so the operations page shows demand that couldn't be served."""
    access = await evaluate(session, user, key)
    if access.reason is not None:
        await event(session, user, key, "blocked", reason=access.reason)
        await session.commit()
        raise AIBlocked(access.reason, access.price)
    return access


async def charge(session: AsyncSession, user: CurrentUser, usage: AIUsage, price: Decimal) -> None:
    """Takes the price from the wallet for an output that was kept. Called in the same transaction that
    stores the output. If the balance dropped since the check (another tab spent it), the answer is
    already paid for by us: it's logged and given free rather than failing after the work is done."""
    if price <= 0:
        return
    wallet = await lock_wallet(session, user.id, user.tenant_id)
    if wallet.balance < price:
        log.warning("ai_charge_skipped", extra={"feature": usage.feature, "user_id": str(user.id)})
        return
    post_entry(
        session,
        wallet,
        EntryKind.AI_USAGE,
        price,
        f"AI: {FEATURES[usage.feature].label}",
        idempotency_key=f"ai:{usage.id}",
    )
    usage.charge_inr = price


async def event(
    session: AsyncSession,
    user: CurrentUser,
    key: str,
    name: str,
    *,
    ref_id: uuid.UUID | None = None,
    reason: str | None = None,
) -> None:
    """Records an event once per person, feature, event, day and output; repeats are ignored."""
    await session.execute(
        insert(AIEvent)
        .values(
            id=uuid.uuid4(),
            user_id=user.id,
            tenant_id=user.tenant_id,
            feature=key,
            event=name,
            ref_id=ref_id,
            reason=reason,
        )
        .on_conflict_do_nothing()
    )


async def outcome(
    session: AsyncSession, user: CurrentUser, key: str, name: str, ref_id: uuid.UUID | None
) -> None:
    """An event the app reports. Outcomes and ratings must point at one of the person's own AI results."""
    feature(key)
    if name != "exposed":
        usage = await session.get(AIUsage, ref_id) if ref_id else None
        if usage is None or usage.user_id != user.id or usage.feature != key:
            raise NotFound("AI result not found")
    await event(session, user, key, name, ref_id=ref_id if name != "exposed" else None)
    await session.commit()
