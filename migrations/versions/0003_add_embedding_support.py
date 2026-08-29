"""add embedding support"""

from __future__ import annotations

from alembic import op
from pgvector.sqlalchemy import VECTOR
import sqlalchemy as sa


revision = "0003_add_embedding_support"
down_revision = "0002_remove_unused_embedding"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.add_column("objects", sa.Column("embedding", VECTOR(), nullable=True))
    op.add_column(
        "objects",
        sa.Column("embedding_model", sa.String(length=256), nullable=True),
    )
    op.create_index("ix_objects_embedding_model", "objects", ["embedding_model"])


def downgrade() -> None:
    op.drop_index("ix_objects_embedding_model", table_name="objects")
    op.drop_column("objects", "embedding_model")
    op.drop_column("objects", "embedding")
