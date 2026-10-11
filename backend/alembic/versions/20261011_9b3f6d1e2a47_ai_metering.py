"""AI metering: features on usage rows, platform settings, feature overrides and outcome events

Revision ID: 9b3f6d1e2a47
Revises: 7c1e4a2b9d30
Create Date: 2026-10-11 14:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "9b3f6d1e2a47"
down_revision: str | Sequence[str] | None = "7c1e4a2b9d30"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("ai_usage", sa.Column("feature", sa.String(length=40), nullable=True))
    op.add_column("ai_usage", sa.Column("prompt_version", sa.String(length=32), nullable=True))
    op.add_column(
        "ai_usage",
        sa.Column("charge_inr", sa.Numeric(precision=10, scale=2), server_default="0", nullable=False),
    )
    # Earlier rows came from the only two features there were; their purposes become capabilities.
    op.execute(
        "UPDATE ai_usage SET feature = CASE purpose WHEN 'copilot' THEN 'copilot.chat' "
        "ELSE 'insights.refresh' END, purpose = CASE purpose WHEN 'copilot' THEN 'ask' ELSE purpose END"
    )
    op.alter_column("ai_usage", "feature", nullable=False)
    op.create_index("ix_ai_usage_created", "ai_usage", ["created_at"])

    op.create_table(
        "ai_settings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("monthly_budget_usd", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("user_daily_limit", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ai_settings")),
    )
    op.execute(
        "INSERT INTO ai_settings (id, enabled, monthly_budget_usd, user_daily_limit) VALUES (1, true, 20, 50)"
    )

    op.create_table(
        "ai_feature_settings",
        sa.Column("feature", sa.String(length=40), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("price_inr", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("feature", name=op.f("pk_ai_feature_settings")),
    )

    op.create_table(
        "ai_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("feature", sa.String(length=40), nullable=False),
        sa.Column("event", sa.String(length=16), nullable=False),
        sa.Column("ref_id", sa.Uuid(), nullable=True),
        sa.Column("reason", sa.String(length=16), nullable=True),
        sa.Column(
            "day", sa.Date(), server_default=sa.text("(now() AT TIME ZONE 'utc')::date"), nullable=False
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["tenants.id"], name=op.f("fk_ai_events_tenant_id_tenants"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_ai_events_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ai_events")),
    )
    op.create_index(
        "uq_ai_events_once",
        "ai_events",
        ["user_id", "feature", "event", "day", "ref_id"],
        unique=True,
        postgresql_nulls_not_distinct=True,
    )
    op.create_index("ix_ai_events_tenant_day", "ai_events", ["tenant_id", "day"])


def downgrade() -> None:
    op.drop_index("ix_ai_events_tenant_day", table_name="ai_events")
    op.drop_index("uq_ai_events_once", table_name="ai_events")
    op.drop_table("ai_events")
    op.drop_table("ai_feature_settings")
    op.drop_table("ai_settings")
    op.drop_index("ix_ai_usage_created", table_name="ai_usage")
    op.execute("UPDATE ai_usage SET purpose = 'copilot' WHERE purpose = 'ask'")
    op.drop_column("ai_usage", "charge_inr")
    op.drop_column("ai_usage", "prompt_version")
    op.drop_column("ai_usage", "feature")
