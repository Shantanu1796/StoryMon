"""Add family circles, memberships, invitations, and story shares.

Revision ID: 0004_family_circles
Revises: 0003_photo_vault
Create Date: 2026-12-05
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0004_family_circles"
down_revision: Union[str, None] = "0003_photo_vault"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "family_circles",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_family_circles_owner_id", "family_circles", ["owner_id"])

    op.create_table(
        "family_memberships",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("circle_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False, server_default="member"),
        sa.Column("joined_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["circle_id"], ["family_circles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("circle_id", "user_id", name="uq_family_membership"),
    )
    op.create_index("ix_family_memberships_circle_id", "family_memberships", ["circle_id"])
    op.create_index("ix_family_memberships_user_id", "family_memberships", ["user_id"])

    op.create_table(
        "family_invites",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("circle_id", sa.String(length=36), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("invited_by_id", sa.String(length=36), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["circle_id"], ["family_circles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["invited_by_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_family_invites_circle_id", "family_invites", ["circle_id"])
    op.create_index("ix_family_invites_email", "family_invites", ["email"])
    op.create_index("ix_family_invites_invited_by_id", "family_invites", ["invited_by_id"])
    op.create_index(
        "ix_family_invites_token_hash", "family_invites", ["token_hash"], unique=True
    )

    op.create_table(
        "story_shares",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("story_id", sa.String(length=36), nullable=False),
        sa.Column("circle_id", sa.String(length=36), nullable=False),
        sa.Column("shared_by_id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["story_id"], ["stories.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["circle_id"], ["family_circles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shared_by_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("story_id", "circle_id", name="uq_story_share"),
    )
    op.create_index("ix_story_shares_story_id", "story_shares", ["story_id"])
    op.create_index("ix_story_shares_circle_id", "story_shares", ["circle_id"])
    op.create_index("ix_story_shares_shared_by_id", "story_shares", ["shared_by_id"])


def downgrade() -> None:
    op.drop_index("ix_story_shares_shared_by_id", table_name="story_shares")
    op.drop_index("ix_story_shares_circle_id", table_name="story_shares")
    op.drop_index("ix_story_shares_story_id", table_name="story_shares")
    op.drop_table("story_shares")
    op.drop_index("ix_family_invites_token_hash", table_name="family_invites")
    op.drop_index("ix_family_invites_invited_by_id", table_name="family_invites")
    op.drop_index("ix_family_invites_email", table_name="family_invites")
    op.drop_index("ix_family_invites_circle_id", table_name="family_invites")
    op.drop_table("family_invites")
    op.drop_index("ix_family_memberships_user_id", table_name="family_memberships")
    op.drop_index("ix_family_memberships_circle_id", table_name="family_memberships")
    op.drop_table("family_memberships")
    op.drop_index("ix_family_circles_owner_id", table_name="family_circles")
    op.drop_table("family_circles")
