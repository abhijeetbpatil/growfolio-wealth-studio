"""Role-based access control. Roles map to a static permission set; endpoints declare permissions."""

import uuid
from enum import StrEnum


class Role(StrEnum):
    USER = "user"
    TENANT_ADMIN = "tenant_admin"
    SUPER_ADMIN = "super_admin"


class Permission(StrEnum):
    USERS_READ = "users.read"
    USERS_MANAGE_ROLES = "users.manage_roles"
    CONTENT_MANAGE = "content.manage"
    CATALOG_MANAGE = "catalog.manage"
    WALLET_MANAGE = "wallet.manage"
    SALES_READ = "sales.read"
    AUDIT_READ = "audit.read"
    AI_USAGE_READ = "ai.usage.read"
    TENANTS_MANAGE = "tenants.manage"


_TENANT_ADMIN = frozenset(Permission) - {Permission.TENANTS_MANAGE}

ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.USER: frozenset(),
    Role.TENANT_ADMIN: _TENANT_ADMIN,
    Role.SUPER_ADMIN: frozenset(Permission),
}


def has_permission(role: str, perm: Permission) -> bool:
    return perm in ROLE_PERMISSIONS[Role(role)]


def scoped_tenant(role: str, own_tenant_id: uuid.UUID, requested: uuid.UUID | None) -> uuid.UUID | None:
    """Tenant an admin action applies to. Super admins may target any tenant (None = all);
    everyone else is pinned to their own tenant regardless of what they ask for."""
    if role == Role.SUPER_ADMIN:
        return requested
    return own_tenant_id
