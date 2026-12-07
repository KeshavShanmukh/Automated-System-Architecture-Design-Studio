"""add_architecture_decisions

Revision ID: a1c3d5e7f901
Revises: 6827173e27ba
Create Date: 2026-12-07 12:30:00.000000
"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "a1c3d5e7f901"
down_revision: str | None = "6827173e27ba"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "architecture_decisions",
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("context", sa.Text(), nullable=False),
        sa.Column("decision", sa.Text(), nullable=False),
        sa.Column("consequences", sa.Text(), nullable=False),
        sa.Column("tags_json", sa.JSON(), nullable=False),
        sa.Column("supersedes_id", sa.String(length=36), nullable=True),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["supersedes_id"], ["architecture_decisions.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project_id", "number", name="uq_adr_project_number"),
    )
    with op.batch_alter_table("architecture_decisions", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_architecture_decisions_project_id"), ["project_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_architecture_decisions_status"), ["status"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("architecture_decisions", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_architecture_decisions_status"))
        batch_op.drop_index(batch_op.f("ix_architecture_decisions_project_id"))
    op.drop_table("architecture_decisions")
