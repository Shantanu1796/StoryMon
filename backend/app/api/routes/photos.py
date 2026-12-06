from datetime import UTC, date, datetime, time
from pathlib import Path
from typing import Annotated, Literal
from uuid import uuid4

import jwt
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import Text, cast, func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, DbSession
from app.core.config import settings
from app.models.photo import Album, Photo
from app.models.user import User
from app.schemas.photo import (
    BulkRequest,
    BulkResponse,
    PhotoList,
    PhotoRead,
    PhotoUpdate,
    UsageResponse,
)
from app.services.images import UnsupportedImage, process_upload
from app.services.media import decode_media_token
from app.services.photos import (
    MIME_EXTENSIONS,
    normalize_upload_tags,
    photo_count,
    photo_to_read,
)
from app.storage.photos import PhotoStorage, get_photo_storage

router = APIRouter()
PhotoStorageDep = Annotated[PhotoStorage, Depends(get_photo_storage)]


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _owned_photo_or_404(photo_id: str, user_id: str, db: Session) -> Photo:
    photo = db.scalar(select(Photo).where(Photo.id == photo_id, Photo.user_id == user_id))
    if photo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Photo not found")
    return photo


def _owned_album_or_404(album_id: str, user_id: str, db: Session) -> Album:
    album = db.scalar(select(Album).where(Album.id == album_id, Album.user_id == user_id))
    if album is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Album not found")
    return album


def _ensure_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


@router.post("", response_model=PhotoRead, status_code=status.HTTP_201_CREATED)
async def upload_photo(
    current_user: CurrentUser,
    db: DbSession,
    storage: PhotoStorageDep,
    file: Annotated[UploadFile, File()],
    caption: Annotated[str | None, Form(max_length=500)] = None,
    album_id: Annotated[str | None, Form()] = None,
    tags: Annotated[str | None, Form()] = None,
    location: Annotated[str | None, Form(max_length=200)] = None,
    taken_at: Annotated[datetime | None, Form()] = None,
    favorite: Annotated[bool, Form()] = False,
) -> PhotoRead:
    data = await file.read(settings.max_photo_bytes + 1)
    if len(data) > settings.max_photo_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail={
                "code": "photo_too_large",
                "message": "Photos must be 10 MB or smaller.",
            },
        )
    if photo_count(db, current_user.id) >= settings.max_photos_per_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "photo_limit",
                "message": "You have reached the 500 photo limit.",
            },
        )
    if album_id:
        _owned_album_or_404(album_id, current_user.id, db)

    try:
        processed = process_upload(data, _ensure_utc(taken_at) if taken_at else None)
    except UnsupportedImage as error:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail={"code": "invalid_image", "message": str(error)},
        ) from error

    photo_id = str(uuid4())
    storage_key = f"{current_user.id}/{photo_id}"
    try:
        storage.save_original(storage_key, processed.extension, data)
        storage.save_derived(storage_key, "display.webp", processed.display)
        storage.save_derived(storage_key, "thumb.webp", processed.thumb)
        photo = Photo(
            id=photo_id,
            user_id=current_user.id,
            album_id=album_id or None,
            caption=caption.strip() if caption else None,
            taken_at=processed.taken_at,
            tags=normalize_upload_tags(tags),
            location=location.strip() if location else None,
            favorite=favorite,
            original_filename=(file.filename or f"photo{processed.extension}")[:255],
            mime_type=processed.mime_type,
            size_bytes=len(data),
            width=processed.width,
            height=processed.height,
            storage_key=storage_key,
        )
        db.add(photo)
        db.commit()
        db.refresh(photo)
    except Exception:
        db.rollback()
        try:
            storage.delete(storage_key)
        except OSError:
            pass
        raise
    return photo_to_read(photo, current_user)


