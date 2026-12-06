from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def _now() -> datetime:
    return datetime.now(UTC)


class FamilyCircle(Base):
    __tablename__ = "family_circles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    owner_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, onupdate=_now
    )

    owner: Mapped["User"] = relationship(foreign_keys=[owner_id])  # noqa: F821
    memberships: Mapped[list["FamilyMembership"]] = relationship(
        back_populates="circle",
        cascade="all, delete-orphan",
    )
    invites: Mapped[list["FamilyInvite"]] = relationship(
        back_populates="circle",
        cascade="all, delete-orphan",
    )
    story_shares: Mapped[list["StoryShare"]] = relationship(
        back_populates="circle",
        cascade="all, delete-orphan",
    )


class FamilyMembership(Base):
    __tablename__ = "family_memberships"
    __table_args__ = (UniqueConstraint("circle_id", "user_id", name="uq_family_membership"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    circle_id: Mapped[str] = mapped_column(
        ForeignKey("family_circles.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(String(16), default="member")
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    circle: Mapped[FamilyCircle] = relationship(back_populates="memberships")
    user: Mapped["User"] = relationship(foreign_keys=[user_id])  # noqa: F821


class FamilyInvite(Base):
    __tablename__ = "family_invites"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    circle_id: Mapped[str] = mapped_column(
        ForeignKey("family_circles.id", ondelete="CASCADE"), index=True
    )
    email: Mapped[str] = mapped_column(String(320), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    invited_by_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    circle: Mapped[FamilyCircle] = relationship(back_populates="invites")
    invited_by: Mapped["User"] = relationship(foreign_keys=[invited_by_id])  # noqa: F821


class StoryShare(Base):
    __tablename__ = "story_shares"
    __table_args__ = (UniqueConstraint("story_id", "circle_id", name="uq_story_share"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    story_id: Mapped[str] = mapped_column(
        ForeignKey("stories.id", ondelete="CASCADE"), index=True
    )
    circle_id: Mapped[str] = mapped_column(
        ForeignKey("family_circles.id", ondelete="CASCADE"), index=True
    )
    shared_by_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    story: Mapped["Story"] = relationship(foreign_keys=[story_id])  # noqa: F821
    circle: Mapped[FamilyCircle] = relationship(back_populates="story_shares")
    shared_by: Mapped["User"] = relationship(foreign_keys=[shared_by_id])  # noqa: F821
