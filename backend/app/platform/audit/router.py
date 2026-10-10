"""Read-only audit log viewer. Tenant admins see their own tenant; super admins see any or all."""

import uuid
from datetime import date, datetime, time, timedelta
from typing import Annotated, Any
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import REPORT_TZ
from app.core.db import DbSession
from app.platform.audit.models import AuditLog
from app.platform.deps import CurrentUser, require
from app.platform.identity.models import User
from app.platform.rbac import Permission, scoped_tenant
from app.shared.errors import AppError

MAX_DAYS = 366

router = APIRouter(prefix="/admin/audit", tags=["admin"])
Auditor = Annotated[CurrentUser, Depends(require(Permission.AUDIT_READ))]


class AuditRow(BaseModel):
    id: uuid.UUID
    created_at: datetime
    action: str
    actor_id: uuid.UUID | None
    actor_email: str | None
    actor_name: str | None
    tenant_id: uuid.UUID | None
    entity_type: str | None
    entity_id: str | None
    data: dict[str, Any]
    ip: str | None
    request_id: str | None


class AuditPage(BaseModel):
    items: list[AuditRow]
    total: int


def _scope(admin: CurrentUser, tenant_id: uuid.UUID | None) -> list[ColumnElement[bool]]:
    tid = scoped_tenant(admin.role, admin.tenant_id, tenant_id)
    return [AuditLog.tenant_id == tid] if tid else []


def _bounds(start: date | None, end: date | None) -> list[ColumnElement[bool]]:
    """Whole days in the business timezone, as index-friendly timestamp bounds."""
    if start and end and start > end:
        raise AppError("The start date must be on or before the end date", code="invalid_range")
    if start and end and (end - start).days >= MAX_DAYS:
        raise AppError(f"Pick a range of at most {MAX_DAYS} days", code="invalid_range")
    tz = ZoneInfo(REPORT_TZ)
    out: list[ColumnElement[bool]] = []
    if start:
        out.append(AuditLog.created_at >= datetime.combine(start, time.min, tz))
    if end:
        out.append(AuditLog.created_at < datetime.combine(end + timedelta(days=1), time.min, tz))
    return out


async def _page(
    session: AsyncSession, where: list[ColumnElement[bool]], limit: int, offset: int
) -> AuditPage:
    stmt = select(AuditLog, User).outerjoin(User, User.id == AuditLog.actor_id).where(*where)
    total = await session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = await session.execute(
        stmt.order_by(AuditLog.created_at.desc(), AuditLog.id).limit(limit).offset(offset)
    )
    return AuditPage(
        items=[
            AuditRow(
                id=log.id,
                created_at=log.created_at,
                action=log.action,
                actor_id=log.actor_id,
                actor_email=user.email if user else None,
                actor_name=f"{user.first_name} {user.last_name}".strip() if user else None,
                tenant_id=log.tenant_id,
                entity_type=log.entity_type,
                entity_id=log.entity_id,
                data=log.data,
                ip=log.ip,
                request_id=log.request_id,
            )
            for log, user in rows
        ],
        total=total,
    )


@router.get("", response_model=AuditPage)
async def list_audit(
    session: DbSession,
    admin: Auditor,
    tenant_id: uuid.UUID | None = None,
    action: Annotated[
        str | None, Query(max_length=64, description="Exact action, or a prefix ending in '.'")
    ] = None,
    actor: Annotated[str | None, Query(max_length=100, description="Part of the actor's email")] = None,
    ref: Annotated[str | None, Query(max_length=64, description="An entity id or a request id")] = None,
    start: date | None = None,
    end: date | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AuditPage:
    where = [*_scope(admin, tenant_id), *_bounds(start, end)]
    if action:
        where.append(
            AuditLog.action.startswith(action) if action.endswith(".") else AuditLog.action == action
        )
    if actor:
        where.append(func.lower(User.email).contains(actor.lower(), autoescape=True))
    if ref:
        where.append(or_(AuditLog.entity_id == ref, AuditLog.request_id == ref))
    return await _page(session, where, limit, offset)


@router.get("/actions", response_model=list[str])
async def actions(session: DbSession, admin: Auditor, tenant_id: uuid.UUID | None = None) -> list[str]:
    """Action names that occur in scope, for the filter list."""
    rows = await session.scalars(
        select(AuditLog.action)
        .distinct()
        .where(*_scope(admin, tenant_id))
        .order_by(AuditLog.action)
        .limit(300)
    )
    return list(rows)
