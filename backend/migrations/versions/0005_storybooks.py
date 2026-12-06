"""Add storybook agent tables.

Revision ID: 0005_storybooks
Revises: 0004_family_circles
Create Date: 2026-12-05
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_storybooks"
down_revision: str | None = "0004_family_circles"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "storybooks",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("story_id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("style_guide", sa.Text(), nullable=True),
        sa.Column("cover_page_number", sa.Integer(), nullable=True),
        sa.Column("page_count", sa.Integer(), nullable=False),
        sa.Column("provider", sa.String(length=60), nullable=False),
        sa.Column("model", sa.String(length=120), nullable=False),
        sa.Column("cost_estimate", sa.Float(), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["story_id"], ["stories.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_storybooks_story_id", "storybooks", ["story_id"])
    op.create_index("ix_storybooks_owner_id", "storybooks", ["owner_id"])
    op.create_index("ix_storybooks_owner_created", "storybooks", ["owner_id", "created_at"])

    op.create_table(
        "storybook_pages",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("storybook_id", sa.String(length=36), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("prompt", sa.Text(), nullable=False),
        sa.Column("image_storage_key", sa.String(length=255), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["storybook_id"], ["storybooks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "storybook_id", "page_number", name="uq_storybook_pages_number"
        ),
    )
    op.create_index(
        "ix_storybook_pages_storybook_id", "storybook_pages", ["storybook_id"]
    )

    op.create_table(
        "storybook_events",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("storybook_id", sa.String(length=36), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("type", sa.String(length=40), nullable=False),
        sa.Column("agent", sa.String(length=80), nullable=True),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["storybook_id"], ["storybooks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_storybook_events_storybook_id", "storybook_events", ["storybook_id"])
    op.create_index(
        "ix_storybook_events_book_seq", "storybook_events", ["storybook_id", "seq"]
    )


def downgrade() -> None:
    op.drop_index("ix_storybook_events_book_seq", table_name="storybook_events")
    op.drop_index("ix_storybook_events_storybook_id", table_name="storybook_events")
    op.drop_table("storybook_events")
    op.drop_index("ix_storybook_pages_storybook_id", table_name="storybook_pages")
    op.drop_table("storybook_pages")
    op.drop_index("ix_storybooks_owner_created", table_name="storybooks")
    op.drop_index("ix_storybooks_owner_id", table_name="storybooks")
    op.drop_index("ix_storybooks_story_id", table_name="storybooks")
    op.drop_table("storybooks")
