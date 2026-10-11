"""AI operations for admins: the platform switch, budget and limits, per-feature prices, and how each feature
is doing (adoption, outcomes, cost, revenue, latency)."""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import Integer, cast, distinct, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.ai.application import metering
from app.modules.ai.domain.features import FEATURES
from app.modules.ai.infrastructure import gateway
from app.modules.ai.infrastructure.models import AIEvent, AIFeatureSetting, AISettings, AIUsage
from app.modules.ai.schemas.ai import (
    AISettingsIn,
    AISettingsOut,
    FeatureOperations,
    FeatureSettingIn,
    OperationsOut,
)
from app.platform.audit.service import record
from app.platform.deps import CurrentUser
from app.platform.rbac import scoped_tenant


async def settings_out(session: AsyncSession) -> AISettingsOut:
    s = await metering.platform(session)
    return AISettingsOut(
        enabled=s.enabled,
        monthly_budget_usd=s.monthly_budget_usd,
        user_daily_limit=s.user_daily_limit,
        configured=gateway.enabled(),
        month_cost_usd=await metering.month_cost(session),
    )


async def update_settings(
    session: AsyncSession, admin: CurrentUser, body: AISettingsIn, ip: str | None
) -> AISettingsOut:
    row = await session.get(AISettings, 1)
    if row is None:
        row = AISettings(id=1)
        session.add(row)
    before = {
        "enabled": row.enabled,
        "monthly_budget_usd": row.monthly_budget_usd,
        "user_daily_limit": row.user_daily_limit,
    }
    row.enabled, row.monthly_budget_usd, row.user_daily_limit = (
        body.enabled,
        body.monthly_budget_usd,
        body.user_daily_limit,
    )
    changes = {k: [str(v), str(getattr(row, k))] for k, v in before.items() if v != getattr(row, k)}
    record(session, "ai.settings.updated", actor_id=admin.id, entity_type="ai_settings", data=changes, ip=ip)
    await session.commit()
    return await settings_out(session)


async def update_feature(
    session: AsyncSession, admin: CurrentUser, key: str, body: FeatureSettingIn, ip: str | None
) -> FeatureOperations:
    f = metering.feature(key)
    row = await session.get(AIFeatureSetting, key)
    before = (row.enabled, row.price_inr) if row else (True, f.price)
    if row is None:
        row = AIFeatureSetting(feature=key, enabled=body.enabled, price_inr=body.price_inr)
        session.add(row)
    row.enabled, row.price_inr = body.enabled, body.price_inr
    record(
        session,
        "ai.feature.updated",
        actor_id=admin.id,
        entity_type="ai_feature",
        entity_id=key,
        data={
            "enabled": [before[0], body.enabled],
            "price_inr": [str(before[1]), str(body.price_inr)],
        },
        ip=ip,
    )
    await session.commit()
    report = await operations(session, admin, days=30, tenant_id=None)
    return next(x for x in report.features if x.key == key)


async def operations(
    session: AsyncSession, admin: CurrentUser, days: int, tenant_id: uuid.UUID | None
) -> OperationsOut:
    """Tenant admins see their tenant's usage; super admins any tenant, or all when none is given. The
    settings and budget are platform-wide either way."""
    tenant = scoped_tenant(admin.role, admin.tenant_id, tenant_id)
    since = datetime.now(UTC) - timedelta(days=days)
    in_usage = [AIUsage.created_at >= since, *([AIUsage.tenant_id == tenant] if tenant else [])]
    in_events = [AIEvent.day >= since.date(), *([AIEvent.tenant_id == tenant] if tenant else [])]

    usage = {
        r.feature: r
        for r in await session.execute(
            select(
                AIUsage.feature,
                func.count().label("calls"),
                func.coalesce(func.sum(cast(~AIUsage.ok, Integer)), 0).label("failed"),
                func.count(distinct(AIUsage.user_id)).label("users"),
                func.coalesce(func.sum(AIUsage.cost_usd), 0).label("cost"),
                func.coalesce(func.sum(AIUsage.charge_inr), 0).label("revenue"),
                func.percentile_cont(0.5).within_group(AIUsage.latency_ms).filter(AIUsage.ok).label("p50"),
                func.percentile_cont(0.95).within_group(AIUsage.latency_ms).filter(AIUsage.ok).label("p95"),
            )
            .where(*in_usage)
            .group_by(AIUsage.feature)
        )
    }
    events: dict[tuple[str, str], tuple[int, int]] = {
        (r.feature, r.event): (r.n, r.people)
        for r in await session.execute(
            select(
                AIEvent.feature,
                AIEvent.event,
                func.count().label("n"),
                func.count(distinct(AIEvent.user_id)).label("people"),
            )
            .where(*in_events)
            .group_by(AIEvent.feature, AIEvent.event)
        )
    }
    custom = await metering.overrides(session)

    rows = []
    for key, f in FEATURES.items():
        u = usage.get(key)
        o = custom.get(key)

        def n(event: str, key: str = key) -> int:
            return events.get((key, event), (0, 0))[0]

        exposed = events.get((key, "exposed"), (0, 0))[1]
        users = u.users if u else 0
        rows.append(
            FeatureOperations(
                key=key,
                label=f.label,
                audience=f.audience,
                permission=f.permission,
                tier=f.tier,
                enabled=o.enabled if o else True,
                price_inr=o.price_inr if o else f.price,
                exposed_users=exposed,
                users=users,
                adoption=round(min(users / exposed, 1.0), 3) if exposed else None,
                calls=u.calls if u else 0,
                failed=u.failed if u else 0,
                blocked=n("blocked"),
                accepted=n("accepted"),
                edited=n("edited"),
                rejected=n("rejected"),
                helpful=n("helpful"),
                not_helpful=n("not_helpful"),
                cost_usd=u.cost if u else Decimal(0),
                revenue_inr=u.revenue if u else Decimal(0),
                p50_ms=round(u.p50) if u and u.p50 is not None else None,
                p95_ms=round(u.p95) if u and u.p95 is not None else None,
            )
        )
    return OperationsOut(
        days=days,
        settings=await settings_out(session),
        cost_usd=sum((r.cost_usd for r in rows), Decimal(0)),
        revenue_inr=sum((r.revenue_inr for r in rows), Decimal(0)),
        features=rows,
    )
