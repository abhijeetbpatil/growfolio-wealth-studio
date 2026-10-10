"""Sales reporting over orders. Revenue is what buyers paid (after offers and coupons)."""

import uuid
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import ColumnElement, Date, cast, func, literal_column, or_, select, true
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import REPORT_TZ
from app.modules.marketplace.domain.pricing import PAISE
from app.modules.marketplace.infrastructure.models import Order, OrderItem
from app.modules.marketplace.schemas.sales import (
    DayRevenue,
    RecommendationSales,
    SalePage,
    SaleRow,
    SalesKpis,
    SalesReport,
)
from app.platform.deps import CurrentUser
from app.platform.identity.models import User
from app.platform.rbac import scoped_tenant
from app.shared.errors import AppError

MAX_DAYS = 366
TOP = 50


def _day() -> ColumnElement[date]:
    # Inlined (it's our constant, not input) so GROUP BY and SELECT are the identical expression.
    return cast(func.timezone(literal_column(f"'{REPORT_TZ}'"), Order.created_at), Date)


def window(start: date | None, end: date | None) -> tuple[date, date]:
    end = end or date.today()
    start = start or end - timedelta(days=29)
    if start > end:
        raise AppError("The start date must be on or before the end date", code="invalid_range")
    if (end - start).days >= MAX_DAYS:
        raise AppError(f"Pick a range of at most {MAX_DAYS} days", code="invalid_range")
    return start, end


def _where(
    admin: CurrentUser, tenant_id: uuid.UUID | None, start: date, end: date
) -> list[ColumnElement[bool]]:
    tid = scoped_tenant(admin.role, admin.tenant_id, tenant_id)
    return [_day().between(start, end), Order.tenant_id == tid if tid else true()]


async def report(
    session: AsyncSession,
    admin: CurrentUser,
    tenant_id: uuid.UUID | None,
    start: date | None,
    end: date | None,
) -> SalesReport:
    start, end = window(start, end)
    where = _where(admin, tenant_id, start, end)
    zero = Decimal(0)

    revenue, orders, customers, discounts = (
        await session.execute(
            select(
                func.coalesce(func.sum(Order.total), zero),
                func.count(Order.id),
                func.count(func.distinct(Order.user_id)),
                func.coalesce(func.sum(Order.coupon_discount), zero),
            ).where(*where)
        )
    ).one()
    items_sold = await session.scalar(
        select(func.count(OrderItem.id)).join(Order, Order.id == OrderItem.order_id).where(*where)
    )

    daily = {
        d: (r, n)
        for d, r, n in await session.execute(
            select(_day(), func.sum(Order.total), func.count(Order.id)).where(*where).group_by(_day())
        )
    }
    by_day = [
        DayRevenue(day=d, revenue=daily.get(d, (zero, 0))[0], orders=daily.get(d, (zero, 0))[1])
        for d in (start + timedelta(days=i) for i in range((end - start).days + 1))
    ]

    # Title as sold; a later rename shows under the newest title the group saw.
    by_rec = await session.execute(
        select(
            OrderItem.recommendation_id,
            func.max(OrderItem.title),
            func.count(OrderItem.id),
            func.sum(OrderItem.paid),
        )
        .join(Order, Order.id == OrderItem.order_id)
        .where(*where)
        .group_by(OrderItem.recommendation_id)
        .order_by(func.sum(OrderItem.paid).desc(), func.count(OrderItem.id).desc())
        .limit(TOP)
    )
    return SalesReport(
        start=start,
        end=end,
        kpis=SalesKpis(
            revenue=revenue,
            orders=orders,
            customers=customers,
            items_sold=items_sold or 0,
            average_order=(revenue / orders).quantize(PAISE) if orders else zero,
            coupon_discounts=discounts,
        ),
        by_day=by_day,
        by_recommendation=[
            RecommendationSales(recommendation_id=rid, title=title, units=units, revenue=rev)
            for rid, title, units, rev in by_rec
        ],
    )


async def sales(
    session: AsyncSession,
    admin: CurrentUser,
    tenant_id: uuid.UUID | None,
    start: date | None,
    end: date | None,
    q: str | None,
    limit: int,
    offset: int,
) -> SalePage:
    start, end = window(start, end)
    item_count = (
        select(func.count(OrderItem.id))
        .where(OrderItem.order_id == Order.id)
        .correlate(Order)
        .scalar_subquery()
    )
    stmt = (
        select(
            Order.id,
            Order.reference,
            Order.created_at,
            User.email,
            User.first_name,
            User.last_name,
            item_count,
            Order.coupon_code,
            Order.total,
        )
        .join(User, User.id == Order.user_id)
        .where(*_where(admin, tenant_id, start, end))
    )
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(or_(User.email.like(like), Order.reference == q.upper()))
    total = await session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = await session.execute(stmt.order_by(Order.created_at.desc()).limit(limit).offset(offset))
    return SalePage(
        items=[
            SaleRow(
                order_id=oid,
                reference=ref,
                created_at=created,
                email=email,
                first_name=first,
                last_name=last,
                items=n,
                coupon_code=code,
                total=amount,
            )
            for oid, ref, created, email, first, last, n, code, amount in rows
        ],
        total=total,
    )
