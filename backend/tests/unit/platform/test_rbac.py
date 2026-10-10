import uuid

from app.platform.rbac import ROLE_PERMISSIONS, Permission, Role, has_permission, scoped_tenant


def test_permissions() -> None:
    assert not ROLE_PERMISSIONS[Role.USER]
    assert has_permission("tenant_admin", Permission.USERS_READ)
    assert not has_permission("tenant_admin", Permission.TENANTS_MANAGE)
    assert ROLE_PERMISSIONS[Role.SUPER_ADMIN] == frozenset(Permission)


def test_scoped_tenant() -> None:
    own, other = uuid.uuid4(), uuid.uuid4()
    assert scoped_tenant("super_admin", own, other) == other
    assert scoped_tenant("super_admin", own, None) is None
    assert scoped_tenant("tenant_admin", own, other) == own
    assert scoped_tenant("tenant_admin", own, None) == own
