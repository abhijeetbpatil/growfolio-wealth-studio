import uuid
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.wealth.application.common import audit, ensure_room, owned, today
from app.modules.wealth.domain import networth
from app.modules.wealth.domain.enums import NetWorthCategory, kind_of
from app.modules.wealth.infrastructure.models import Holding, NetWorthItem, NetWorthSnapshot
from app.modules.wealth.schemas.networth import (
    CategoryTotal,
    ItemCreate,
    ItemOut,
    ItemUpdate,
    NetWorthOut,
    SnapshotOut,
)
from app.platform.deps import CurrentUser
from app.shared.patching import patch

MAX_ITEMS = 200


def _item_out(i: NetWorthItem) -> ItemOut:
    category = NetWorthCategory(i.category)
    return ItemOut(
        id=i.id,
        kind=kind_of(category),
        category=category,
        name=i.name,
        amount=i.amount,
        notes=i.notes,
        updated_at=i.updated_at,
    )


async def _portfolio_value(session: AsyncSession, user_id: uuid.UUID) -> Decimal:
    total = await session.scalar(select(func.sum(Holding.current_value)).where(Holding.user_id == user_id))
    return total or Decimal(0)


async def _compute(
    session: AsyncSession, user: CurrentUser
) -> tuple[list[NetWorthItem], Decimal, networth.NetWorth]:
    items = list(await session.scalars(select(NetWorthItem).where(NetWorthItem.user_id == user.id)))
    portfolio = await _portfolio_value(session, user.id)
    lines = [(NetWorthCategory(i.category), i.amount) for i in items]
    if portfolio:
        lines.append((NetWorthCategory.INVESTMENTS, portfolio))
    return items, portfolio, networth.summarise(lines)


async def refresh_snapshot(session: AsyncSession, user: CurrentUser) -> None:
    """Upserts today's totals. Called inside the caller's transaction after any item or holding change."""
    await session.flush()
    _, _, totals = await _compute(session, user)
    values = {"assets": totals.assets, "liabilities": totals.liabilities, "net_worth": totals.net_worth}
    stmt = insert(NetWorthSnapshot).values(user_id=user.id, tenant_id=user.tenant_id, as_of=today(), **values)
    await session.execute(stmt.on_conflict_do_update(index_elements=["user_id", "as_of"], set_=values))


async def get_net_worth(session: AsyncSession, user: CurrentUser) -> NetWorthOut:
    items, portfolio, totals = await _compute(session, user)
    items.sort(key=lambda i: (kind_of(NetWorthCategory(i.category)), -i.amount, i.name))
    return NetWorthOut(
        assets=totals.assets,
        liabilities=totals.liabilities,
        net_worth=totals.net_worth,
        debt_ratio_pct=totals.debt_ratio_pct,
        portfolio_value=portfolio,
        breakdown=[
            CategoryTotal(category=c, kind=kind_of(c), amount=v) for c, v in totals.by_category.items()
        ],
        items=[_item_out(i) for i in items],
    )


async def history(session: AsyncSession, user: CurrentUser, days: int) -> list[SnapshotOut]:
    rows = await session.scalars(
        select(NetWorthSnapshot)
        .where(NetWorthSnapshot.user_id == user.id, NetWorthSnapshot.as_of >= today() - timedelta(days=days))
        .order_by(NetWorthSnapshot.as_of)
    )
    return [SnapshotOut.model_validate(r) for r in rows]


async def create_item(session: AsyncSession, user: CurrentUser, body: ItemCreate) -> ItemOut:
    await ensure_room(session, NetWorthItem, user, MAX_ITEMS, "net worth items")
    item = NetWorthItem(user_id=user.id, tenant_id=user.tenant_id, **body.model_dump())
    session.add(item)
    await refresh_snapshot(session, user)
    audit(session, user, "net_worth_item.created", "net_worth_item", item.id, category=item.category)
    await session.commit()
    await session.refresh(item)
    return _item_out(item)


async def update_item(
    session: AsyncSession, user: CurrentUser, item_id: uuid.UUID, body: ItemUpdate
) -> ItemOut:
    item = await owned(session, NetWorthItem, user, item_id, "Item")
    fields = patch(item, body, nullable={"notes"})
    await refresh_snapshot(session, user)
    audit(session, user, "net_worth_item.updated", "net_worth_item", item.id, fields=fields)
    await session.commit()
    await session.refresh(item)
    return _item_out(item)


async def delete_item(session: AsyncSession, user: CurrentUser, item_id: uuid.UUID) -> None:
    item = await owned(session, NetWorthItem, user, item_id, "Item")
    await session.delete(item)
    await refresh_snapshot(session, user)
    audit(session, user, "net_worth_item.deleted", "net_worth_item", item.id, category=item.category)
    await session.commit()
