"""Add photo vault tables.

Revision ID: 0003_photo_vault
Revises: 0002_auth_email
Create Date: 2026-12-05
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003_photo_vault"
down_revision: Union[str, None] = "0002_auth_email"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "albums",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_albums_user_id", "albums", ["user_id"], unique=False)
    op.create_index(
        "uq_albums_user_name",
        "albums",
        ["user_id", sa.text("lower(name)")],
        unique=True,
    )

    op.create_table(
        "photos",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("album_id", sa.String(length=36), nullable=True),
        sa.Column("caption", sa.String(length=500), nullable=True),
        sa.Column("taken_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("tags", sa.JSON(), nullable=False),
        sa.Column("location", sa.String(length=200), nullable=True),
        sa.Column("favorite", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("mime_type", sa.String(length=100), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("storage_key", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["album_id"], ["albums.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_photos_user_created", "photos", ["user_id", "created_at"])
    op.create_index("ix_photos_user_taken", "photos", ["user_id", "taken_at"])
    op.create_index("ix_photos_user_favorite", "photos", ["user_id", "favorite"])
    op.create_index("ix_photos_user_album", "photos", ["user_id", "album_id"])

    op.create_table(
        "story_photos",
        sa.Column("story_id", sa.String(length=36), nullable=False),
        sa.Column("photo_id", sa.String(length=36), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["photo_id"], ["photos.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["story_id"], ["stories.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("story_id", "photo_id"),
        sa.UniqueConstraint("story_id", "position", name="uq_story_photos_position"),
    )
    op.create_index("ix_story_photos_photo_id", "story_photos", ["photo_id"])


def downgrade() -> None:
    op.drop_index("ix_story_photos_photo_id", table_name="story_photos")
    op.drop_table("story_photos")
    op.drop_index("ix_photos_user_album", table_name="photos")
    op.drop_index("ix_photos_user_favorite", table_name="photos")
    op.drop_index("ix_photos_user_taken", table_name="photos")
    op.drop_index("ix_photos_user_created", table_name="photos")
    op.drop_table("photos")
    op.drop_index("uq_albums_user_name", table_name="albums")
    op.drop_index("ix_albums_user_id", table_name="albums")
    op.drop_table("albums")
