"""Admin user management. Tenant admins are pinned to their tenant; only super admins grant super_admin."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel
from sqlalchemy import func, or_, select

from app.core.db import DbSession
from app.platform.audit.service import record
from app.platform.deps import CurrentUser, client_ip, require
from app.platform.identity.models import User
from app.platform.identity.schemas import UserOut
from app.platform.identity.service import revoke_all_for_user
from app.platform.rbac import Permission, Role, scoped_tenant
from app.shared.errors import Forbidden, NotFound

router = APIRouter(prefix="/admin/users", tags=["admin"])


class UserPage(BaseModel):
    items: list[UserOut]
    total: int


class RoleUpdate(BaseModel):
    role: Role


class ActiveUpdate(BaseModel):
    is_active: bool


@router.get("", response_model=UserPage)
async def list_users(
    session: DbSession,
    admin: Annotated[CurrentUser, Depends(require(Permission.USERS_READ))],
    q: Annotated[str | None, Query(max_length=100)] = None,
    tenant_id: uuid.UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> UserPage:
    stmt = select(User)
    if (tid := scoped_tenant(admin.role, admin.tenant_id, tenant_id)) is not None:
        stmt = stmt.where(User.tenant_id == tid)
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(
            or_(User.email.like(like), func.lower(User.first_name + " " + User.last_name).like(like))
        )
    total = await session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = await session.scalars(stmt.order_by(User.created_at.desc()).limit(limit).offset(offset))
    return UserPage(items=[UserOut.model_validate(u) for u in rows], total=total)


async def _target(session: DbSession, admin: CurrentUser, user_id: uuid.UUID) -> User:
    user = await session.get(User, user_id, with_for_update=True)
    # Out-of-tenant users are reported as missing so tenant admins can't probe other tenants.
    if user is None or (admin.role != Role.SUPER_ADMIN and user.tenant_id != admin.tenant_id):
        raise NotFound("User not found")
    if user.id == admin.id:
        raise Forbidden("You cannot change your own account here")
    if user.role == Role.SUPER_ADMIN and admin.role != Role.SUPER_ADMIN:
        raise Forbidden("Only a super admin can modify a super admin")
    return user


@router.put("/{user_id}/role", response_model=UserOut)
async def set_role(
    user_id: uuid.UUID,
    body: RoleUpdate,
    request: Request,
    session: DbSession,
    admin: Annotated[CurrentUser, Depends(require(Permission.USERS_MANAGE_ROLES))],
) -> User:
    user = await _target(session, admin, user_id)
    if body.role == Role.SUPER_ADMIN and admin.role != Role.SUPER_ADMIN:
        raise Forbidden("Only a super admin can grant super_admin")
    before = user.role
    user.role = body.role
    record(
        session,
        "user.role_changed",
        actor_id=admin.id,
        tenant_id=user.tenant_id,
        entity_type="user",
        entity_id=user.id,
        data={"from": before, "to": body.role},
        ip=client_ip(request),
    )
    await session.commit()
    return user


@router.put("/{user_id}/active", response_model=UserOut)
async def set_active(
    user_id: uuid.UUID,
    body: ActiveUpdate,
    request: Request,
    session: DbSession,
    admin: Annotated[CurrentUser, Depends(require(Permission.USERS_MANAGE_ROLES))],
) -> User:
    user = await _target(session, admin, user_id)
    user.is_active = body.is_active
    if not body.is_active:
        await revoke_all_for_user(session, user.id)
    record(
        session,
        "user.active_changed",
        actor_id=admin.id,
        tenant_id=user.tenant_id,
        entity_type="user",
        entity_id=user.id,
        data={"is_active": body.is_active},
        ip=client_ip(request),
    )
    await session.commit()
    return user
