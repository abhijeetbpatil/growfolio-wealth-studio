"""Roles and the permission keys each one holds. Only the super admin edits them (`roles.manage`); every
change is audited with what was added and removed."""

import re

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.platform.audit.service import record
from app.platform.deps import CurrentUser
from app.platform.identity.models import AppRole, RolePermission, User
from app.platform.identity.schemas import PermissionOut, RoleIn, RoleOut
from app.platform.rbac import INFO, PLATFORM_ONLY, Permission, Role, effective, scoped_tenant
from app.shared.errors import AppError, Conflict, Forbidden, NotFound

_ORDER: dict[str, int] = {Role.SUPER_ADMIN: 0, Role.TENANT_ADMIN: 1, Role.USER: 2}


def catalog() -> list[PermissionOut]:
    return [
        PermissionOut(
            key=p, group=i.group, label=i.label, description=i.description, platform_only=p in PLATFORM_ONLY
        )
        for p, i in INFO.items()
    ]


def _key(name: str) -> str:
    key = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")[:40]
    if not key:
        raise AppError("Give the role a name with letters or numbers", code="invalid_role_name")
    return key


def _checked(perms: list[Permission]) -> set[str]:
    platform = sorted(set(perms) & PLATFORM_ONLY)
    if platform:
        raise AppError(
            "Only the super admin can hold these permissions", code="platform_permission", details=platform
        )
    return {p.value for p in perms}


async def list_roles(session: AsyncSession, admin: CurrentUser) -> list[RoleOut]:
    roles = list(await session.scalars(select(AppRole)))
    held: dict[str, list[str]] = {}
    for key, perm in await session.execute(select(RolePermission.role_key, RolePermission.permission)):
        held.setdefault(key, []).append(perm)
    counts = select(User.role, func.count()).group_by(User.role)
    if (tid := scoped_tenant(admin.role, admin.tenant_id, None)) is not None:
        counts = counts.where(User.tenant_id == tid)
    users: dict[str, int] = {role: n for role, n in await session.execute(counts)}
    roles.sort(key=lambda r: (_ORDER.get(r.key, 3), r.name.lower()))
    return [
        RoleOut(
            key=r.key,
            name=r.name,
            description=r.description,
            is_builtin=r.is_builtin,
            editable=r.key != Role.SUPER_ADMIN,
            permissions=sorted(effective(r.key, held.get(r.key, []))),
            user_count=users.get(r.key, 0),
        )
        for r in roles
    ]


async def _out(session: AsyncSession, admin: CurrentUser, key: str) -> RoleOut:
    return next(r for r in await list_roles(session, admin) if r.key == key)


async def _name_taken(session: AsyncSession, name: str) -> bool:
    return bool(await session.scalar(select(AppRole.key).where(func.lower(AppRole.name) == name.lower())))


async def create_role(session: AsyncSession, admin: CurrentUser, body: RoleIn, ip: str | None) -> RoleOut:
    perms = _checked(body.permissions)
    key = _key(body.name)
    if await session.get(AppRole, key) is not None or await _name_taken(session, body.name):
        raise Conflict("A role with that name already exists")
    session.add(AppRole(key=key, name=body.name, description=body.description, is_builtin=False))
    await session.flush()
    session.add_all(RolePermission(role_key=key, permission=p) for p in perms)
    record(
        session,
        "role.created",
        actor_id=admin.id,
        entity_type="role",
        entity_id=key,
        data={"name": body.name, "permissions": sorted(perms)},
        ip=ip,
    )
    await session.commit()
    return await _out(session, admin, key)


async def _editable(session: AsyncSession, key: str) -> AppRole:
    role = await session.get(AppRole, key, with_for_update=True)
    if role is None:
        raise NotFound("Role not found")
    if role.key == Role.SUPER_ADMIN:
        raise Forbidden("The super admin always has every permission", code="role_locked")
    return role


async def update_role(
    session: AsyncSession, admin: CurrentUser, key: str, body: RoleIn, ip: str | None
) -> RoleOut:
    role = await _editable(session, key)
    perms = _checked(body.permissions)
    if role.is_builtin and body.name != role.name:
        raise AppError("Built-in roles keep their names", code="role_builtin")
    if body.name.lower() != role.name.lower() and await _name_taken(session, body.name):
        raise Conflict("A role with that name already exists")
    before = set(
        await session.scalars(select(RolePermission.permission).where(RolePermission.role_key == key))
    )
    role.name, role.description = body.name, body.description
    await session.execute(delete(RolePermission).where(RolePermission.role_key == key))
    session.add_all(RolePermission(role_key=key, permission=p) for p in perms)
    record(
        session,
        "role.updated",
        actor_id=admin.id,
        entity_type="role",
        entity_id=key,
        data={"name": body.name, "added": sorted(perms - before), "removed": sorted(before - perms)},
        ip=ip,
    )
    await session.commit()
    return await _out(session, admin, key)


async def delete_role(session: AsyncSession, admin: CurrentUser, key: str, ip: str | None) -> None:
    role = await _editable(session, key)
    if role.is_builtin:
        raise Forbidden("Built-in roles can't be deleted", code="role_builtin")
    holders = await session.scalar(select(func.count()).select_from(User).where(User.role == key)) or 0
    if holders:
        raise Conflict(f"{holders} user(s) still hold this role. Move them to another role first.")
    await session.delete(role)
    record(session, "role.deleted", actor_id=admin.id, entity_type="role", entity_id=key, ip=ip)
    await session.commit()
