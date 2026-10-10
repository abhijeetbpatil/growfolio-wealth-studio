import uuid
from typing import Any

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, Timestamps, UUIDPk


class TaxPlan(UUIDPk, Timestamps, Base):
    """One per user per financial year. Only the inputs are stored: the report is always recomputed
    with that year's rules, so a rules fix reaches every saved plan."""

    __tablename__ = "tax_plans"
    __table_args__ = (UniqueConstraint("user_id", "financial_year"),)

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    financial_year: Mapped[str] = mapped_column(String(7))
    regime: Mapped[str] = mapped_column(String(3))
    inputs: Mapped[dict[str, Any]] = mapped_column(JSONB)
