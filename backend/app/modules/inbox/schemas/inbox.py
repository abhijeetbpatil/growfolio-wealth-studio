import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

Area = Literal["goals", "tax", "insurance", "net_worth", "portfolio", "digest"]


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    area: Area
    tone: Literal["act", "watch"]
    title: str
    body: str
    subject: dict[str, Any] | None
    """What it's about, in the shape the explain and ask features take."""
    fix: str | None
    """A question for the copilot that can end in a change to confirm."""
    source: Literal["rules", "ai"]
    usage_id: uuid.UUID | None
    created_at: datetime
    read: bool


class InboxOut(BaseModel):
    items: list[NotificationOut]
    unread: int
    weekly_digest: bool
    disclaimer: str
    """Shown under an AI-written digest."""


class InboxSettingsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    weekly_digest: bool


class InboxSettingsOut(BaseModel):
    weekly_digest: bool
