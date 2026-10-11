import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel

ProposalKind = Literal[
    "goal.create",
    "goal.update",
    "net_worth_item.create",
    "net_worth_item.update",
    "holding.create",
    "holding.update",
    "plan.create",
    "tax_plan.save",
]
ProposalStatus = Literal["pending", "accepted", "rejected", "stale"]


class ChangeOut(BaseModel):
    field: str
    label: str
    before: Any = None
    """The value now; empty for something new."""
    after: Any


class ProposalOut(BaseModel):
    """A change the copilot suggested. Nothing happens until the person confirms it."""

    id: uuid.UUID
    kind: ProposalKind
    title: str
    status: ProposalStatus
    changes: list[ChangeOut]
    link: str
    """Where the record lives in the app."""
    result_id: uuid.UUID | None
    """What confirming created or changed."""
    created_at: datetime
    expires_at: datetime
