"""remove unused embedding column"""

from __future__ import annotations

from alembic import op


revision = "0002_remove_unused_embedding"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE objects DROP COLUMN IF EXISTS embedding")


def downgrade() -> None:
    pass
