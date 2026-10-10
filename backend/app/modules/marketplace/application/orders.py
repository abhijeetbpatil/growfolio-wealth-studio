"""Cart, checkout and purchase history.

Checkout runs in one transaction under the buyer's wallet lock: re-price from the database, check the
coupon (locked too, so its use limit holds), debit the wallet, write the order, record the coupon use,
empty the cart. Any failure rolls all of it back."""

import uuid
from collections import defaultdict
from decimal import Decimal

from sqlalchemy import delete, exists, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.marketplace.application.catalog import live, owns, today
from app.modules.marketplace.domain.pricing import CouponState, CouponTerms, Line, coupon_problem, quote
from app.modules.marketplace.infrastructure.models import (
    CartItem,
    Coupon,
    CouponRedemption,
    Order,
    OrderItem,
    Recommendation,
    RecommendationType,
)
from app.modules.marketplace.schemas.orders import (
    AppliedCoupon,
    CartLine,
    CartOut,
    CheckoutRequest,
    OrderItemOut,
    OrderOut,
    OrderPage,
)
from app.modules.wallet.application.service import lock_wallet, post_entry
from app.modules.wallet.domain.ledger import EntryKind, new_reference
from app.modules.wallet.infrastructure.models import Wallet
from app.platform import rate_limit
from app.platform.audit.service import record
from app.platform.deps import CurrentUser
from app.shared.errors import AppError, Conflict, NotFound

CART_LIMIT = 20
INVALID_COUPON = "This coupon code isn't valid"


async def _lines(session: AsyncSession, user: CurrentUser) -> list[tuple[Recommendation, str, str]]:
    """Cart items still on sale and not already owned, oldest first. Anything else is silently left out."""
    rows = await session.execute(
        select(Recommendation, RecommendationType.name, RecommendationType.kind)
        .join(CartItem, CartItem.recommendation_id == Recommendation.id)
        .join(RecommendationType, RecommendationType.id == Recommendation.type_id)
        .where(
            CartItem.user_id == user.id,
            Recommendation.tenant_id == user.tenant_id,
            *live(today()),
            ~owns(user.id),
        )
        .order_by(CartItem.added_at, Recommendation.id)
    )
    return [(rec, name, kind) for rec, name, kind in rows]


async def _usable_coupon(
    session: AsyncSession, user: CurrentUser, code: str, *, lock: bool
) -> tuple[Coupon | None, str | None]:
    """The coupon if this user may apply it now, else why not."""
    stmt = select(Coupon).where(Coupon.tenant_id == user.tenant_id, Coupon.code == code)
    coupon = await session.scalar(stmt.with_for_update() if lock else stmt)
    if coupon is None:
        return None, INVALID_COUPON
    used = await session.scalar(
        select(exists().where(CouponRedemption.coupon_id == coupon.id, CouponRedemption.user_id == user.id))
    )
    state = CouponState(
        is_active=coupon.is_active,
        expires_on=coupon.expires_on,
        max_uses=coupon.max_uses,
        uses=coupon.uses,
        allowed_emails=coupon.allowed_emails,
        already_used_by_user=bool(used),
    )
    problem = coupon_problem(state, user.email, today())
    return (None, problem) if problem else (coupon, None)


def _terms(coupon: Coupon | None) -> CouponTerms | None:
    return CouponTerms(coupon.code, coupon.percent_off, coupon.max_discount) if coupon else None


async def get_cart(session: AsyncSession, user: CurrentUser, coupon_code: str | None) -> CartOut:
    rows = await _lines(session, user)
    coupon, coupon_error = None, None
    if coupon_code:
        # Trying codes is the only way to discover them, so cap guesses.
        await rate_limit.hit(f"coupon:{user.id}", limit=30, window_seconds=600)
        coupon, coupon_error = await _usable_coupon(session, user, coupon_code, lock=False)
    q = quote([Line(r.id, r.list_price, r.price) for r, _, _ in rows], _terms(coupon))
    balance = await session.scalar(select(Wallet.balance).where(Wallet.user_id == user.id)) or Decimal(0)
    return CartOut(
        items=[
            CartLine(
                recommendation_id=r.id,
                title=r.title,
                kind=kind,
                type_name=type_name,
                list_price=r.list_price,
                price=r.price,
                paid=q.paid[r.id],
            )
            for r, type_name, kind in rows
        ],
        list_total=q.list_total,
        savings=q.savings,
        subtotal=q.subtotal,
        coupon=AppliedCoupon(code=coupon.code, percent_off=coupon.percent_off, discount=q.coupon_discount)
        if coupon
        else None,
        coupon_error=coupon_error,
        total=q.total,
        wallet_balance=balance,
        shortfall=max(q.total - balance, Decimal(0)),
    )


