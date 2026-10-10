"""Cart pricing and coupon rules. Pure, so checkout and the cart preview can't disagree.

Prices always come from the database at the moment of pricing; nothing here trusts a client figure."""

import uuid
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

PAISE = Decimal("0.01")


@dataclass(frozen=True, slots=True)
class Line:
    recommendation_id: uuid.UUID
    list_price: Decimal
    price: Decimal


@dataclass(frozen=True, slots=True)
class CouponTerms:
    code: str
    percent_off: int
    max_discount: Decimal | None


@dataclass(frozen=True, slots=True)
class CouponState:
    """What eligibility depends on, read under lock at checkout."""

    is_active: bool
    expires_on: date
    max_uses: int | None
    uses: int
    allowed_emails: list[str] | None  # None = open to everyone in the tenant
    already_used_by_user: bool


def coupon_problem(state: CouponState, email: str, today: date) -> str | None:
    """Why this user can't use the coupon now, or None if they can. Inactive, unknown and
    not-for-you coupons share one message so codes can't be probed."""
    if not state.is_active:
        return "This coupon code isn't valid"
    if state.allowed_emails is not None and email.lower() not in state.allowed_emails:
        return "This coupon code isn't valid"
    if state.expires_on < today:
        return "This coupon has expired"
    if state.already_used_by_user:
        return "You've already used this coupon"
    if state.max_uses is not None and state.uses >= state.max_uses:
        return "This coupon has been fully used"
    return None


def coupon_discount(subtotal: Decimal, terms: CouponTerms) -> Decimal:
    """Percentage off, rounded to the paisa, capped by max_discount and never more than the subtotal."""
    off = (subtotal * terms.percent_off / 100).quantize(PAISE, ROUND_HALF_UP)
    if terms.max_discount is not None:
        off = min(off, terms.max_discount)
    return min(off, subtotal)


@dataclass(frozen=True, slots=True)
class Quote:
    list_total: Decimal
    savings: Decimal  # list price minus offer price
    subtotal: Decimal
    coupon_discount: Decimal
    total: Decimal
    paid: dict[uuid.UUID, Decimal]  # what each line costs after the coupon; sums to total


def allocate(lines: list[Line], discount: Decimal) -> dict[uuid.UUID, Decimal]:
    """Spreads a discount across lines in proportion to price, so per-item revenue adds up to the order
    total exactly. Rounding leftovers go to the most expensive line."""
    subtotal = sum((ln.price for ln in lines), Decimal(0))
    if not lines:
        return {}
    if subtotal == 0:
        return {ln.recommendation_id: Decimal(0) for ln in lines}
    shares = {
        ln.recommendation_id: (discount * ln.price / subtotal).quantize(PAISE, ROUND_HALF_UP) for ln in lines
    }
    biggest = max(lines, key=lambda ln: ln.price).recommendation_id
    shares[biggest] += discount - sum(shares.values(), Decimal(0))
    return {ln.recommendation_id: ln.price - shares[ln.recommendation_id] for ln in lines}


def quote(lines: list[Line], coupon: CouponTerms | None) -> Quote:
    list_total = sum((ln.list_price for ln in lines), Decimal(0))
    subtotal = sum((ln.price for ln in lines), Decimal(0))
    off = coupon_discount(subtotal, coupon) if coupon else Decimal(0)
    return Quote(
        list_total=list_total,
        savings=list_total - subtotal,
        subtotal=subtotal,
        coupon_discount=off,
        total=subtotal - off,
        paid=allocate(lines, off),
    )
