from __future__ import annotations

import json
import time
from typing import Annotated

import jwt
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import FileResponse, Response, StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import CurrentUser, DbSession
from app.models.storybook import Storybook, StorybookEvent, StorybookPage
from app.models.user import User
from app.schemas.storybook import (
    StorybookEventRead,
    StorybookListItem,
    StorybookPageRead,
    StorybookRead,
)
from app.services.media import (
    create_storybook_token,
    decode_storybook_token,
)
from app.services.storybook_pdf import build_storybook_pdf, storybook_pdf_filename
from app.storage.storybooks import StorybookStorage, get_storybook_storage

router = APIRouter()
StorybookStorageDep = Annotated[StorybookStorage, Depends(get_storybook_storage)]


def _owned_storybook_or_404(db: Session, storybook_id: str, user_id: str) -> Storybook:
    storybook = db.scalar(
        select(Storybook)
        .where(Storybook.id == storybook_id, Storybook.owner_id == user_id)
        .options(selectinload(Storybook.pages))
    )
    if storybook is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Storybook not found")
    return storybook


def _page_image_url(storybook: Storybook, user: User, page: StorybookPage) -> str | None:
    if not page.image_storage_key:
        return None
    token = create_storybook_token(
        storybook.id, user.id, user.token_version, "page", page.page_number
    )
    return f"/storybooks/{storybook.id}/pages/{page.page_number}/image?token={token}"


def storybook_to_read(storybook: Storybook, user: User) -> StorybookRead:
    return StorybookRead(
        id=storybook.id,
        story_id=storybook.story_id,
        status=storybook.status,
        title=storybook.title,
        summary=storybook.summary,
        style_guide=storybook.style_guide,
        cover_page_number=storybook.cover_page_number,
        page_count=storybook.page_count,
        provider=storybook.provider,
        model=storybook.model,
        cost_estimate=storybook.cost_estimate,
        error=storybook.error,
        created_at=storybook.created_at,
        updated_at=storybook.updated_at,
        events_url=(
            f"/storybooks/{storybook.id}/events?token="
            f"{create_storybook_token(storybook.id, user.id, user.token_version, 'events')}"
        ),
        pages=[
            StorybookPageRead(
                page_number=page.page_number,
                text=page.text,
                status=page.status,
                image_url=_page_image_url(storybook, user, page),
            )
            for page in storybook.pages
        ],
    )


def _cover_url(storybook: Storybook, user: User) -> str | None:
    pages = storybook.pages
    if not pages:
        return None
    cover_number = storybook.cover_page_number or 1
    ordered = sorted(pages, key=lambda page: page.page_number)
    for page in ordered:
        if page.page_number == cover_number and page.image_storage_key:
            return _page_image_url(storybook, user, page)
    for page in ordered:
        if page.image_storage_key:
            return _page_image_url(storybook, user, page)
    return None


def storybook_to_item(storybook: Storybook, user: User) -> StorybookListItem:
    return StorybookListItem(
        id=storybook.id,
        story_id=storybook.story_id,
        status=storybook.status,
        title=storybook.title,
        page_count=storybook.page_count,
        cover_url=_cover_url(storybook, user),
        created_at=storybook.created_at,
    )


def _authorize_token_user(db: Session, payload: dict) -> User:
    owner = db.get(User, payload["uid"])
    if owner is None or owner.token_version != payload["ver"]:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid storybook token"
        )
    return owner


@router.get("", response_model=list[StorybookListItem])
def list_storybooks(current_user: CurrentUser, db: DbSession) -> list[StorybookListItem]:
    storybooks = db.scalars(
        select(Storybook)
        .where(Storybook.owner_id == current_user.id)
        .options(selectinload(Storybook.pages))
        .order_by(Storybook.created_at.desc())
    ).all()
    return [storybook_to_item(storybook, current_user) for storybook in storybooks]


@router.get("/{storybook_id}", response_model=StorybookRead)
def get_storybook(
    storybook_id: str, current_user: CurrentUser, db: DbSession
) -> StorybookRead:
    storybook = _owned_storybook_or_404(db, storybook_id, current_user.id)
    return storybook_to_read(storybook, current_user)


