"""Help questions the help bot couldn't answer, kept for admins' FAQ suggestions

Revision ID: a1d4f7c2e9b6
Revises: e5a9c3d7b1f2
Create Date: 2026-10-11 19:20:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a1d4f7c2e9b6"
down_revision: str | Sequence[str] | None = "e5a9c3d7b1f2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "help_questions",
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("question", sa.String(length=500), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            name=op.f("fk_help_questions_tenant_id_tenants"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_help_questions")),
    )
    op.create_index(
        "ix_help_questions_tenant_open",
        "help_questions",
        ["tenant_id", "resolved_at", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_help_questions_tenant_open", table_name="help_questions")
    op.drop_table("help_questions")
