"""Ownership, limits and audit helpers shared by the wealth trackers."""

import uuid
from datetime import date
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.wealth.infrastructure.models import _Owned
from app.platform.audit.service import record
from app.platform.deps import CurrentUser
from app.shared.errors import Conflict, NotFound


def today() -> date:
    return date.today()


async def owned[T: _Owned](
    session: AsyncSession, model: type[T], user: CurrentUser, row_id: uuid.UUID, noun: str
) -> T:
    row = await session.get(model, row_id)
    # Another user's row looks exactly like a missing one.
    if row is None or row.user_id != user.id:
        raise NotFound(f"{noun} not found")
    return row


async def ensure_room(
    session: AsyncSession, model: type[_Owned], user: CurrentUser, limit: int, noun: str
) -> None:
    count = await session.scalar(select(func.count()).select_from(model).where(model.user_id == user.id))
    if (count or 0) >= limit:
        raise Conflict(f"You can keep up to {limit} {noun}. Delete some to add more.")


def audit(
    session: AsyncSession, user: CurrentUser, action: str, entity_type: str, entity_id: uuid.UUID, **data: Any
) -> None:
    """Records what changed, never amounts or names: the audit trail must not hold financial details."""
    record(
        session,
        action,
        actor_id=user.id,
        tenant_id=user.tenant_id,
        entity_type=entity_type,
        entity_id=entity_id,
        data=data or None,
    )