async def add_to_cart(session: AsyncSession, user: CurrentUser, rec_id: uuid.UUID) -> None:
    on_sale = await session.scalar(
        select(Recommendation.id)
        .join(RecommendationType, RecommendationType.id == Recommendation.type_id)
        .where(Recommendation.id == rec_id, Recommendation.tenant_id == user.tenant_id, *live(today()))
    )
    if not on_sale:
        raise NotFound("Recommendation not found")
    if await session.scalar(
        select(exists().where(OrderItem.user_id == user.id, OrderItem.recommendation_id == rec_id))
    ):
        raise Conflict("You already own this recommendation")
    count = await session.scalar(
        select(func.count()).select_from(CartItem).where(CartItem.user_id == user.id)
    )
    if (count or 0) >= CART_LIMIT:
        raise Conflict(f"Your cart can hold up to {CART_LIMIT} items")
    await session.execute(
        insert(CartItem).values(user_id=user.id, recommendation_id=rec_id).on_conflict_do_nothing()
    )
    await session.commit()


async def remove_from_cart(session: AsyncSession, user: CurrentUser, rec_id: uuid.UUID) -> None:
    await session.execute(
        delete(CartItem).where(CartItem.user_id == user.id, CartItem.recommendation_id == rec_id)
    )
    await session.commit()


async def clear_cart(session: AsyncSession, user: CurrentUser) -> None:
    await session.execute(delete(CartItem).where(CartItem.user_id == user.id))
    await session.commit()


async def _orders_out(session: AsyncSession, orders: list[Order]) -> list[OrderOut]:
    items: dict[uuid.UUID, list[OrderItemOut]] = defaultdict(list)
    if orders:
        rows = await session.scalars(
            select(OrderItem).where(OrderItem.order_id.in_([o.id for o in orders])).order_by(OrderItem.title)
        )
        for it in rows:
            items[it.order_id].append(OrderItemOut.model_validate(it))
    return [
        OrderOut(
            id=o.id,
            reference=o.reference,
            created_at=o.created_at,
            list_total=o.list_total,
            subtotal=o.subtotal,
            coupon_code=o.coupon_code,
            coupon_discount=o.coupon_discount,
            total=o.total,
            items=items[o.id],
        )
        for o in orders
    ]


async def checkout(
    session: AsyncSession, user: CurrentUser, body: CheckoutRequest, idempotency_key: str, ip: str | None
) -> OrderOut:
    wallet = await lock_wallet(session, user.id, user.tenant_id)
    # Checked under the wallet lock: a retried request waits for the first, then gets its order back.
    done = await session.scalar(
        select(Order).where(Order.user_id == user.id, Order.idempotency_key == idempotency_key)
    )
    if done is not None:
        [replay] = await _orders_out(session, [done])
        await session.rollback()
        return replay

    rows = await _lines(session, user)
    if not rows:
        raise AppError("Your cart is empty", code="cart_empty")
    coupon = None
    if body.coupon_code:
        coupon, problem = await _usable_coupon(session, user, body.coupon_code, lock=True)
        if problem:
            raise AppError(problem, code="coupon_invalid")
    q = quote([Line(r.id, r.list_price, r.price) for r, _, _ in rows], _terms(coupon))
    if q.total != body.expected_total:
        raise Conflict(
            "The total has changed since you reviewed your cart. Check the new total and try again.",
            code="price_changed",
            details={"total": str(q.total)},
        )

    reference = new_reference()
    entry = None
    if q.total > 0:
        entry = post_entry(session, wallet, EntryKind.PURCHASE, q.total, f"Order {reference}")
        await session.flush()
    order = Order(
        id=uuid.uuid4(),
        user_id=user.id,
        tenant_id=user.tenant_id,
        reference=reference,
        list_total=q.list_total,
        subtotal=q.subtotal,
        coupon_discount=q.coupon_discount,
        total=q.total,
        coupon_id=coupon.id if coupon else None,
        coupon_code=coupon.code if coupon else None,
        wallet_entry_id=entry.id if entry else None,
        idempotency_key=idempotency_key,
    )
    session.add(order)
    await session.flush()
    session.add_all(
        OrderItem(
            id=uuid.uuid4(),
            order_id=order.id,
            user_id=user.id,
            tenant_id=user.tenant_id,
            recommendation_id=r.id,
            title=r.title,
            list_price=r.list_price,
            price=r.price,
            paid=q.paid[r.id],
        )
        for r, _, _ in rows
    )
    if coupon:
        coupon.uses += 1
        session.add(
            CouponRedemption(
                coupon_id=coupon.id, user_id=user.id, order_id=order.id, discount=q.coupon_discount
            )
        )
    await session.execute(delete(CartItem).where(CartItem.user_id == user.id))
    record(
        session,
        "marketplace.order_placed",
        actor_id=user.id,
        tenant_id=user.tenant_id,
        entity_type="order",
        entity_id=order.id,
        data={"reference": reference, "items": len(rows), "coupon": order.coupon_code},
        ip=ip,
    )
    await session.commit()
    await session.refresh(order)
    [out] = await _orders_out(session, [order])
    return out


async def purchases(session: AsyncSession, user: CurrentUser, limit: int, offset: int) -> OrderPage:
    stmt = select(Order).where(Order.user_id == user.id)
    total = await session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    orders = list(await session.scalars(stmt.order_by(Order.created_at.desc()).limit(limit).offset(offset)))
    return OrderPage(items=await _orders_out(session, orders), total=total)
