from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import JSON, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Story(Base):
    __tablename__ = "stories"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    owner_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(180))
    child: Mapped[str] = mapped_column(String(100))
    theme: Mapped[str] = mapped_column(String(50))
    status: Mapped[str] = mapped_column(String(30), default="ready")
    cover: Mapped[str] = mapped_column(String(30), default="forest")
    answers: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

    owner: Mapped["User"] = relationship(back_populates="stories")  # noqa: F821
    photo_links: Mapped[list["StoryPhoto"]] = relationship(  # noqa: F821
        back_populates="story",
        cascade="all, delete-orphan",
        order_by="StoryPhoto.position",
    )

    @property
    def photo_ids(self) -> list[str]:
        return [link.photo_id for link in self.photo_links]

