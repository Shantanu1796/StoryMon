from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

from app.api.deps import CurrentUser, DbSession
from app.models.photo import Album, Photo
from app.schemas.photo import AlbumCreate, AlbumList, AlbumRead, AlbumUpdate

router = APIRouter()


def _album_read(album: Album, count: int, cover: str | None) -> AlbumRead:
    return AlbumRead(
        id=album.id,
        name=album.name,
        photo_count=count,
        cover_photo_id=cover,
        created_at=album.created_at,
        updated_at=album.updated_at,
    )


def _owned_album_or_404(album_id: str, user_id: str, db: DbSession) -> Album:
    album = db.scalar(select(Album).where(Album.id == album_id, Album.user_id == user_id))
    if album is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Album not found")
    return album


def _name_exists(db: DbSession, user_id: str, name: str, exclude_id: str | None = None) -> bool:
    statement = select(Album.id).where(
        Album.user_id == user_id, func.lower(Album.name) == name.lower()
    )
    if exclude_id is not None:
        statement = statement.where(Album.id != exclude_id)
    return db.scalar(statement) is not None


@router.get("", response_model=AlbumList)
def list_albums(current_user: CurrentUser, db: DbSession) -> AlbumList:
    albums = list(
        db.scalars(
            select(Album).where(Album.user_id == current_user.id).order_by(func.lower(Album.name))
        ).all()
    )
    counts = dict(
        db.execute(
            select(Photo.album_id, func.count())
            .where(Photo.user_id == current_user.id, Photo.album_id.is_not(None))
            .group_by(Photo.album_id)
        ).all()
    )
    covers: dict[str, str] = {}
    for album in albums:
        cover = db.scalar(
            select(Photo.id)
            .where(Photo.album_id == album.id, Photo.user_id == current_user.id)
            .order_by(Photo.taken_at.desc(), Photo.created_at.desc())
            .limit(1)
        )
        if cover:
            covers[album.id] = cover
    unfiled_count = (
        db.scalar(
            select(func.count())
            .select_from(Photo)
            .where(Photo.user_id == current_user.id, Photo.album_id.is_(None))
        )
        or 0
    )
    return AlbumList(
        items=[
            _album_read(album, int(counts.get(album.id, 0)), covers.get(album.id))
            for album in albums
        ],
        unfiled_count=unfiled_count,
    )


@router.post("", response_model=AlbumRead, status_code=status.HTTP_201_CREATED)
def create_album(payload: AlbumCreate, current_user: CurrentUser, db: DbSession) -> AlbumRead:
    if _name_exists(db, current_user.id, payload.name):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "album_exists", "message": "An album with that name already exists."},
        )
    album = Album(user_id=current_user.id, name=payload.name)
    db.add(album)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "album_exists", "message": "An album with that name already exists."},
        ) from error
    db.refresh(album)
    return _album_read(album, 0, None)


@router.patch("/{album_id}", response_model=AlbumRead)
def update_album(
    album_id: str,
    payload: AlbumUpdate,
    current_user: CurrentUser,
    db: DbSession,
) -> AlbumRead:
    album = _owned_album_or_404(album_id, current_user.id, db)
    if _name_exists(db, current_user.id, payload.name, exclude_id=album.id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "album_exists", "message": "An album with that name already exists."},
        )
    album.name = payload.name
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "album_exists", "message": "An album with that name already exists."},
        ) from error
    db.refresh(album)
    count = (
        db.scalar(
            select(func.count())
            .select_from(Photo)
            .where(Photo.album_id == album.id, Photo.user_id == current_user.id)
        )
        or 0
    )
    cover = db.scalar(
        select(Photo.id)
        .where(Photo.album_id == album.id, Photo.user_id == current_user.id)
        .order_by(Photo.taken_at.desc(), Photo.created_at.desc())
        .limit(1)
    )
    return _album_read(album, count, cover)


@router.delete("/{album_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_album(album_id: str, current_user: CurrentUser, db: DbSession) -> Response:
    album = _owned_album_or_404(album_id, current_user.id, db)
    db.execute(
        update(Photo)
        .where(Photo.album_id == album.id, Photo.user_id == current_user.id)
        .values(album_id=None)
    )
    db.delete(album)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
