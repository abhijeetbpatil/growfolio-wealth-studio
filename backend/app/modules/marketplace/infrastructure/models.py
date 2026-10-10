"""Marketplace tables. Catalogue rows (types, recommendations, coupons) belong to a tenant; cart, orders
and redemptions belong to a user. Enum-valued columns are plain strings validated at the API boundary."""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, Timestamps, UUIDPk


class RecommendationType(UUIDPk, Timestamps, Base):
    """A shelf in the tenant's marketplace, e.g. "Monthly SIP picks" of kind `sip`."""

    __tablename__ = "recommendation_types"
    __table_args__ = (UniqueConstraint("tenant_id", "name", name="uq_recommendation_types_tenant_name"),)

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(20))
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(default=True)


class Recommendation(UUIDPk, Timestamps, Base):
    __tablename__ = "recommendations"
    __table_args__ = (
        CheckConstraint("price >= 0 AND price <= list_price", name="price_within_list"),
        CheckConstraint("expires_on >= published_on", name="expires_after_published"),
        Index("ix_recommendations_tenant_published", "tenant_id", "published_on"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"))
    type_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("recommendation_types.id", ondelete="RESTRICT"), index=True
    )
    title: Mapped[str] = mapped_column(String(160))
    summary: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(20))
    suggested_amount: Mapped[Decimal]
    tenure: Mapped[str] = mapped_column(String(50))
    expected_return: Mapped[str] = mapped_column(String(50))
    list_price: Mapped[Decimal]
    price: Mapped[Decimal]
    published_on: Mapped[date] = mapped_column(Date)
    expires_on: Mapped[date] = mapped_column(Date)
    is_active: Mapped[bool] = mapped_column(default=True)
    # Paid content: only ever sent to buyers.
    instrument: Mapped[str] = mapped_column(String(160))
    research_notes: Mapped[str] = mapped_column(Text)
    links: Mapped[list[str]] = mapped_column(ARRAY(String(500)), default=list, server_default="{}")


class CartItem(Base):
    __tablename__ = "cart_items"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    recommendation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("recommendations.id", ondelete="CASCADE"), primary_key=True
    )
    added_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Coupon(UUIDPk, Timestamps, Base):
    __tablename__ = "coupons"
    __table_args__ = (
        UniqueConstraint("tenant_id", "code", name="uq_coupons_tenant_code"),
        CheckConstraint("percent_off BETWEEN 1 AND 100", name="percent_off_range"),
        CheckConstraint("max_discount IS NULL OR max_discount > 0", name="max_discount_positive"),
        CheckConstraint("max_uses IS NULL OR max_uses > 0", name="max_uses_positive"),
        CheckConstraint("uses >= 0", name="uses_non_negative"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    code: Mapped[str] = mapped_column(String(30))
    description: Mapped[str | None] = mapped_column(String(255))
    percent_off: Mapped[int] = mapped_column(SmallInteger)
    max_discount: Mapped[Decimal | None]
    allowed_emails: Mapped[list[str] | None] = mapped_column(ARRAY(String(255)))
    """None: anyone in the tenant. Otherwise lower-cased emails of the only people who may use it."""
    max_uses: Mapped[int | None]
    uses: Mapped[int] = mapped_column(default=0, server_default="0")
    expires_on: Mapped[date] = mapped_column(Date)
    is_active: Mapped[bool] = mapped_column(default=True)


class Order(UUIDPk, Base):
    __tablename__ = "orders"
    __table_args__ = (
        UniqueConstraint("user_id", "idempotency_key", name="uq_orders_idempotency"),
        CheckConstraint("total >= 0 AND total = subtotal - coupon_discount", name="total_adds_up"),
        Index("ix_orders_tenant_created", "tenant_id", "created_at"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"))
    reference: Mapped[str] = mapped_column(String(8), unique=True)
    list_total: Mapped[Decimal]
    subtotal: Mapped[Decimal]
    coupon_discount: Mapped[Decimal]
    total: Mapped[Decimal]
    coupon_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("coupons.id", ondelete="SET NULL"))
    coupon_code: Mapped[str | None] = mapped_column(String(30))
    wallet_entry_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("wallet_entries.id"))
    """None only for a free order, which moves no money."""
    idempotency_key: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class OrderItem(UUIDPk, Base):
    """One recommendation bought. Its existence is what grants access to the paid content."""

    __tablename__ = "order_items"
    __table_args__ = (
        UniqueConstraint("user_id", "recommendation_id", name="uq_order_items_user_recommendation"),
        CheckConstraint("paid >= 0 AND paid <= price", name="paid_within_price"),
    )

    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"))
    recommendation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("recommendations.id", ondelete="RESTRICT"), index=True
    )
    title: Mapped[str] = mapped_column(String(160))
    """As it was when bought."""
    list_price: Mapped[Decimal]
    price: Mapped[Decimal]
    paid: Mapped[Decimal]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class CouponRedemption(Base):
    """One use of a coupon. The primary key makes each coupon single-use per person."""

    __tablename__ = "coupon_redemptions"

    coupon_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("coupons.id", ondelete="RESTRICT"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"))
    discount: Mapped[Decimal]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
