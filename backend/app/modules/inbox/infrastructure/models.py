import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import ForeignKey, Index, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, UUIDPk


class Notification(UUIDPk, Base):
    """One entry in a person's inbox: a nudge from the triggers, or their weekly digest. A nudge is kept up
    to date while its trigger holds and marked resolved when it stops; resolved and dismissed entries are
    hidden but kept, so a nudge that comes back counts as new."""

    __tablename__ = "notifications"
    __table_args__ = (
        Index("uq_notifications_user_key", "user_id", "key", unique=True),
        Index("ix_notifications_user_created", "user_id", "created_at"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    key: Mapped[str] = mapped_column(String(120))
    """The event, e.g. goal:<id>:behind or digest:2026-W41; see domain/triggers.py."""
    area: Mapped[str] = mapped_column(String(16))
    """goals, tax, insurance, net_worth, portfolio or digest."""
    tone: Mapped[str] = mapped_column(String(8))
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    subject: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    fix: Mapped[str | None] = mapped_column(String(200))
    source: Mapped[str] = mapped_column(String(8), default="rules")
    """rules, or ai for a digest the model wrote."""
    usage_id: Mapped[uuid.UUID | None]
    """For an AI digest: the ai_usage row, so it can be rated."""
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    read_at: Mapped[datetime | None]
    dismissed_at: Mapped[datetime | None]
    resolved_at: Mapped[datetime | None]


class InboxSettings(Base):
    __tablename__ = "inbox_settings"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    weekly_digest: Mapped[bool] = mapped_column(default=False)
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())