@router.get("/{storybook_id}/export.pdf")
def export_storybook_pdf(
    storybook_id: str,
    current_user: CurrentUser,
    db: DbSession,
    storage: StorybookStorageDep,
):
    storybook = _owned_storybook_or_404(db, storybook_id, current_user.id)
    if storybook.status != "completed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "storybook_not_ready",
                "message": "Your storybook is still being created. Try again in a moment.",
            },
        )
    pdf = build_storybook_pdf(storybook, storage)
    filename = storybook_pdf_filename(storybook.title)
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/{storybook_id}/retry", response_model=StorybookRead, status_code=202)
def retry_storybook(
    storybook_id: str, current_user: CurrentUser, db: DbSession
) -> StorybookRead:
    storybook = _owned_storybook_or_404(db, storybook_id, current_user.id)
    if storybook.status in {"queued", "running"}:
        return storybook_to_read(storybook, current_user)
    storybook.status = "queued"
    storybook.error = None
    storybook.started_at = None
    for page in storybook.pages:
        page.status = "pending"
    db.commit()
    db.refresh(storybook)
    return storybook_to_read(storybook, current_user)


@router.get("/{storybook_id}/pages/{page_number}/image")
def get_page_image(
    storybook_id: str,
    page_number: int,
    token: str,
    db: DbSession,
    storage: StorybookStorageDep,
):
    try:
        payload = decode_storybook_token(token)
    except jwt.InvalidTokenError as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid storybook token"
        ) from error
    if (
        payload["sub"] != storybook_id
        or payload["scope"] != "page"
        or payload.get("page") != page_number
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid storybook token"
        )
    owner = _authorize_token_user(db, payload)
    storybook = db.scalar(
        select(Storybook).where(
            Storybook.id == storybook_id, Storybook.owner_id == owner.id
        )
    )
    if storybook is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Storybook not found")
    page = db.scalar(
        select(StorybookPage).where(
            StorybookPage.storybook_id == storybook_id,
            StorybookPage.page_number == page_number,
        )
    )
    if page is None or not page.image_storage_key:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Page image not found")
    path = storage.path(page.image_storage_key)
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Page image not found")
    return FileResponse(
        path, media_type="image/png", headers={"Cache-Control": "private, max-age=86400"}
    )


def _sse_event(event: StorybookEvent) -> str:
    data = {
        "seq": event.seq,
        "type": event.type,
        "agent": event.agent,
        "title": event.title,
        "payload": event.payload or {},
        "created_at": event.created_at.isoformat() if event.created_at else None,
    }
    return f"id: {event.seq}\nevent: {event.type}\ndata: {json.dumps(data, default=str)}\n\n"


@router.get("/{storybook_id}/events")
def stream_events(
    storybook_id: str,
    request: Request,
    db: DbSession,
    token: str = Query(...),
    after: int = Query(default=0, ge=0),
):
    try:
        payload = decode_storybook_token(token)
    except jwt.InvalidTokenError as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid storybook token"
        ) from error
    if payload["sub"] != storybook_id or payload["scope"] != "events":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid storybook token"
        )
    owner = _authorize_token_user(db, payload)
    storybook = db.scalar(
        select(Storybook).where(
            Storybook.id == storybook_id, Storybook.owner_id == owner.id
        )
    )
    if storybook is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Storybook not found")

    last_event_id = request.headers.get("last-event-id")
    if last_event_id and last_event_id.isdigit():
        after = max(after, int(last_event_id))

    def generate():
        last_seq = after
        while True:
            db.expire_all()
            events = db.scalars(
                select(StorybookEvent)
                .where(
                    StorybookEvent.storybook_id == storybook_id,
                    StorybookEvent.seq > last_seq,
                )
                .order_by(StorybookEvent.seq)
            ).all()
            terminal = False
            for event in events:
                last_seq = event.seq
                if event.type in {"storybook.completed", "run.failed"}:
                    terminal = True
                yield _sse_event(event)
            current = db.scalar(
                select(Storybook.status).where(Storybook.id == storybook_id)
            )
            if terminal or (current in {"completed", "failed"} and not events):
                yield "event: stream.end\ndata: {}\n\n"
                return
            if not events:
                time.sleep(0.5)

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


__all__ = [
    "StorybookEventRead",
    "router",
    "storybook_to_item",
    "storybook_to_read",
]
