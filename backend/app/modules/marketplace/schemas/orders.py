import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.modules.marketplace.domain.enums import RecommendationKind
from app.modules.wealth.schemas.common import Amount

CouponInput = Annotated[
    str, StringConstraints(strip_whitespace=True, to_upper=True, min_length=1, max_length=30)
]


class CartLine(BaseModel):
    recommendation_id: uuid.UUID
    title: str
    kind: RecommendationKind
    type_name: str
    list_price: Decimal
    price: Decimal
    paid: Decimal
    """Price after this line's share of the coupon."""


class AppliedCoupon(BaseModel):
    code: str
    percent_off: int
    discount: Decimal


class CartOut(BaseModel):
    items: list[CartLine]
    list_total: Decimal
    savings: Decimal
    subtotal: Decimal
    coupon: AppliedCoupon | None
    coupon_error: str | None
    """Why the requested coupon didn't apply; the cart is priced without it."""
    total: Decimal
    wallet_balance: Decimal
    shortfall: Decimal
    """How much more the wallet needs to cover the total; 0 if it already does."""


class CheckoutRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    coupon_code: CouponInput | None = None
    expected_total: Amount
    """The total the user agreed to. Checkout refuses if the price has moved since."""


class OrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    recommendation_id: uuid.UUID
    title: str
    list_price: Decimal
    price: Decimal
    paid: Decimal


class OrderOut(BaseModel):
    id: uuid.UUID
    reference: str
    created_at: datetime
    list_total: Decimal
    subtotal: Decimal
    coupon_code: str | None
    coupon_discount: Decimal
    total: Decimal
    items: list[OrderItemOut]


class OrderPage(BaseModel):
    items: list[OrderOut]
    total: int
