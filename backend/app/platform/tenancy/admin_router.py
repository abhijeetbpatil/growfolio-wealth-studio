"""Tenant (white-label brand) management. Super admins only.

Deactivating a tenant signs its users out on their next request: login, refresh and every
authenticated call check the tenant is active."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import exists, func, or_, select

from app.core.config import get_settings
from app.core.db import DbSession
from app.platform.audit.service import record
from app.platform.deps import CurrentUser, client_ip, require
from app.platform.identity.models import User
from app.platform.rbac import Permission
from app.platform.tenancy.models import Tenant
from app.platform.tenancy.schemas import (
    ActiveUpdate,
    TenantCreate,
    TenantOut,
    TenantPage,
    TenantRow,
    TenantUpdate,
)
from app.shared.errors import Conflict, Forbidden, NotFound
from app.shared.patching import patch

router = APIRouter(prefix="/admin/tenants", tags=["admin"])
SuperAdmin = Annotated[CurrentUser, Depends(require(Permission.TENANTS_MANAGE))]


@router.get("", response_model=TenantPage)
async def list_tenants(
    session: DbSession,
    admin: SuperAdmin,
    q: Annotated[str | None, Query(max_length=100)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> TenantPage:
    users = select(func.count(User.id)).where(User.tenant_id == Tenant.id).correlate(Tenant).scalar_subquery()
    stmt = select(Tenant, users)
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(or_(func.lower(Tenant.name).like(like), Tenant.slug.like(like)))
    total = await session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = await session.execute(stmt.order_by(Tenant.name).limit(limit).offset(offset))
    default = get_settings().default_tenant_slug
    return TenantPage(
        items=[
            TenantRow(**TenantOut.model_validate(t).model_dump(), user_count=n, is_default=t.slug == default)
            for t, n in rows
        ],
        total=total,
    )


async def _tenant(session: DbSession, tenant_id: uuid.UUID) -> Tenant:
    tenant = await session.get(Tenant, tenant_id)
    if tenant is None:
        raise NotFound("Tenant not found")
    return tenant


@router.get("/{tenant_id}", response_model=TenantOut)
async def get_tenant(tenant_id: uuid.UUID, session: DbSession, admin: SuperAdmin) -> Tenant:
    return await _tenant(session, tenant_id)


@router.post("", response_model=TenantOut, status_code=201)
async def create_tenant(
    body: TenantCreate, request: Request, session: DbSession, admin: SuperAdmin
) -> Tenant:
    if await session.scalar(select(exists().where(Tenant.slug == body.slug))):
        raise Conflict("A tenant with that slug already exists")
    tenant = Tenant(id=uuid.uuid4(), **body.model_dump())
    session.add(tenant)
    record(
        session,
        "tenant.created",
        actor_id=admin.id,
        tenant_id=tenant.id,
        entity_type="tenant",
        entity_id=tenant.id,
        data={"slug": tenant.slug},
        ip=client_ip(request),
    )
    await session.commit()
    await session.refresh(tenant)
    return tenant


@router.patch("/{tenant_id}", response_model=TenantOut)
async def update_tenant(
    tenant_id: uuid.UUID, body: TenantUpdate, request: Request, session: DbSession, admin: SuperAdmin
) -> Tenant:
    tenant = await _tenant(session, tenant_id)
    fields = patch(
        tenant, body, nullable={"logo_url", "description", "theme_name", "owner_phone", "address_line2"}
    )
    record(
        session,
        "tenant.updated",
        actor_id=admin.id,
        tenant_id=tenant.id,
        entity_type="tenant",
        entity_id=tenant.id,
        data={"fields": fields},
        ip=client_ip(request),
    )
    await session.commit()
    await session.refresh(tenant)
    return tenant


@router.put("/{tenant_id}/active", response_model=TenantOut)
async def set_active(
    tenant_id: uuid.UUID, body: ActiveUpdate, request: Request, session: DbSession, admin: SuperAdmin
) -> Tenant:
    tenant = await _tenant(session, tenant_id)
    if not body.is_active and (
        tenant.slug == get_settings().default_tenant_slug or tenant.id == admin.tenant_id
    ):
        raise Forbidden("You can't switch off the default tenant or your own tenant")
    tenant.is_active = body.is_active
    record(
        session,
        "tenant.active_changed",
        actor_id=admin.id,
        tenant_id=tenant.id,
        entity_type="tenant",
        entity_id=tenant.id,
        data={"is_active": body.is_active},
        ip=client_ip(request),
    )
    await session.commit()
    await session.refresh(tenant)
    return tenant
