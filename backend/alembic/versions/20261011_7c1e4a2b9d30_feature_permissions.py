"""Feature permissions: roles and their permission keys in the database

Revision ID: 7c1e4a2b9d30
Revises: 6da655d49fbc
Create Date: 2026-10-11 10:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "7c1e4a2b9d30"
down_revision: str | Sequence[str] | None = "6da655d49fbc"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Frozen copy of the defaults at the time of writing; later key changes get their own migration.
PLATFORM_ONLY = {"tenants.manage", "roles.manage", "ai.manage"}
ALL = {
    "users.read",
    "users.manage_roles",
    "roles.manage",
    "content.manage",
    "catalog.manage",
    "wallet.manage",
    "sales.read",
    "audit.read",
    "ai.usage.read",
    "ai.manage",
    "tenants.manage",
    "ai.use",
    "ai.unmetered",
    "ai.content.draft",
    "ai.picks.draft",
    "ai.audit.search",
    "ai.sales.ask",
}
BUILTIN = [
    ("user", "Member", "A registered customer. Uses AI features paid from their wallet.", {"ai.use"}),
    (
        "tenant_admin",
        "Tenant admin",
        "Runs one tenant: people, content, catalogue and wallets.",
        ALL - PLATFORM_ONLY,
    ),
    ("super_admin", "Super admin", "Runs the whole platform. Always has every permission.", ALL),
]


def upgrade() -> None:
    roles = op.create_table(
        "roles",
        sa.Column("key", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=60), nullable=False),
        sa.Column("description", sa.String(length=300), nullable=False),
        sa.Column("is_builtin", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("key", name=op.f("pk_roles")),
        sa.UniqueConstraint("name", name=op.f("uq_roles_name")),
    )
    perms = op.create_table(
        "role_permissions",
        sa.Column("role_key", sa.String(length=40), nullable=False),
        sa.Column("permission", sa.String(length=64), nullable=False),
        sa.ForeignKeyConstraint(
            ["role_key"],
            ["roles.key"],
            name=op.f("fk_role_permissions_role_key_roles"),
            ondelete="CASCADE",
            onupdate="CASCADE",
        ),
        sa.PrimaryKeyConstraint("role_key", "permission", name=op.f("pk_role_permissions")),
    )
    op.bulk_insert(
        roles,
        [{"key": k, "name": n, "description": d, "is_builtin": True} for k, n, d, _ in BUILTIN],
    )
    op.bulk_insert(perms, [{"role_key": k, "permission": p} for k, _, _, ps in BUILTIN for p in sorted(ps)])

    op.alter_column("users", "role", type_=sa.String(length=40), existing_nullable=False)
    op.create_index(op.f("ix_users_role"), "users", ["role"], unique=False)
    op.create_foreign_key(
        op.f("fk_users_role_roles"),
        "users",
        "roles",
        ["role"],
        ["key"],
        ondelete="RESTRICT",
        onupdate="CASCADE",
    )


def downgrade() -> None:
    op.drop_constraint(op.f("fk_users_role_roles"), "users", type_="foreignkey")
    op.drop_index(op.f("ix_users_role"), table_name="users")
    # Users on custom roles fall back to member before the column narrows again.
    op.execute("UPDATE users SET role = 'user' WHERE role NOT IN ('user', 'tenant_admin', 'super_admin')")
    op.alter_column("users", "role", type_=sa.String(length=20), existing_nullable=False)
    op.drop_table("role_permissions")
    op.drop_table("roles")
