import uuid
from dataclasses import asdict

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.wealth.application.common import audit, ensure_room, owned, today
from app.modules.wealth.application.networth import refresh_snapshot
from app.modules.wealth.domain import portfolio
from app.modules.wealth.domain.enums import AssetType
from app.modules.wealth.infrastructure.models import Holding
from app.modules.wealth.schemas.portfolio import (
    AllocationOut,
    HoldingCreate,
    HoldingOut,
    HoldingUpdate,
    InsightOut,
    PortfolioOut,
)
from app.platform.deps import CurrentUser
from app.shared.patching import patch

MAX_HOLDINGS = 500


def _holding_out(h: Holding) -> HoldingOut:
    ret = portfolio.holding_return(h, today())
    return HoldingOut(
        id=h.id,
        asset_type=AssetType(h.asset_type),
        name=h.name,
        amount_invested=h.amount_invested,
        current_value=h.current_value,
        purchase_date=h.purchase_date,
        platform=h.platform,
        notes=h.notes,
        updated_at=h.updated_at,
        **asdict(ret),
    )


async def get_portfolio(session: AsyncSession, user: CurrentUser) -> PortfolioOut:
    holdings = list(
        await session.scalars(
            select(Holding)
            .where(Holding.user_id == user.id)
            .order_by(Holding.current_value.desc(), Holding.name)
        )
    )
    s = portfolio.summarise(holdings, today())
    return PortfolioOut(
        invested=s.invested,
        current_value=s.current_value,
        gain=s.gain,
        gain_pct=s.gain_pct,
        xirr_pct=s.xirr_pct,
        equity_pct=s.equity_pct,
        allocation=[AllocationOut(**asdict(a)) for a in s.allocation],
        insights=[InsightOut(**asdict(i)) for i in s.insights],
        holdings=[_holding_out(h) for h in holdings],
    )


async def create_holding(session: AsyncSession, user: CurrentUser, body: HoldingCreate) -> HoldingOut:
    await ensure_room(session, Holding, user, MAX_HOLDINGS, "holdings")
    h = Holding(user_id=user.id, tenant_id=user.tenant_id, **body.model_dump())
    session.add(h)
    await refresh_snapshot(session, user)
    audit(session, user, "holding.created", "holding", h.id, asset_type=h.asset_type)
    await session.commit()
    await session.refresh(h)
    return _holding_out(h)


async def update_holding(
    session: AsyncSession, user: CurrentUser, holding_id: uuid.UUID, body: HoldingUpdate
) -> HoldingOut:
    h = await owned(session, Holding, user, holding_id, "Holding")
    fields = patch(h, body, nullable={"platform", "notes"})
    await refresh_snapshot(session, user)
    audit(session, user, "holding.updated", "holding", h.id, fields=fields)
    await session.commit()
    await session.refresh(h)
    return _holding_out(h)


async def delete_holding(session: AsyncSession, user: CurrentUser, holding_id: uuid.UUID) -> None:
    h = await owned(session, Holding, user, holding_id, "Holding")
    await session.delete(h)
    await refresh_snapshot(session, user)
    audit(session, user, "holding.deleted", "holding", h.id, asset_type=h.asset_type)
    await session.commit()
