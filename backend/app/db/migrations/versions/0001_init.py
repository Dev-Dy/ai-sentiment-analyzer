"""init

Revision ID: 0001_init
Revises:
Create Date: 2026-04-23
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0001_init"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "analysis_cache",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("input_hash", sa.String(length=64), nullable=False),
        sa.Column("input_preview", sa.String(length=200), nullable=False),
        sa.Column("normalized_len", sa.Integer(), nullable=False),
        sa.Column("model", sa.String(length=80), nullable=False),
        sa.Column("result_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column(
            "last_accessed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
        ),
        sa.Column("access_count", sa.Integer(), server_default="0", nullable=False),
    )
    op.create_index("ix_analysis_cache_input_hash", "analysis_cache", ["input_hash"], unique=True)

    op.create_table(
        "audit_event",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("event_type", sa.String(length=60), nullable=False),
        sa.Column("ip", sa.String(length=80), nullable=False),
        sa.Column("input_hash", sa.String(length=64), nullable=True),
        sa.Column("detail", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )


def downgrade() -> None:
    op.drop_table("audit_event")
    op.drop_index("ix_analysis_cache_input_hash", table_name="analysis_cache")
    op.drop_table("analysis_cache")
