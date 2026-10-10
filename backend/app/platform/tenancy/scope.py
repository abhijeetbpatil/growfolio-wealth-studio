"""Which tenant an admin action works on. Shared by every tenant-owned admin area."""

import uuid

from app.platform.deps import CurrentUser
from app.platform.rbac import Role, scoped_tenant
from app.shared.errors import NotFound


def admin_tenant(admin: CurrentUser, requested: uuid.UUID | None) -> uuid.UUID:
    """The one tenant an admin works on. Super admins may pick; default is their own."""
    return scoped_tenant(admin.role, admin.tenant_id, requested) or admin.tenant_id


def check_tenant(admin: CurrentUser, row_tenant: uuid.UUID, noun: str) -> None:
    # Another tenant's row looks missing.
    if admin.role != Role.SUPER_ADMIN and row_tenant != admin.tenant_id:
        raise NotFound(f"{noun} not found")
