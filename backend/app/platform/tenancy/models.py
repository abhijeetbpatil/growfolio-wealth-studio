from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, Timestamps, UUIDPk


class Tenant(UUIDPk, Timestamps, Base):
    """A white-label brand. Users, catalogue, coupons and content belong to exactly one tenant."""

    __tablename__ = "tenants"

    slug: Mapped[str] = mapped_column(String(63), unique=True)
    name: Mapped[str] = mapped_column(String(255))
    logo_url: Mapped[str | None]
    description: Mapped[str | None]
    theme_name: Mapped[str | None] = mapped_column(String(100))
    owner_first_name: Mapped[str] = mapped_column(String(100))
    owner_last_name: Mapped[str] = mapped_column(String(100))
    owner_email: Mapped[str] = mapped_column(String(255))
    owner_phone: Mapped[str | None] = mapped_column(String(20))
    address_line1: Mapped[str] = mapped_column(String(255))
    address_line2: Mapped[str | None] = mapped_column(String(255))
    city: Mapped[str] = mapped_column(String(100))
    state: Mapped[str] = mapped_column(String(100))
    country: Mapped[str] = mapped_column(String(100))
    postal_code: Mapped[str] = mapped_column(String(20))
    is_active: Mapped[bool] = mapped_column(default=True)
