import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Annotated

import jwt
from fastapi import Depends, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import DbSession
from app.core.security import decode_access_token
from app.platform.identity.models import RolePermission, User
from app.platform.rbac import Permission, effective
from app.platform.tenancy.models import Tenant
from app.shared.errors import Forbidden, Unauthorized

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/token", auto_error=False)


@dataclass(frozen=True, slots=True)
class CurrentUser:
    id: uuid.UUID
    tenant_id: uuid.UUID
    role: str
    email: str
    permissions: frozenset[Permission] = frozenset()


async def load_permissions(session: AsyncSession, role: str) -> frozenset[Permission]:
    stored = await session.scalars(select(RolePermission.permission).where(RolePermission.role_key == role))
    return effective(role, stored)


async def as_current(session: AsyncSession, user: User) -> CurrentUser:
    """The CurrentUser for a loaded User row, permissions included. For workers and scripts."""
    return CurrentUser(
        id=user.id,
        tenant_id=user.tenant_id,
        role=user.role,
        email=user.email,
        permissions=await load_permissions(session, user.role),
    )


async def get_current_user(
    session: DbSession, token: Annotated[str | None, Depends(oauth2_scheme)]
) -> CurrentUser:
    if not token:
        raise Unauthorized("Not authenticated")
    try:
        claims = decode_access_token(token)
        user_id = uuid.UUID(claims["sub"])
    except (jwt.PyJWTError, ValueError) as e:
        raise Unauthorized("Invalid or expired token") from e
    # Re-read the user (and tenant) so deactivation and role changes apply immediately, not at token expiry.
    row = (
        await session.execute(
            select(User, Tenant.is_active).join(Tenant, Tenant.id == User.tenant_id).where(User.id == user_id)
        )
    ).one_or_none()
    if row is None or not row[0].is_active or not row[1]:
        raise Unauthorized("Invalid or expired token")
    # Read per request, like the role, so a permission change applies on the next call.
    return await as_current(session, row[0])


Authenticated = Annotated[CurrentUser, Depends(get_current_user)]


def require(perm: Permission) -> Callable[[CurrentUser], Awaitable[CurrentUser]]:
    async def _check(user: Authenticated) -> CurrentUser:
        if perm not in user.permissions:
            raise Forbidden("You do not have permission to perform this action")
        return user

    return _check


def client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None
