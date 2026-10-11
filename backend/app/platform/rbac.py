"""Role-based access control. Permission keys live here, in code, because endpoints name them. Which role
holds which key lives in the database (`roles`, `role_permissions`) and is edited by the super admin."""

import uuid
from collections.abc import Iterable
from enum import StrEnum
from typing import NamedTuple


class Role(StrEnum):
    """The built-in roles. Custom roles exist only in the database."""

    USER = "user"
    TENANT_ADMIN = "tenant_admin"
    SUPER_ADMIN = "super_admin"


class Permission(StrEnum):
    USERS_READ = "users.read"
    USERS_MANAGE_ROLES = "users.manage_roles"
    ROLES_MANAGE = "roles.manage"
    CONTENT_MANAGE = "content.manage"
    CATALOG_MANAGE = "catalog.manage"
    WALLET_MANAGE = "wallet.manage"
    SALES_READ = "sales.read"
    AUDIT_READ = "audit.read"
    AI_USAGE_READ = "ai.usage.read"
    AI_MANAGE = "ai.manage"
    TENANTS_MANAGE = "tenants.manage"
    AI_USE = "ai.use"
    AI_UNMETERED = "ai.unmetered"
    AI_CONTENT_DRAFT = "ai.content.draft"
    AI_PICKS_DRAFT = "ai.picks.draft"
    AI_AUDIT_SEARCH = "ai.audit.search"
    AI_SALES_ASK = "ai.sales.ask"


class PermissionInfo(NamedTuple):
    group: str
    label: str
    description: str


P = Permission
INFO: dict[Permission, PermissionInfo] = {
    P.USERS_READ: PermissionInfo("People", "See users", "List and search users in the tenant."),
    P.USERS_MANAGE_ROLES: PermissionInfo(
        "People", "Manage users", "Change a user's role and switch accounts on or off."
    ),
    P.ROLES_MANAGE: PermissionInfo(
        "Platform", "Manage roles", "Create roles and choose which permissions each role has."
    ),
    P.CONTENT_MANAGE: PermissionInfo("Content", "Manage content", "Write and publish blog posts and FAQs."),
    P.CATALOG_MANAGE: PermissionInfo("Commerce", "Manage catalogue", "Edit Smart Picks, types and coupons."),
    P.WALLET_MANAGE: PermissionInfo("Commerce", "Manage wallets", "Credit, debit and adjust user wallets."),
    P.SALES_READ: PermissionInfo("Commerce", "See sales", "Sales reports and order history."),
    P.AUDIT_READ: PermissionInfo("Platform", "See audit log", "Read the audit trail."),
    P.AI_USAGE_READ: PermissionInfo(
        "AI", "See AI operations", "AI adoption, outcomes, cost and latency reports."
    ),
    P.AI_MANAGE: PermissionInfo(
        "Platform", "Control AI", "Switch AI features on or off, and set prices, budgets and limits."
    ),
    P.TENANTS_MANAGE: PermissionInfo("Platform", "Manage tenants", "Create and configure tenants."),
    P.AI_USE: PermissionInfo(
        "AI", "Use AI features", "Copilot and AI insights, charged to the wallet unless unmetered."
    ),
    P.AI_UNMETERED: PermissionInfo(
        "AI", "Free AI use", "AI features aren't charged to the wallet. Platform limits still apply."
    ),
    P.AI_CONTENT_DRAFT: PermissionInfo(
        "AI", "Draft content with AI", "AI drafts of blog posts, saved as drafts for review."
    ),
    P.AI_PICKS_DRAFT: PermissionInfo(
        "AI", "Draft picks with AI", "AI write-ups of Smart Picks from analyst notes, with compliance checks."
    ),
    P.AI_AUDIT_SEARCH: PermissionInfo("AI", "Search audit with AI", "Ask the audit log a question in words."),
    P.AI_SALES_ASK: PermissionInfo(
        "AI", "Ask about sales", "Ask questions about sales and get explained answers."
    ),
}

# Platform-wide powers. Only the super admin holds them and they can't be given to another role, since
# a tenant-pinned role holding them could reach every tenant.
PLATFORM_ONLY = frozenset({P.TENANTS_MANAGE, P.ROLES_MANAGE, P.AI_MANAGE})

# What the migration seeds for the built-in roles. The database is the truth after that.
DEFAULT_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.USER: frozenset({P.AI_USE}),
    Role.TENANT_ADMIN: frozenset(Permission) - PLATFORM_ONLY,
    Role.SUPER_ADMIN: frozenset(Permission),
}


def effective(role: str, stored: Iterable[str]) -> frozenset[Permission]:
    """A role's permissions from its stored keys. The super admin always has every key; keys no longer in
    code are ignored, and platform keys never reach any other role, whatever the table says."""
    if role == Role.SUPER_ADMIN:
        return frozenset(Permission)
    known = {p.value for p in Permission}
    return frozenset(Permission(k) for k in stored if k in known) - PLATFORM_ONLY


def scoped_tenant(role: str, own_tenant_id: uuid.UUID, requested: uuid.UUID | None) -> uuid.UUID | None:
    """Tenant an admin action applies to. Super admins may target any tenant (None = all);
    everyone else is pinned to their own tenant regardless of what they ask for."""
    if role == Role.SUPER_ADMIN:
        return requested
    return own_tenant_id
