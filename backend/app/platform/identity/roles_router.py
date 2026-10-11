"""Admin → Roles & permissions. Anyone who can see users can read the roles (to assign them); only the
super admin changes them."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response

from app.core.db import DbSession
from app.platform.deps import CurrentUser, client_ip, require
from app.platform.identity import roles
from app.platform.identity.schemas import PermissionOut, RoleIn, RoleOut
from app.platform.rbac import Permission

router = APIRouter(prefix="/admin/roles", tags=["admin"])

Reader = Annotated[CurrentUser, Depends(require(Permission.USERS_READ))]
Manager = Annotated[CurrentUser, Depends(require(Permission.ROLES_MANAGE))]


@router.get("", response_model=list[RoleOut])
async def list_roles(session: DbSession, admin: Reader) -> list[RoleOut]:
    return await roles.list_roles(session, admin)


@router.get("/permissions", response_model=list[PermissionOut])
async def list_permissions(_: Reader) -> list[PermissionOut]:
    return roles.catalog()


@router.post("", response_model=RoleOut, status_code=201)
async def create_role(body: RoleIn, request: Request, session: DbSession, admin: Manager) -> RoleOut:
    return await roles.create_role(session, admin, body, client_ip(request))


@router.put("/{key}", response_model=RoleOut)
async def update_role(
    key: str, body: RoleIn, request: Request, session: DbSession, admin: Manager
) -> RoleOut:
    return await roles.update_role(session, admin, key, body, client_ip(request))


@router.delete("/{key}", status_code=204)
async def delete_role(key: str, request: Request, session: DbSession, admin: Manager) -> Response:
    await roles.delete_role(session, admin, key, client_ip(request))
    return Response(status_code=204)
