"""A suggestion can come from a what-if comparison, not only a copilot message

Revision ID: b7e2c9f4d1a8
Revises: a1d4f7c2e9b6
Create Date: 2026-10-11 22:10:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b7e2c9f4d1a8"
down_revision: str | Sequence[str] | None = "a1d4f7c2e9b6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column("ai_proposals", "message_id", existing_type=sa.Uuid(), nullable=True)


def downgrade() -> None:
    op.execute("DELETE FROM ai_proposals WHERE message_id IS NULL")
    op.alter_column("ai_proposals", "message_id", existing_type=sa.Uuid(), nullable=False)
