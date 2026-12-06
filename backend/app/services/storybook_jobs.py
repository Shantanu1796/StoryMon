from __future__ import annotations

import logging
import threading
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import SessionLocal
from app.models.photo import Photo, StoryPhoto
from app.models.story import Story
from app.models.storybook import Storybook
from app.services.storybook_events import StorybookEventEmitter
from app.services.storybook_pipeline import StorybookContext, StorybookPipeline
from app.storage.photos import get_photo_storage

logger = logging.getLogger(__name__)

ACTIVE_STATUSES = ("queued", "running")


def enqueue_storybook(db: Session, story: Story, owner_id: str) -> Storybook:
    existing = db.scalar(
        select(Storybook).where(
            Storybook.story_id == story.id,
            Storybook.owner_id == owner_id,
            Storybook.status.in_(ACTIVE_STATUSES),
        )
    )
    if existing is not None:
        return existing
    storybook = Storybook(
        story_id=story.id,
        owner_id=owner_id,
        title=story.title,
        status="queued",
    )
    db.add(storybook)
    db.commit()
    db.refresh(storybook)
    return storybook


def _reference_images(db: Session, story: Story) -> list[bytes]:
    storage = get_photo_storage()
    links = db.scalars(
        select(StoryPhoto)
        .where(StoryPhoto.story_id == story.id)
        .order_by(StoryPhoto.position)
    ).all()
    images: list[bytes] = []
    for link in links:
        photo = db.get(Photo, link.photo_id)
        if photo is None:
            continue
        try:
            path = storage.path(photo.storage_key, "display.webp")
        except ValueError:
            continue
        if not path.exists():
            continue
        images.append(path.read_bytes())
        if len(images) >= 8:
            break
    return images


def run_storybook(db: Session, storybook: Storybook) -> bool:
    story = db.get(Story, storybook.story_id)
    if story is None:
        storybook.status = "failed"
        storybook.error = "The source story no longer exists."
        db.commit()
        return False

    storybook.status = "running"
    storybook.started_at = datetime.now(UTC)
    storybook.error = None
    db.commit()

    emit = StorybookEventEmitter(storybook, db)
    emit.emit(
        "run.started",
        agent="supervisor",
        title="Gathering your memories",
        payload={"story_id": story.id, "storybook_id": storybook.id},
    )

    context = StorybookContext(
        storybook_id=storybook.id,
        owner_id=storybook.owner_id,
        story_title=story.title,
        child=story.child,
        theme=story.theme,
        answers=story.answers or {},
        page_count=settings.storybook_max_pages,
        reference_images=_reference_images(db, story),
    )

    try:
        StorybookPipeline(db).run(storybook, story, context, emit)
        return True
    except Exception as error:
        logger.exception("Storybook generation failed for %s", storybook.id)
        db.rollback()
        storybook.status = "failed"
        storybook.error = str(error)[:2000]
        db.commit()
        emit.emit(
            "run.failed",
            agent="supervisor",
            title="We hit a snag while making your book.",
            payload={"error": str(error)[:500]},
        )
        return False


def _reclaim_stale(db: Session) -> None:
    cutoff = datetime.now(UTC) - timedelta(seconds=settings.storybook_job_timeout_seconds)
    stale = db.scalars(
        select(Storybook).where(
            Storybook.status == "running", Storybook.started_at < cutoff
        )
    ).all()
    for storybook in stale:
        storybook.status = "failed"
        storybook.error = "Generation timed out."
    if stale:
        db.commit()


def run_next_storybook(db: Session) -> Storybook | None:
    _reclaim_stale(db)
    while True:
        storybook = db.scalar(
            select(Storybook)
            .where(Storybook.status == "queued")
            .order_by(Storybook.created_at)
            .limit(1)
        )
        if storybook is None:
            return None
        claimed = db.execute(
            update(Storybook)
            .where(Storybook.id == storybook.id, Storybook.status == "queued")
            .values(status="running", started_at=datetime.now(UTC))
        ).rowcount
        db.commit()
        if claimed:
            run_storybook(db, storybook)
            return storybook
        db.expire_all()


class _Worker(threading.Thread):
    def __init__(self) -> None:
        super().__init__(daemon=True, name="storybook-worker")
        self._stop = threading.Event()

    def stop(self) -> None:
        self._stop.set()

    def run(self) -> None:
        while not self._stop.is_set():
            try:
                with SessionLocal() as db:
                    processed = run_next_storybook(db)
            except Exception:
                logger.exception("Storybook worker iteration failed")
                processed = None
            if processed is None:
                self._stop.wait(max(0.1, settings.storybook_worker_poll_seconds))


_worker: _Worker | None = None
_lock = threading.Lock()


def start_storybook_worker() -> None:
    global _worker
    with _lock:
        if _worker is not None and _worker.is_alive():
            return
        _worker = _Worker()
        _worker.start()


def stop_storybook_worker() -> None:
    global _worker
    with _lock:
        if _worker is not None:
            _worker.stop()
            _worker.join(timeout=5)
            _worker = None
