import uuid
from datetime import date
from decimal import Decimal as D

import pytest

from app.modules.marketplace.domain.pricing import (
    CouponState,
    CouponTerms,
    Line,
    allocate,
    coupon_discount,
    coupon_problem,
    quote,
)

TODAY = date(2026, 10, 10)


def line(price: str, list_price: str | None = None) -> Line:
    return Line(uuid.uuid4(), D(list_price or price), D(price))


def test_coupon_discount_rounds_and_caps() -> None:
    assert coupon_discount(D("999"), CouponTerms("X", 15, None)) == D("149.85")
    assert coupon_discount(D("333.33"), CouponTerms("X", 10, None)) == D("33.33")
    assert coupon_discount(D("10000"), CouponTerms("X", 50, D("500"))) == D("500")
    assert coupon_discount(D("80"), CouponTerms("X", 100, None)) == D("80")


def test_quote_adds_up() -> None:
    a, b = line("400", "500"), line("199", "199")
    q = quote([a, b], CouponTerms("SAVE10", 10, None))
    assert (q.list_total, q.savings, q.subtotal) == (D("699"), D("100"), D("599"))
    assert (q.coupon_discount, q.total) == (D("59.90"), D("539.10"))
    assert sum(q.paid.values()) == q.total
    assert q.paid[a.recommendation_id] == D("360.00")


def test_allocation_sums_exactly_whatever_the_rounding() -> None:
    lines = [line("0.10"), line("0.10"), line("0.10"), line("100.01")]
    for off in (D("0.01"), D("0.05"), D("33.33"), D("100.31")):
        paid = allocate(lines, off)
        assert sum(paid.values()) == sum(ln.price for ln in lines) - off
        assert all(v >= 0 for v in paid.values())


def test_free_items_and_empty_cart() -> None:
    free = line("0")
    assert quote([free], CouponTerms("X", 50, None)).total == D("0")
    assert quote([], None).total == D("0")


def state(**kw: object) -> CouponState:
    base: dict[str, object] = dict(
        is_active=True,
        expires_on=TODAY,
        max_uses=None,
        uses=0,
        allowed_emails=None,
        already_used_by_user=False,
    )
    return CouponState(**(base | kw))  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("kw", "problem"),
    [
        ({}, None),
        ({"is_active": False}, "isn't valid"),
        ({"allowed_emails": ["other@example.com"]}, "isn't valid"),
        ({"allowed_emails": ["me@example.com"]}, None),
        ({"expires_on": date(2026, 10, 9)}, "expired"),
        ({"already_used_by_user": True}, "already used"),
        ({"max_uses": 5, "uses": 5}, "fully used"),
        ({"max_uses": 5, "uses": 4}, None),
    ],
)
def test_coupon_eligibility(kw: dict[str, object], problem: str | None) -> None:
    got = coupon_problem(state(**kw), "Me@Example.com", TODAY)
    assert (got is None) if problem is None else (got is not None and problem in got)
