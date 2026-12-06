from __future__ import annotations

from typing import Any, Protocol

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.storybook import Storybook, StorybookEvent


class EventSink(Protocol):
    def __call__(
        self,
        event_type: str,
        *,
        agent: str | None = None,
        title: str = "",
        payload: dict[str, Any] | None = None,
    ) -> None: ...

    def emit(
        self,
        event_type: str,
        *,
        agent: str | None = None,
        title: str = "",
        payload: dict[str, Any] | None = None,
    ) -> None: ...


class StorybookEventEmitter:
    """Writes the reasoning trace to the database with a monotonic sequence."""

    def __init__(self, storybook: Storybook, db: Session) -> None:
        self.storybook = storybook
        self.db = db
        self._seq: int | None = None

    def _next_seq(self) -> int:
        if self._seq is None:
            current = self.db.scalar(
                select(func.max(StorybookEvent.seq)).where(
                    StorybookEvent.storybook_id == self.storybook.id
                )
            )
            self._seq = int(current or 0)
        self._seq += 1
        return self._seq

    def emit(
        self,
        event_type: str,
        *,
        agent: str | None = None,
        title: str = "",
        payload: dict[str, Any] | None = None,
    ) -> None:
        event = StorybookEvent(
            storybook_id=self.storybook.id,
            seq=self._next_seq(),
            type=event_type,
            agent=agent,
            title=title[:300],
            payload=payload or {},
        )
        self.db.add(event)
        self.db.commit()

    __call__ = emit
