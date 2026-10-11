import importlib.util
import uuid
from pathlib import Path

from app.platform.rbac import (
    DEFAULT_PERMISSIONS,
    INFO,
    PLATFORM_ONLY,
    Permission,
    Role,
    effective,
    scoped_tenant,
)


def test_every_permission_is_described() -> None:
    assert set(INFO) == set(Permission)


def test_effective_permissions() -> None:
    assert effective("super_admin", []) == frozenset(Permission)
    assert effective("user", ["ai.use"]) == {Permission.AI_USE}
    # Keys removed from code are ignored, and platform keys never reach another role.
    assert effective("content_editor", ["content.manage", "gone.key", "tenants.manage"]) == {
        Permission.CONTENT_MANAGE
    }


def test_defaults() -> None:
    assert DEFAULT_PERMISSIONS[Role.USER] == {Permission.AI_USE}
    assert not DEFAULT_PERMISSIONS[Role.TENANT_ADMIN] & PLATFORM_ONLY
    assert Permission.AI_UNMETERED in DEFAULT_PERMISSIONS[Role.TENANT_ADMIN]


def test_migration_seeds_the_defaults() -> None:
    path = next(Path(__file__).parents[3].glob("alembic/versions/*_feature_permissions.py"))
    spec = importlib.util.spec_from_file_location("feature_permissions", path)
    assert spec and spec.loader
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    seeded = {key: perms for key, _, _, perms in migration.BUILTIN}
    assert seeded == {role.value: {p.value for p in perms} for role, perms in DEFAULT_PERMISSIONS.items()}


def test_scoped_tenant() -> None:
    own, other = uuid.uuid4(), uuid.uuid4()
    assert scoped_tenant("super_admin", own, other) == other
    assert scoped_tenant("super_admin", own, None) is None
    assert scoped_tenant("tenant_admin", own, other) == own
    assert scoped_tenant("tenant_admin", own, None) == own
