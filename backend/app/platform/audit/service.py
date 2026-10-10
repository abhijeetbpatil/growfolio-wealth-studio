import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import request_id_var
from app.platform.audit.models import AuditLog


def record(
    session: AsyncSession,
    action: str,
    *,
    actor_id: uuid.UUID | None = None,
    tenant_id: uuid.UUID | None = None,
    entity_type: str | None = None,
    entity_id: object = None,
    data: dict[str, Any] | None = None,
    ip: str | None = None,
) -> None:
    """Adds an audit row to the caller's transaction so it commits or rolls back with its change."""
    session.add(
        AuditLog(
            action=action,
            actor_id=actor_id,
            tenant_id=tenant_id,
            entity_type=entity_type,
            entity_id=None if entity_id is None else str(entity_id),
            data=data or {},
            ip=ip,
            request_id=request_id_var.get(),
        )
    )
