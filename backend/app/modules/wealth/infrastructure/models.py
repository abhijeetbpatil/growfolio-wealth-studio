"""Wealth planner tables. Every row belongs to one user; services filter by user_id on every query.
Enum-valued columns are plain strings validated at the API boundary (see domain/enums.py)."""

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, ForeignKey, Numeric, SmallInteger, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, Timestamps, UUIDPk


class _Owned:
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"), index=True)


class NetWorthItem(UUIDPk, _Owned, Timestamps, Base):
    __tablename__ = "net_worth_items"
    __table_args__ = (CheckConstraint("amount >= 0", name="amount_non_negative"),)

    category: Mapped[str] = mapped_column(String(30))
    name: Mapped[str] = mapped_column(String(120))
    amount: Mapped[Decimal]
    notes: Mapped[str | None] = mapped_column(Text)


class NetWorthSnapshot(_Owned, Base):
    """End-of-day totals, upserted whenever items or holdings change. Feeds the net worth trend."""

    __tablename__ = "net_worth_snapshots"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    as_of: Mapped[date] = mapped_column(Date, primary_key=True)
    assets: Mapped[Decimal]
    liabilities: Mapped[Decimal]
    net_worth: Mapped[Decimal]


class Holding(UUIDPk, _Owned, Timestamps, Base):
    __tablename__ = "holdings"
    __table_args__ = (
        CheckConstraint("amount_invested >= 0", name="amount_invested_non_negative"),
        CheckConstraint("current_value >= 0", name="current_value_non_negative"),
    )

    asset_type: Mapped[str] = mapped_column(String(30))
    name: Mapped[str] = mapped_column(String(120))
    amount_invested: Mapped[Decimal]
    current_value: Mapped[Decimal]
    purchase_date: Mapped[date] = mapped_column(Date)
    platform: Mapped[str | None] = mapped_column(String(100))
    notes: Mapped[str | None] = mapped_column(Text)


class Goal(UUIDPk, _Owned, Timestamps, Base):
    __tablename__ = "goals"
    __table_args__ = (
        CheckConstraint("target_amount > 0", name="target_amount_positive"),
        CheckConstraint("current_amount >= 0", name="current_amount_non_negative"),
        CheckConstraint("monthly_contribution >= 0", name="monthly_contribution_non_negative"),
    )

    goal_type: Mapped[str] = mapped_column(String(30))
    name: Mapped[str] = mapped_column(String(120))
    priority: Mapped[str] = mapped_column(String(10))
    target_amount: Mapped[Decimal]
    current_amount: Mapped[Decimal]
    monthly_contribution: Mapped[Decimal]
    expected_return_pct: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    target_date: Mapped[date] = mapped_column(Date)
    notes: Mapped[str | None] = mapped_column(Text)


class InsurancePolicy(UUIDPk, _Owned, Timestamps, Base):
    __tablename__ = "insurance_policies"
    __table_args__ = (
        CheckConstraint("sum_insured > 0", name="sum_insured_positive"),
        CheckConstraint("annual_premium >= 0", name="annual_premium_non_negative"),
        CheckConstraint("end_date IS NULL OR end_date > start_date", name="end_after_start"),
    )

    policy_type: Mapped[str] = mapped_column(String(20))
    insurer: Mapped[str] = mapped_column(String(120))
    plan_name: Mapped[str | None] = mapped_column(String(120))
    policy_number: Mapped[str | None] = mapped_column(String(60))
    sum_insured: Mapped[Decimal]
    annual_premium: Mapped[Decimal]
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    members_covered: Mapped[int | None] = mapped_column(SmallInteger)
    notes: Mapped[str | None] = mapped_column(Text)
