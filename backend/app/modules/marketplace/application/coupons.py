"""Admin coupon management. Redemption happens at checkout (see orders.py)."""

import uuid

from sqlalchemy import exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.marketplace.application.catalog import _audit
from app.modules.marketplace.infrastructure.models import Coupon, CouponRedemption
from app.modules.marketplace.schemas.coupons import CouponCreate, CouponOut, CouponPage, CouponUpdate
from app.platform.deps import CurrentUser
from app.platform.tenancy.scope import admin_tenant, check_tenant
from app.shared.errors import Conflict, NotFound
from app.shared.patching import patch


async def list_coupons(
    session: AsyncSession,
    admin: CurrentUser,
    tenant_id: uuid.UUID | None,
    q: str | None,
    limit: int,
    offset: int,
) -> CouponPage:
    stmt = select(Coupon).where(Coupon.tenant_id == admin_tenant(admin, tenant_id))
    if q:
        stmt = stmt.where(Coupon.code.like(f"%{q.upper()}%"))
    total = await session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = await session.scalars(stmt.order_by(Coupon.created_at.desc()).limit(limit).offset(offset))
    return CouponPage(items=[CouponOut.model_validate(c) for c in rows], total=total)


async def _coupon(session: AsyncSession, admin: CurrentUser, coupon_id: uuid.UUID) -> Coupon:
    row = await session.get(Coupon, coupon_id)
    if row is None:
        raise NotFound("Coupon not found")
    check_tenant(admin, row.tenant_id, "Coupon")
    return row


async def create_coupon(
    session: AsyncSession, admin: CurrentUser, tenant_id: uuid.UUID | None, body: CouponCreate
) -> CouponOut:
    tid = admin_tenant(admin, tenant_id)
    if await session.scalar(select(exists().where(Coupon.tenant_id == tid, Coupon.code == body.code))):
        raise Conflict("A coupon with that code already exists")
    row = Coupon(id=uuid.uuid4(), tenant_id=tid, **body.model_dump())
    session.add(row)
    _audit(session, admin, "catalog.coupon_created", tid, "coupon", row.id, code=row.code)
    await session.commit()
    await session.refresh(row)
    return CouponOut.model_validate(row)


async def update_coupon(
    session: AsyncSession, admin: CurrentUser, coupon_id: uuid.UUID, body: CouponUpdate
) -> CouponOut:
    row = await _coupon(session, admin, coupon_id)
    fields = patch(row, body, nullable={"description", "max_discount", "allowed_emails", "max_uses"})
    _audit(
        session,
        admin,
        "catalog.coupon_updated",
        row.tenant_id,
        "coupon",
        row.id,
        code=row.code,
        fields=fields,
    )
    await session.commit()
    await session.refresh(row)
    return CouponOut.model_validate(row)


async def delete_coupon(session: AsyncSession, admin: CurrentUser, coupon_id: uuid.UUID) -> None:
    row = await _coupon(session, admin, coupon_id)
    if await session.scalar(select(exists().where(CouponRedemption.coupon_id == row.id))):
        raise Conflict("This coupon has been used, so it can't be deleted. Switch it off instead.")
    await session.delete(row)
    _audit(session, admin, "catalog.coupon_deleted", row.tenant_id, "coupon", row.id, code=row.code)
    await session.commit()
