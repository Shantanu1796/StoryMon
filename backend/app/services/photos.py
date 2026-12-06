from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.photo import Photo
from app.models.user import User
from app.schemas.photo import AlbumRef, PhotoRead
from app.services.images import normalize_tags
from app.services.media import create_media_token

MIME_EXTENSIONS = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/heic": ".heic",
}


def photo_urls(photo: Photo, user: User) -> dict[str, str]:
    def token(variant: str) -> str:
        return create_media_token(photo.id, user.id, user.token_version, variant)

    return {
        "thumb": f"/photos/{photo.id}/file?variant=thumb&token={token('thumb')}",
        "display": f"/photos/{photo.id}/file?variant=display&token={token('display')}",
        "original": (
            f"/photos/{photo.id}/file?variant=original&download=1&token={token('original')}"
        ),
    }


def photo_to_read(photo: Photo, user: User) -> PhotoRead:
    album = AlbumRef(id=photo.album.id, name=photo.album.name) if photo.album else None
    return PhotoRead(
        id=photo.id,
        caption=photo.caption,
        album=album,
        tags=photo.tags or [],
        location=photo.location,
        favorite=photo.favorite,
        taken_at=photo.taken_at,
        original_filename=photo.original_filename,
        mime_type=photo.mime_type,
        size_bytes=photo.size_bytes,
        width=photo.width,
        height=photo.height,
        created_at=photo.created_at,
        updated_at=photo.updated_at,
        urls=photo_urls(photo, user),
    )


def photo_count(db: Session, user_id: str) -> int:
    return (
        db.scalar(select(func.count()).select_from(Photo).where(Photo.user_id == user_id)) or 0
    )


def normalize_upload_tags(raw: str | None) -> list[str]:
    return normalize_tags(raw)