@router.get("", response_model=PhotoList)
def list_photos(
    current_user: CurrentUser,
    db: DbSession,
    q: str | None = None,
    album_id: str | None = None,
    favorite: bool | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    sort: Literal["newest", "oldest", "taken"] = "newest",
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PhotoList:
    statement = select(Photo).outerjoin(Album, Photo.album_id == Album.id)
    filters = [Photo.user_id == current_user.id]
    if q:
        pattern = f"%{_escape_like(q.strip())}%"
        filters.append(
            or_(
                Photo.caption.ilike(pattern, escape="\\"),
                Photo.original_filename.ilike(pattern, escape="\\"),
                Photo.location.ilike(pattern, escape="\\"),
                cast(Photo.tags, Text).ilike(pattern, escape="\\"),
                Album.name.ilike(pattern, escape="\\"),
            )
        )
    if album_id == "unfiled":
        filters.append(Photo.album_id.is_(None))
    elif album_id:
        filters.append(Photo.album_id == album_id)
    if favorite is not None:
        filters.append(Photo.favorite.is_(favorite))
    if date_from:
        filters.append(Photo.taken_at >= datetime.combine(date_from, time.min, UTC))
    if date_to:
        filters.append(Photo.taken_at <= datetime.combine(date_to, time.max, UTC))

    total = db.scalar(select(func.count()).select_from(statement.where(*filters).subquery())) or 0
    if sort == "oldest":
        ordering = (Photo.created_at.asc(), Photo.id.asc())
    elif sort == "taken":
        ordering = (Photo.taken_at.desc(), Photo.created_at.desc())
    else:
        ordering = (Photo.created_at.desc(), Photo.id.desc())
    photos = db.scalars(
        statement.where(*filters).order_by(*ordering).limit(limit).offset(offset)
    ).all()
    return PhotoList(
        items=[photo_to_read(photo, current_user) for photo in photos],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/usage", response_model=UsageResponse)
def usage(current_user: CurrentUser, db: DbSession) -> UsageResponse:
    return UsageResponse(
        used=photo_count(db, current_user.id),
        limit=settings.max_photos_per_user,
    )


@router.get("/{photo_id}", response_model=PhotoRead)
def get_photo(photo_id: str, current_user: CurrentUser, db: DbSession) -> PhotoRead:
    return photo_to_read(_owned_photo_or_404(photo_id, current_user.id, db), current_user)


@router.patch("/{photo_id}", response_model=PhotoRead)
def update_photo(
    photo_id: str,
    payload: PhotoUpdate,
    current_user: CurrentUser,
    db: DbSession,
) -> PhotoRead:
    photo = _owned_photo_or_404(photo_id, current_user.id, db)
    fields = payload.model_dump(exclude_unset=True)
    if "album_id" in fields:
        album_id = fields["album_id"]
        if album_id is not None:
            _owned_album_or_404(album_id, current_user.id, db)
        photo.album_id = album_id
    if "caption" in fields:
        photo.caption = fields["caption"].strip() if fields["caption"] else None
    if "tags" in fields:
        from app.services.images import normalize_tags

        photo.tags = normalize_tags(fields["tags"])
    if "location" in fields:
        photo.location = fields["location"].strip() if fields["location"] else None
    if "taken_at" in fields and fields["taken_at"] is not None:
        photo.taken_at = _ensure_utc(fields["taken_at"])
    if "favorite" in fields and fields["favorite"] is not None:
        photo.favorite = fields["favorite"]
    db.commit()
    db.refresh(photo)
    return photo_to_read(photo, current_user)


@router.delete("/{photo_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_photo(
    photo_id: str,
    current_user: CurrentUser,
    db: DbSession,
    storage: PhotoStorageDep,
):
    photo = _owned_photo_or_404(photo_id, current_user.id, db)
    storage_key = photo.storage_key
    db.delete(photo)
    db.commit()
    try:
        storage.delete(storage_key)
    except OSError:
        pass


@router.get("/{photo_id}/file")
def get_photo_file(
    photo_id: str,
    variant: Literal["thumb", "display", "original"],
    token: str,
    db: DbSession,
    storage: PhotoStorageDep,
    download: bool = False,
):
    try:
        payload = decode_media_token(token)
    except jwt.InvalidTokenError as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid media token"
        ) from error
    if payload["sub"] != photo_id or payload["variant"] != variant:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid media token"
        )

    photo = db.get(Photo, photo_id)
    if photo is None or photo.user_id != payload["uid"]:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Photo not found")
    owner = db.get(User, payload["uid"])
    if owner is None or owner.token_version != payload["ver"]:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid media token"
        )

    if variant == "thumb":
        filename, media_type = "thumb.webp", "image/webp"
    elif variant == "display":
        filename, media_type = "display.webp", "image/webp"
    else:
        extension = MIME_EXTENSIONS.get(photo.mime_type)
        if extension is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Photo not found")
        filename, media_type = f"original{extension}", photo.mime_type

    path: Path = storage.path(photo.storage_key, filename)
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Photo not found")
    headers = {"Cache-Control": "private, max-age=86400"}
    if variant == "original":
        return FileResponse(
            path,
            media_type=media_type,
            filename=photo.original_filename,
            content_disposition_type="attachment" if download else "inline",
            headers=headers,
        )
    return FileResponse(path, media_type=media_type, headers=headers)


@router.post("/bulk", response_model=BulkResponse)
def bulk_photos(
    payload: BulkRequest,
    current_user: CurrentUser,
    db: DbSession,
    storage: PhotoStorageDep,
) -> BulkResponse:
    photos = list(
        db.scalars(
            select(Photo).where(
                Photo.id.in_(payload.ids), Photo.user_id == current_user.id
            )
        ).all()
    )
    if payload.action == "move":
        if payload.album_id is not None:
            _owned_album_or_404(payload.album_id, current_user.id, db)
        for photo in photos:
            photo.album_id = payload.album_id
        db.commit()
        return BulkResponse(updated=len(photos), deleted=0)
    if payload.action in {"favorite", "unfavorite"}:
        value = payload.action == "favorite"
        for photo in photos:
            photo.favorite = value
        db.commit()
        return BulkResponse(updated=len(photos), deleted=0)

    keys = [photo.storage_key for photo in photos]
    for photo in photos:
        db.delete(photo)
    db.commit()
    for key in keys:
        try:
            storage.delete(key)
        except OSError:
            pass
    return BulkResponse(updated=0, deleted=len(photos))
