import uuid
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, SmallInteger, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, Timestamps


class UserProfile(Timestamps, Base):
    """Financial profile, 1:1 with users. Identity fields (name, email) stay on `users`.
    Enum-valued columns are plain strings validated at the API boundary (see domain/enums.py)."""

    __tablename__ = "user_profiles"
    __table_args__ = (
        CheckConstraint("monthly_income >= 0", name="monthly_income_non_negative"),
        CheckConstraint("monthly_expenses >= 0", name="monthly_expenses_non_negative"),
        CheckConstraint("dependents >= 0", name="dependents_non_negative"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    phone: Mapped[str | None] = mapped_column(String(20))
    avatar_url: Mapped[str | None] = mapped_column(String(500))
    birth_year: Mapped[int | None] = mapped_column(SmallInteger)
    gender: Mapped[str | None] = mapped_column(String(20))
    marital_status: Mapped[str | None] = mapped_column(String(20))
    dependents: Mapped[int | None] = mapped_column(SmallInteger)
    city: Mapped[str | None] = mapped_column(String(100))
    state: Mapped[str | None] = mapped_column(String(100))
    country: Mapped[str | None] = mapped_column(String(100))
    pincode: Mapped[str | None] = mapped_column(String(12))
    preferred_language: Mapped[str | None] = mapped_column(String(10))
    employment_type: Mapped[str | None] = mapped_column(String(20))
    employer_type: Mapped[str | None] = mapped_column(String(20))
    industry: Mapped[str | None] = mapped_column(String(100))
    monthly_income: Mapped[Decimal | None]
    monthly_expenses: Mapped[Decimal | None]
    risk_appetite: Mapped[str | None] = mapped_column(String(20))
    investment_style: Mapped[str | None] = mapped_column(String(20))
