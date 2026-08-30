"""add generic action metadata and schedules"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0005_add_actions_and_schedules"
down_revision = "0004_add_pack_installations"
branch_labels = None
depends_on = None


def jsonb_default() -> sa.TextClause:
    return sa.text("'{}'::jsonb")


def upgrade() -> None:
    op.add_column(
        "actions",
        sa.Column("pack_id", sa.String(length=128), nullable=True),
    )
    op.add_column(
        "actions",
        sa.Column("workflow_id", sa.String(length=128), nullable=True),
    )
    op.add_column(
        "actions",
        sa.Column("dedup_key", sa.String(length=256), nullable=True),
    )
    op.add_column(
        "actions",
        sa.Column("failure_reason", sa.Text(), nullable=True),
    )
    op.execute(
        "UPDATE actions "
        "SET pack_id = 'legacy', workflow_id = 'legacy', "
        "dedup_key = 'legacy:' || id "
        "WHERE pack_id IS NULL"
    )
    op.alter_column("actions", "pack_id", nullable=False)
    op.alter_column("actions", "workflow_id", nullable=False)
    op.alter_column("actions", "dedup_key", nullable=False)
    op.create_index(
        "uq_actions_subject_dedup_key",
        "actions",
        ["subject_id", "dedup_key"],
        unique=True,
    )

    op.create_table(
        "schedules",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("subject_id", sa.String(length=128), nullable=False),
        sa.Column("pack_id", sa.String(length=128), nullable=False),
        sa.Column("workflow_id", sa.String(length=128), nullable=False),
        sa.Column(
            "enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.Column("schedule_rule", sa.String(length=256), nullable=False),
        sa.Column(
            "quiet_hours",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=jsonb_default(),
        ),
        sa.Column(
            "cooldown_seconds",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "configuration",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=jsonb_default(),
        ),
        sa.Column("next_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["subject_id"], ["subjects.id"], ondelete="CASCADE"
        ),
    )
    op.create_index("ix_schedules_subject_id", "schedules", ["subject_id"])
    op.create_index(
        "ix_schedules_due",
        "schedules",
        ["enabled", "next_run_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_schedules_due", table_name="schedules")
    op.drop_index("ix_schedules_subject_id", table_name="schedules")
    op.drop_table("schedules")
    op.drop_index("uq_actions_subject_dedup_key", table_name="actions")
    op.drop_column("actions", "failure_reason")
    op.drop_column("actions", "dedup_key")
    op.drop_column("actions", "workflow_id")
    op.drop_column("actions", "pack_id")
