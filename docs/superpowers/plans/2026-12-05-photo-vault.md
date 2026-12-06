# Photo Vault Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a private photo vault with uploads, albums, search/filter/favorites, bulk actions, and story-builder integration.

**Architecture:** FastAPI owns photo metadata, image processing, signed media URLs, and a local-disk `PhotoStorage` interface. PostgreSQL stores albums/photos/story links via Alembic. React/Vite renders a Photo Vault page and a vault picker inside the story builder.

**Tech Stack:** Python 3.14, FastAPI, SQLAlchemy 2, Alembic, Pillow, pillow-heif, python-multipart, React 19, Vite 8, Lucide.

**Spec:** `docs/superpowers/specs/2026-12-05-photo-vault-design.md`

## Global Constraints

- Photo formats: JPEG, PNG, WebP, HEIC/HEIF.
- Limits: **10 MB per photo**, **500 photos per account**.
- Exactly one album per photo; `NULL` album means **Unfiled**.
- Deleting an album moves its photos to Unfiled; it never deletes photos.
- Photos are private to the owner. Every query is scoped to `current_user.id`.
- Keep the original; generate `display.webp` (~2000 px) and `thumb.webp` (~400 px).
- Media files are served only through signed, expiring URLs; no public static directory.
- Store production files at `/var/lib/storymon/photos`, outside `/opt/storymon`.
- Do not commit unless the user explicitly asks. Commit steps are listed for completeness only.
- Follow existing conventions: `Annotated` FastAPI dependencies, SQLAlchemy 2 `Mapped` models, Pydantic v2 schemas, React function components, Lucide icons.
- Run backend tests from `backend/` with `.venv/bin/pytest`; run frontend builds from `frontend/` with `npm run build`.

## File Structure

Backend:
- `backend/app/core/config.py` — photo settings.
- `backend/app/storage/photos.py` — `PhotoStorage`, `LocalPhotoStorage`, `get_photo_storage`.
- `backend/app/services/media.py` — signed media tokens.
- `backend/app/services/images.py` — validation, EXIF, WebP variants, tag normalization.
- `backend/app/services/photos.py` — `PhotoRead` mapping, URL generation, helpers.
- `backend/app/models/photo.py` — `Album`, `Photo`, `StoryPhoto`.
- `backend/app/models/story.py` — `photo_links` + `photo_ids`.
- `backend/app/schemas/photo.py` — photo/album/bulk schemas.
- `backend/app/api/routes/photos.py` — upload/list/detail/patch/delete/bulk/file.
- `backend/app/api/routes/albums.py` — album CRUD.
- `backend/app/api/routes/stories.py` — story photo links.
- `backend/migrations/versions/0003_photo_vault.py` — schema.
- `backend/tests/helpers.py` — users, auth headers, generated images, upload helper.
- `backend/tests/test_storage.py`, `test_media.py`, `test_photo_models.py`, `test_images.py`, `test_photos.py`, `test_albums.py`, `test_stories_photos.py`.

Frontend:
- `frontend/src/api/client.js` — export `API_BASE_URL`, add `mediaUrl`.
- `frontend/src/api/photos.js` — photo/album API + upload progress.
- `frontend/src/pages/PhotoVault.jsx` — vault page.
- `frontend/src/components/photos/*` — upload, card, rail, bulk bar, dialogs, picker.
- `frontend/src/pages/CreateStory.jsx` — vault picker integration.
- `frontend/src/components/Sidebar.jsx`, `frontend/src/App.jsx` — navigation.
- `frontend/src/styles.css` — vault/picker/modal styles.

Deploy:
- `backend/.env.example`, `scripts/deploy-backend.sh`, production `.env`, `creds.txt`, `.gitignore`.

---

### Task 1: Settings, storage, media tokens, test harness

**Files:**
- Modify: `backend/app/core/config.py`
- Create: `backend/app/storage/__init__.py`
- Create: `backend/app/storage/photos.py`
- Create: `backend/app/services/media.py`
- Modify: `backend/tests/conftest.py`
- Create: `backend/tests/test_storage.py`
- Create: `backend/tests/test_media.py`
- Modify: `.gitignore`

**Interfaces:**
- Produces: `PhotoStorage` protocol with `save_original(key, ext, data)`, `save_derived(key, filename, data)`, `path(key, filename) -> Path`, `delete(key)`.
- Produces: `LocalPhotoStorage(root)`, `get_photo_storage() -> PhotoStorage`.
- Produces: `create_media_token(photo_id, user_id, token_version, variant, expires_minutes=None) -> str`.
- Produces: `decode_media_token(token) -> dict` (raises `jwt.InvalidTokenError`).
- Produces settings: `photo_storage_dir`, `max_photos_per_user`, `max_photo_bytes`, `media_url_expire_minutes`.

- [ ] **Step 1: Write the failing tests**

Create `backend/tests/test_storage.py`:

```python
from pathlib import Path

import pytest

from app.storage.photos import LocalPhotoStorage


def test_local_storage_writes_variants_and_deletes(tmp_path: Path):
    storage = LocalPhotoStorage(str(tmp_path))
    storage.save_original("user/photo", ".jpg", b"original")
    storage.save_derived("user/photo", "thumb.webp", b"thumb")
    assert storage.path("user/photo", "original.jpg").read_bytes() == b"original"
    assert storage.path("user/photo", "thumb.webp").read_bytes() == b"thumb"
    storage.delete("user/photo")
    assert not storage.path("user/photo", "thumb.webp").exists()


def test_local_storage_rejects_escape(tmp_path: Path):
    storage = LocalPhotoStorage(str(tmp_path))
    with pytest.raises(ValueError):
        storage.path("../outside", "x")
```

Create `backend/tests/test_media.py`:

```python
import jwt
import pytest

from app.core.config import settings
from app.services.media import create_media_token, decode_media_token


def test_media_token_round_trip():
    token = create_media_token("photo-1", "user-1", 3, "thumb", expires_minutes=5)
    payload = decode_media_token(token)
    assert payload["sub"] == "photo-1"
    assert payload["uid"] == "user-1"
    assert payload["ver"] == 3
    assert payload["variant"] == "thumb"
    assert payload["typ"] == "media"


def test_expired_media_token_is_rejected():
    token = create_media_token("photo-1", "user-1", 0, "thumb", expires_minutes=-1)
    with pytest.raises(jwt.ExpiredSignatureError):
        decode_media_token(token)


def test_non_media_token_is_rejected():
    token = jwt.encode(
        {
            "sub": "photo-1",
            "uid": "user-1",
            "ver": 0,
            "variant": "thumb",
            "typ": "access",
            "exp": 9999999999,
        },
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    with pytest.raises(jwt.InvalidTokenError):
        decode_media_token(token)
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `cd backend && .venv/bin/pytest tests/test_storage.py tests/test_media.py -v`

Expected: FAIL with `ModuleNotFoundError` for `app.storage` / `app.services.media`.

- [ ] **Step 3: Add settings**

In `backend/app/core/config.py`, after `demo_user_password`, add:

```python
    photo_storage_dir: str = "./.data/photos"
    max_photos_per_user: int = 500
    max_photo_bytes: int = 10_000_000
    media_url_expire_minutes: int = 1440
```

- [ ] **Step 4: Create the storage module**

Create `backend/app/storage/__init__.py` (empty).

Create `backend/app/storage/photos.py`:

```python
from pathlib import Path
from typing import Protocol

from app.core.config import settings


class PhotoStorage(Protocol):
    def save_original(self, key: str, ext: str, data: bytes) -> None: ...

    def save_derived(self, key: str, filename: str, data: bytes) -> None: ...

    def path(self, key: str, filename: str) -> Path: ...

    def delete(self, key: str) -> None: ...


class LocalPhotoStorage:
    def __init__(self, root: str) -> None:
        self.root = Path(root).expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _directory(self, key: str) -> Path:
        directory = (self.root / key).resolve()
        if not directory.is_relative_to(self.root):
            raise ValueError("Storage key escapes the photo root")
        return directory

    def save_original(self, key: str, ext: str, data: bytes) -> None:
        directory = self._directory(key)
        directory.mkdir(parents=True, exist_ok=True)
        (directory / f"original{ext}").write_bytes(data)

    def save_derived(self, key: str, filename: str, data: bytes) -> None:
        directory = self._directory(key)
        directory.mkdir(parents=True, exist_ok=True)
        (directory / filename).write_bytes(data)

    def path(self, key: str, filename: str) -> Path:
        return self._directory(key) / filename

    def delete(self, key: str) -> None:
        directory = self._directory(key)
        if directory.exists():
            for child in directory.iterdir():
                child.unlink()
            directory.rmdir()


def get_photo_storage() -> PhotoStorage:
    return LocalPhotoStorage(settings.photo_storage_dir)
```

- [ ] **Step 5: Create the media token service**

Create `backend/app/services/media.py`:

```python
from datetime import UTC, datetime, timedelta

import jwt

from app.core.config import settings

MEDIA_TYPE = "media"
MEDIA_VARIANTS = {"thumb", "display", "original"}


def create_media_token(
    photo_id: str,
    user_id: str,
    token_version: int,
    variant: str,
    expires_minutes: int | None = None,
) -> str:
    expires_at = datetime.now(UTC) + timedelta(
        minutes=expires_minutes if expires_minutes is not None else settings.media_url_expire_minutes
    )
    return jwt.encode(
        {
            "sub": photo_id,
            "uid": user_id,
            "ver": token_version,
            "typ": MEDIA_TYPE,
            "variant": variant,
            "exp": expires_at,
        },
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )


def decode_media_token(token: str) -> dict:
    payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    if (
        payload.get("typ") != MEDIA_TYPE
        or not payload.get("sub")
        or not payload.get("uid")
        or payload.get("variant") not in MEDIA_VARIANTS
    ):
        raise jwt.InvalidTokenError("Invalid media token")
    return payload
```

- [ ] **Step 6: Override storage in the test harness**

In `backend/tests/conftest.py`, add the import and fixtures, and update `client`:

```python
from app.storage.photos import LocalPhotoStorage, get_photo_storage


@pytest.fixture()
def photo_storage(tmp_path):
    return LocalPhotoStorage(str(tmp_path))


@pytest.fixture()
def client(db_session, fake_email, photo_storage):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_email_sender] = lambda: fake_email
    app.dependency_overrides[get_photo_storage] = lambda: photo_storage
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
```

- [ ] **Step 7: Ignore local photo storage**

Add to `.gitignore`:

```gitignore
.data/
```

- [ ] **Step 8: Run the tests**

Run: `cd backend && .venv/bin/pytest tests/test_storage.py tests/test_media.py -v`

Expected: 5 passed.

- [ ] **Step 9: Commit (only if the user asks)**

```bash
git add .gitignore backend/app/core/config.py backend/app/storage backend/app/services/media.py backend/tests/conftest.py backend/tests/test_storage.py backend/tests/test_media.py
git commit -m "feat(api): add photo storage and signed media tokens"
```

---

### Task 2: Photo models and Alembic migration

**Files:**
- Create: `backend/app/models/photo.py`
- Modify: `backend/app/models/__init__.py`
- Modify: `backend/app/models/story.py`
- Create: `backend/migrations/versions/0003_photo_vault.py`
- Create: `backend/tests/test_photo_models.py`

**Interfaces:**
- Produces: `Album`, `Photo`, `StoryPhoto` models.
- Produces: `Story.photo_links` relationship and `Story.photo_ids` property.
- Produces: Alembic revision `0003_photo_vault`.

- [ ] **Step 1: Write the failing model tests**

Create `backend/tests/test_photo_models.py`:

```python
import pytest
from sqlalchemy.exc import IntegrityError

from app.models.photo import Album, Photo, StoryPhoto
from app.models.story import Story
from app.models.user import User


def make_user(db, email="owner@example.com"):
    user = User(name="Owner", email=email, password_hash="hash", email_verified=True)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def test_photo_album_and_story_links(db_session):
    user = make_user(db_session)
    album = Album(user_id=user.id, name="Beach")
    db_session.add(album)
    db_session.commit()
    db_session.refresh(album)

    photo = Photo(
        user_id=user.id,
        album_id=album.id,
        caption="Sunset",
        tags=["beach", "summer"],
        original_filename="sunset.jpg",
        mime_type="image/jpeg",
        size_bytes=10,
        width=640,
        height=480,
        storage_key=f"{user.id}/photo-1",
    )
    db_session.add(photo)
    db_session.commit()
    db_session.refresh(photo)

    story = Story(
        owner_id=user.id,
        title="A Beach Day",
        child="Maya",
        theme="forest",
        cover="forest",
        answers={},
    )
    db_session.add(story)
    db_session.commit()
    db_session.refresh(story)
    db_session.add(StoryPhoto(story_id=story.id, photo_id=photo.id, position=0))
    db_session.commit()
    db_session.expire_all()

    assert db_session.get(Photo, photo.id).album.name == "Beach"
    assert db_session.get(Story, story.id).photo_ids == [photo.id]


def test_album_names_are_case_insensitively_unique(db_session):
    user = make_user(db_session)
    db_session.add(Album(user_id=user.id, name="Beach"))
    db_session.commit()
    db_session.add(Album(user_id=user.id, name="beach"))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `cd backend && .venv/bin/pytest tests/test_photo_models.py -v`

Expected: FAIL with `ModuleNotFoundError: No module named 'app.models.photo'`.

- [ ] **Step 3: Create the models**

Create `backend/app/models/photo.py`:

```python
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


class Album(Base):
    __tablename__ = "albums"
    __table_args__ = (
        Index("uq_albums_user_name", "user_id", text("lower(name)"), unique=True),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    photos: Mapped[list["Photo"]] = relationship(back_populates="album")


class Photo(Base):
    __tablename__ = "photos"
    __table_args__ = (
        Index("ix_photos_user_created", "user_id", "created_at"),
        Index("ix_photos_user_taken", "user_id", "taken_at"),
        Index("ix_photos_user_favorite", "user_id", "favorite"),
        Index("ix_photos_user_album", "user_id", "album_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    album_id: Mapped[str | None] = mapped_column(
        ForeignKey("albums.id", ondelete="SET NULL"), nullable=True
    )
    caption: Mapped[str | None] = mapped_column(String(500), nullable=True)
    taken_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    tags: Mapped[list[str]] = mapped_column(JSON, default=list)
    location: Mapped[str | None] = mapped_column(String(200), nullable=True)
    favorite: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false")
    )
    original_filename: Mapped[str] = mapped_column(String(255))
    mime_type: Mapped[str] = mapped_column(String(100))
    size_bytes: Mapped[int] = mapped_column(Integer)
    width: Mapped[int] = mapped_column(Integer)
    height: Mapped[int] = mapped_column(Integer)
    storage_key: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    album: Mapped[Album | None] = relationship(back_populates="photos", lazy="selectin")
    story_links: Mapped[list["StoryPhoto"]] = relationship(
        back_populates="photo", cascade="all, delete-orphan"
    )


class StoryPhoto(Base):
    __tablename__ = "story_photos"
    __table_args__ = (
        UniqueConstraint("story_id", "position", name="uq_story_photos_position"),
    )

    story_id: Mapped[str] = mapped_column(
        ForeignKey("stories.id", ondelete="CASCADE"), primary_key=True
    )
    photo_id: Mapped[str] = mapped_column(
        ForeignKey("photos.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)

    story: Mapped["Story"] = relationship(back_populates="photo_links")  # noqa: F821
    photo: Mapped[Photo] = relationship(back_populates="story_links")
```

Update `backend/app/models/__init__.py`:

```python
from app.models.auth_token import AuthToken
from app.models.photo import Album, Photo, StoryPhoto
from app.models.story import Story
from app.models.user import User

__all__ = ["Album", "AuthToken", "Photo", "Story", "StoryPhoto", "User"]
```

Update `backend/app/models/story.py` by adding after the `stories` relationship imports/definition:

```python
    photo_links: Mapped[list["StoryPhoto"]] = relationship(  # noqa: F821
        back_populates="story",
        cascade="all, delete-orphan",
        order_by="StoryPhoto.position",
    )

    @property
    def photo_ids(self) -> list[str]:
        return [link.photo_id for link in self.photo_links]
```

- [ ] **Step 4: Create the migration**

Create `backend/migrations/versions/0003_photo_vault.py`:

```python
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
```

- [ ] **Step 5: Run the model tests**

Run: `cd backend && .venv/bin/pytest tests/test_photo_models.py -v`

Expected: 2 passed.

- [ ] **Step 6: Verify the migration on a fresh SQLite database**

Run from `backend/`:

```bash
rm -f /tmp/storymon-photo-migrate.db
DATABASE_URL=sqlite:////tmp/storymon-photo-migrate.db .venv/bin/alembic upgrade head
DATABASE_URL=sqlite:////tmp/storymon-photo-migrate.db .venv/bin/alembic current
rm -f /tmp/storymon-photo-migrate.db
```

Expected: `current` prints `0003_photo_vault (head)`.

- [ ] **Step 7: Commit (only if the user asks)**

```bash
git add backend/app/models backend/migrations/versions/0003_photo_vault.py backend/tests/test_photo_models.py
git commit -m "feat(db): add photo vault models and migration"
```

---

### Task 3: Image processing service

**Files:**
- Modify: `backend/pyproject.toml`
- Create: `backend/app/services/images.py`
- Create: `backend/tests/test_images.py`

**Interfaces:**
- Produces: `ProcessedImage` dataclass with `mime_type`, `extension`, `width`, `height`, `taken_at`, `display`, `thumb`.
- Produces: `process_upload(data: bytes, taken_at: datetime | None = None) -> ProcessedImage`.
- Produces: `normalize_tags(raw: str | list[str] | None) -> list[str]`.
- Produces: `UnsupportedImage`.

- [ ] **Step 0: Add image dependencies**

In `backend/pyproject.toml`, add to `dependencies`:

```toml
  "Pillow>=11.0.0",
  "pillow-heif>=0.20.0",
  "python-multipart>=0.0.12",
```

Then run: `cd backend && .venv/bin/pip install -q -e '.[dev]'`

- [ ] **Step 1: Write the failing tests**

Create `backend/tests/test_images.py`:

```python
import io

import pillow_heif
import pytest
from PIL import Image

from app.services.images import UnsupportedImage, normalize_tags, process_upload

pillow_heif.register_heif_opener()


def make_image(fmt="JPEG", size=(640, 480), color="red"):
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, format=fmt)
    return buffer.getvalue()


def test_jpeg_processing_creates_webp_variants():
    result = process_upload(make_image())
    assert result.mime_type == "image/jpeg"
    assert result.extension == ".jpg"
    assert result.width == 640
    assert result.height == 480
    display = Image.open(io.BytesIO(result.display))
    assert display.format == "WEBP"
    assert max(display.size) <= 2000
    thumb = Image.open(io.BytesIO(result.thumb))
    assert thumb.format == "WEBP"
    assert thumb.size == (400, 400)


def test_png_and_webp_are_accepted():
    assert process_upload(make_image("PNG")).mime_type == "image/png"
    assert process_upload(make_image("WEBP")).mime_type == "image/webp"


def test_heic_is_accepted():
    result = process_upload(make_image("HEIF", size=(64, 48)))
    assert result.mime_type == "image/heic"
    assert result.extension == ".heic"
    assert result.display


def test_invalid_data_is_rejected():
    with pytest.raises(UnsupportedImage):
        process_upload(b"not an image")


def test_tags_are_normalized():
    assert normalize_tags(" Beach, SUMMER, beach ,,  ") == ["beach", "summer"]
    assert normalize_tags(None) == []
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `cd backend && .venv/bin/pytest tests/test_images.py -v`

Expected: FAIL with `ModuleNotFoundError: No module named 'app.services.images'`.

- [ ] **Step 3: Implement the image service**

Create `backend/app/services/images.py`:

```python
from __future__ import annotations

import io
from dataclasses import dataclass
from datetime import UTC, datetime

import pillow_heif
from PIL import Image, ImageOps, UnidentifiedImageError

pillow_heif.register_heif_opener()
Image.MAX_IMAGE_PIXELS = 50_000_000

FORMATS = {
    "JPEG": ("image/jpeg", ".jpg"),
    "PNG": ("image/png", ".png"),
    "WEBP": ("image/webp", ".webp"),
    "HEIF": ("image/heic", ".heic"),
    "HEIC": ("image/heic", ".heic"),
}


class UnsupportedImage(ValueError):
    """Raised when an upload cannot be decoded or is not an allowed image."""


@dataclass(frozen=True)
class ProcessedImage:
    mime_type: str
    extension: str
    width: int
    height: int
    taken_at: datetime
    display: bytes
    thumb: bytes


def _webp(image: Image.Image, quality: int) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format="WEBP", quality=quality)
    return buffer.getvalue()


def _rgb(image: Image.Image) -> Image.Image:
    if image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info):
        background = Image.new("RGB", image.size, "white")
        rgba = image.convert("RGBA")
        background.paste(rgba, mask=rgba.getchannel("A"))
        return background
    return image.convert("RGB")


def _taken_at(image: Image.Image) -> datetime:
    raw = image.getexif().get(36867)
    if isinstance(raw, str):
        try:
            return datetime.strptime(raw, "%Y:%m:%d %H:%M:%S").replace(tzinfo=UTC)
        except ValueError:
            pass
    return datetime.now(UTC)


def process_upload(data: bytes, taken_at: datetime | None = None) -> ProcessedImage:
    try:
        with Image.open(io.BytesIO(data)) as probe:
            pillow_format = (probe.format or "").upper()
            probe.verify()
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError) as error:
        raise UnsupportedImage("The file is not a supported image.") from error

    if pillow_format not in FORMATS:
        raise UnsupportedImage("Supported formats are JPEG, PNG, WebP, and HEIC.")

    mime_type, extension = FORMATS[pillow_format]
    with Image.open(io.BytesIO(data)) as image:
        image = ImageOps.exif_transpose(image)
        width, height = image.size
        if width * height > 50_000_000:
            raise UnsupportedImage("The image is too large.")
        rgb = _rgb(image)
        display = rgb.copy()
        display.thumbnail((2000, 2000), Image.Resampling.LANCZOS)
        thumb = ImageOps.fit(rgb, (400, 400), method=Image.Resampling.LANCZOS)
        return ProcessedImage(
            mime_type=mime_type,
            extension=extension,
            width=width,
            height=height,
            taken_at=taken_at or _taken_at(image),
            display=_webp(display, 85),
            thumb=_webp(thumb, 80),
        )


def normalize_tags(raw: str | list[str] | None) -> list[str]:
    if raw is None:
        return []
    items = raw if isinstance(raw, list) else raw.split(",")
    result: list[str] = []
    seen: set[str] = set()
    for item in items:
        tag = str(item).strip().lower()[:40]
        if not tag or tag in seen:
            continue
        seen.add(tag)
        result.append(tag)
        if len(result) == 20:
            break
    return result
```

- [ ] **Step 4: Run the tests**

Run: `cd backend && .venv/bin/pytest tests/test_images.py -v`

Expected: 5 passed.

- [ ] **Step 5: Commit (only if the user asks)**

```bash
git add backend/app/services/images.py backend/tests/test_images.py
git commit -m "feat(api): add image processing and tag normalization"
```

---

### Task 4: Photo schemas, API, and signed file serving

**Files:**
- Create: `backend/app/schemas/photo.py`
- Create: `backend/app/services/photos.py`
- Create: `backend/app/api/routes/photos.py`
- Modify: `backend/app/api/router.py`
- Create: `backend/tests/helpers.py`
- Create: `backend/tests/test_photos.py`

**Interfaces:**
- Produces: `PhotoRead`, `PhotoList`, `PhotoUpdate`, `UsageResponse`, `AlbumRead`, `AlbumList`, `AlbumCreate`, `AlbumUpdate`, `BulkRequest`, `BulkResponse`.
- Produces: `photo_to_read(photo, user) -> PhotoRead` and `photo_urls(photo, user) -> dict[str, str]`.
- Produces endpoints: `POST /photos`, `GET /photos`, `GET /photos/usage`, `GET /photos/{id}`, `PATCH /photos/{id}`, `DELETE /photos/{id}`, `GET /photos/{id}/file`.
- Consumes: storage, media tokens, image processing, models.

- [ ] **Step 1: Write the test helpers**

Create `backend/tests/helpers.py`:

```python
import io

import pillow_heif
from PIL import Image

from app.core.security import create_access_token, hash_password
from app.models.user import User

pillow_heif.register_heif_opener()


def make_user(db, email="owner@example.com"):
    user = User(
        name="Owner",
        email=email,
        password_hash=hash_password("password-123"),
        email_verified=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def auth_headers(user):
    return {"Authorization": f"Bearer {create_access_token(user.id, user.token_version)}"}


def image_bytes(fmt="JPEG", size=(640, 480), color="red"):
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, format=fmt)
    return buffer.getvalue()


def upload(client, headers, data=None, filename="photo.jpg", content_type="image/jpeg", **fields):
    if data is None:
        data = image_bytes()
    return client.post(
        "/api/v1/photos",
        headers=headers,
        files={"file": (filename, data, content_type)},
        data=fields,
    )
```

- [ ] **Step 2: Write the failing photo tests**

Create `backend/tests/test_photos.py`:

```python
import pytest

from app.core.config import settings
from tests.helpers import auth_headers, image_bytes, make_user, upload


def test_upload_and_list(client, db_session):
    user = make_user(db_session)
    headers = auth_headers(user)
    response = upload(client, headers)
    assert response.status_code == 201
    body = response.json()
    assert body["mime_type"] == "image/jpeg"
    assert body["tags"] == []
    assert body["urls"]["thumb"].startswith("/photos/")
    assert "download=1" in body["urls"]["original"]

    listed = client.get("/api/v1/photos", headers=headers)
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    assert listed.json()["items"][0]["id"] == body["id"]


def test_upload_rejects_oversized_file(client, db_session, monkeypatch):
    user = make_user(db_session)
    monkeypatch.setattr(settings, "max_photo_bytes", 10)
    response = upload(client, auth_headers(user), data=b"x" * 11)
    assert response.status_code == 413


def test_upload_rejects_non_image(client, db_session):
    user = make_user(db_session)
    response = upload(client, auth_headers(user), data=b"not an image")
    assert response.status_code == 415


def test_photo_limit_is_enforced(client, db_session, monkeypatch):
    user = make_user(db_session)
    headers = auth_headers(user)
    monkeypatch.setattr(settings, "max_photos_per_user", 1)
    assert upload(client, headers).status_code == 201
    response = upload(client, headers, filename="second.jpg")
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "photo_limit"


def test_cross_user_access_is_404(client, db_session):
    owner = make_user(db_session, "owner@example.com")
    other = make_user(db_session, "other@example.com")
    photo = upload(client, auth_headers(owner)).json()
    assert (
        client.get(f"/api/v1/photos/{photo['id']}", headers=auth_headers(other)).status_code
        == 404
    )
    assert (
        client.delete(f"/api/v1/photos/{photo['id']}", headers=auth_headers(other)).status_code
        == 404
    )


def test_patch_photo_metadata(client, db_session):
    user = make_user(db_session)
    headers = auth_headers(user)
    photo = upload(client, headers).json()
    response = client.patch(
        f"/api/v1/photos/{photo['id']}",
        headers=headers,
        json={
            "caption": "Sunset",
            "tags": ["Beach", "summer"],
            "location": "Goa",
            "favorite": True,
            "album_id": None,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["caption"] == "Sunset"
    assert body["tags"] == ["beach", "summer"]
    assert body["location"] == "Goa"
    assert body["favorite"] is True
    assert body["album"] is None


def test_delete_removes_files(client, db_session, photo_storage):
    user = make_user(db_session)
    headers = auth_headers(user)
    photo = upload(client, headers).json()
    key = f"{user.id}/{photo['id']}"
    assert photo_storage.path(key, "thumb.webp").exists()
    assert client.delete(f"/api/v1/photos/{photo['id']}", headers=headers).status_code == 204
    assert not photo_storage.path(key, "thumb.webp").exists()


def test_signed_urls_serve_variants(client, db_session):
    user = make_user(db_session)
    headers = auth_headers(user)
    photo = upload(client, headers).json()

    thumb = client.get("/api/v1" + photo["urls"]["thumb"])
    assert thumb.status_code == 200
    assert thumb.headers["content-type"].startswith("image/webp")

    display = client.get("/api/v1" + photo["urls"]["display"])
    assert display.status_code == 200

    original = client.get("/api/v1" + photo["urls"]["original"])
    assert original.status_code == 200
    assert "attachment" in original.headers["content-disposition"]


def test_bad_media_token_is_rejected(client, db_session):
    user = make_user(db_session)
    headers = auth_headers(user)
    photo = upload(client, headers).json()
    broken = photo["urls"]["thumb"].split("token=")[0] + "token=bad"
    assert client.get("/api/v1" + broken).status_code == 401


def test_list_search_and_filters(client, db_session):
    user = make_user(db_session)
    headers = auth_headers(user)
    first = upload(client, headers).json()
    upload(client, headers, filename="second.jpg")
    client.patch(
        f"/api/v1/photos/{first['id']}",
        headers=headers,
        json={"caption": "Sunset", "tags": ["beach"], "location": "Goa", "favorite": True},
    )

    assert client.get("/api/v1/photos?q=sunset", headers=headers).json()["total"] == 1
    assert client.get("/api/v1/photos?q=goa", headers=headers).json()["total"] == 1
    assert client.get("/api/v1/photos?favorite=true", headers=headers).json()["total"] == 1
    assert client.get("/api/v1/photos?favorite=false", headers=headers).json()["total"] == 1
    page = client.get("/api/v1/photos?limit=1&offset=0", headers=headers).json()
    assert page["total"] == 2
    assert len(page["items"]) == 1
```

- [ ] **Step 3: Run the tests to verify they fail**

Run: `cd backend && .venv/bin/pytest tests/test_photos.py -v`

Expected: FAIL with 404/422 because the routes and schemas do not exist.

- [ ] **Step 4: Create the schemas**

Create `backend/app/schemas/photo.py`:

```python
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class AlbumRef(BaseModel):
    id: str
    name: str

    model_config = ConfigDict(from_attributes=True)


class PhotoRead(BaseModel):
    id: str
    caption: str | None
    album: AlbumRef | None
    tags: list[str]
    location: str | None
    favorite: bool
    taken_at: datetime
    original_filename: str
    mime_type: str
    size_bytes: int
    width: int
    height: int
    created_at: datetime
    updated_at: datetime
    urls: dict[str, str]


class PhotoList(BaseModel):
    items: list[PhotoRead]
    total: int
    limit: int
    offset: int


class PhotoUpdate(BaseModel):
    caption: str | None = Field(default=None, max_length=500)
    album_id: str | None = None
    tags: list[str] | None = None
    location: str | None = Field(default=None, max_length=200)
    taken_at: datetime | None = None
    favorite: bool | None = None


class BulkRequest(BaseModel):
    ids: list[str] = Field(min_length=1, max_length=100)
    action: Literal["move", "favorite", "unfavorite", "delete"]
    album_id: str | None = None


class BulkResponse(BaseModel):
    updated: int = 0
    deleted: int = 0


class UsageResponse(BaseModel):
    used: int
    limit: int


class AlbumRead(BaseModel):
    id: str
    name: str
    photo_count: int
    cover_photo_id: str | None
    created_at: datetime
    updated_at: datetime


class AlbumList(BaseModel):
    items: list[AlbumRead]
    unfiled_count: int


class AlbumCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Album name cannot be empty")
        return value


class AlbumUpdate(AlbumCreate):
    pass
```

- [ ] **Step 5: Create the photo read/URL helpers**

Create `backend/app/services/photos.py`:

```python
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
```

- [ ] **Step 6: Create the photo routes**

Create `backend/app/api/routes/photos.py`:

```python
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
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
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
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid media token")

    photo = db.get(Photo, photo_id)
    if photo is None or photo.user_id != payload["uid"]:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Photo not found")
    owner = db.get(User, payload["uid"])
    if owner is None or owner.token_version != payload["ver"]:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid media token")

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
```

- [ ] **Step 7: Register the router**

In `backend/app/api/router.py`, include the photos router:

```python
from app.api.routes import auth, health, photos, stories

api_router.include_router(photos.router, prefix="/photos", tags=["photos"])
```

- [ ] **Step 8: Run the tests**

Run: `cd backend && .venv/bin/pytest tests/test_photos.py -v`

Expected: all tests pass.

- [ ] **Step 9: Run the full backend suite and Ruff**

Run: `cd backend && .venv/bin/pytest -q && .venv/bin/ruff check app tests`

Expected: all tests pass; Ruff clean.

- [ ] **Step 10: Commit (only if the user asks)**

```bash
git add backend/app/schemas/photo.py backend/app/services/photos.py backend/app/api/routes/photos.py backend/app/api/router.py backend/tests/helpers.py backend/tests/test_photos.py
git commit -m "feat(api): add photo upload, listing, metadata, and signed files"
```

---

### Task 5: Albums and bulk actions API

**Files:**
- Create: `backend/app/api/routes/albums.py`
- Modify: `backend/app/api/routes/photos.py`
- Modify: `backend/app/api/router.py`
- Create: `backend/tests/test_albums.py`
- Modify: `backend/tests/test_photos.py`

**Interfaces:**
- Produces endpoints: `GET /albums`, `POST /albums`, `PATCH /albums/{id}`, `DELETE /albums/{id}`, `POST /photos/bulk`.
- Consumes: `Album`, `Photo`, `AlbumRead`, `AlbumList`, `BulkRequest`, `BulkResponse`.

- [ ] **Step 1: Write the failing album and bulk tests**

Create `backend/tests/test_albums.py`:

```python
from tests.helpers import auth_headers, make_user, upload


def test_album_crud_and_delete_moves_photos_to_unfiled(client, db_session):
    user = make_user(db_session)
    headers = auth_headers(user)

    created = client.post("/api/v1/albums", headers=headers, json={"name": "Beach"})
    assert created.status_code == 201
    album = created.json()

    photo = upload(client, headers, album_id=album["id"]).json()
    assert photo["album"]["name"] == "Beach"

    listed = client.get("/api/v1/albums", headers=headers).json()
    assert listed["items"][0]["photo_count"] == 1
    assert listed["items"][0]["cover_photo_id"] == photo["id"]
    assert listed["unfiled_count"] == 0

    renamed = client.patch(
        f"/api/v1/albums/{album['id']}", headers=headers, json={"name": "Sea"}
    )
    assert renamed.status_code == 200
    assert renamed.json()["name"] == "Sea"

    deleted = client.delete(f"/api/v1/albums/{album['id']}", headers=headers)
    assert deleted.status_code == 204
    photo_after = client.get(f"/api/v1/photos/{photo['id']}", headers=headers).json()
    assert photo_after["album"] is None
    assert client.get("/api/v1/albums", headers=headers).json()["unfiled_count"] == 1


def test_duplicate_album_names_are_case_insensitive(client, db_session):
    user = make_user(db_session)
    headers = auth_headers(user)
    assert client.post("/api/v1/albums", headers=headers, json={"name": "Beach"}).status_code == 201
    duplicate = client.post("/api/v1/albums", headers=headers, json={"name": "beach"})
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"]["code"] == "album_exists"


def test_album_names_are_scoped_per_user(client, db_session):
    first = make_user(db_session, "first@example.com")
    second = make_user(db_session, "second@example.com")
    assert client.post("/api/v1/albums", headers=auth_headers(first), json={"name": "Beach"}).status_code == 201
    assert client.post("/api/v1/albums", headers=auth_headers(second), json={"name": "Beach"}).status_code == 201


def test_album_ownership_is_enforced(client, db_session):
    owner = make_user(db_session, "owner@example.com")
    other = make_user(db_session, "other@example.com")
    album = client.post("/api/v1/albums", headers=auth_headers(owner), json={"name": "Beach"}).json()
    assert client.patch(f"/api/v1/albums/{album['id']}", headers=auth_headers(other), json={"name": "X"}).status_code == 404
    assert client.delete(f"/api/v1/albums/{album['id']}", headers=auth_headers(other)).status_code == 404
```

Append to `backend/tests/test_photos.py`:

```python
def test_bulk_move_favorite_and_delete(client, db_session, photo_storage):
    user = make_user(db_session)
    headers = auth_headers(user)
    album = client.post("/api/v1/albums", headers=headers, json={"name": "Beach"}).json()
    first = upload(client, headers).json()
    second = upload(client, headers, filename="second.jpg").json()

    moved = client.post(
        "/api/v1/photos/bulk",
        headers=headers,
        json={"ids": [first["id"], second["id"]], "action": "move", "album_id": album["id"]},
    )
    assert moved.status_code == 200
    assert moved.json()["updated"] == 2
    assert client.get("/api/v1/photos?album_id=" + album["id"], headers=headers).json()["total"] == 2

    favorite = client.post(
        "/api/v1/photos/bulk",
        headers=headers,
        json={"ids": [first["id"]], "action": "favorite"},
    )
    assert favorite.status_code == 200
    assert client.get("/api/v1/photos?favorite=true", headers=headers).json()["total"] == 1

    key = f"{user.id}/{second['id']}"
    deleted = client.post(
        "/api/v1/photos/bulk",
        headers=headers,
        json={"ids": [second["id"]], "action": "delete"},
    )
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] == 1
    assert not photo_storage.path(key, "thumb.webp").exists()


def test_bulk_rejects_foreign_album(client, db_session):
    owner = make_user(db_session, "owner@example.com")
    other = make_user(db_session, "other@example.com")
    photo = upload(client, auth_headers(owner)).json()
    foreign = client.post("/api/v1/albums", headers=auth_headers(other), json={"name": "X"}).json()
    response = client.post(
        "/api/v1/photos/bulk",
        headers=auth_headers(owner),
        json={"ids": [photo["id"]], "action": "move", "album_id": foreign["id"]},
    )
    assert response.status_code == 404
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `cd backend && .venv/bin/pytest tests/test_albums.py tests/test_photos.py -v`

Expected: FAIL with 404/422 for the new endpoints.

- [ ] **Step 3: Implement the album routes**

Create `backend/app/api/routes/albums.py`:

```python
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
```

- [ ] **Step 4: Add the bulk route to photos**

First add `BulkRequest` and `BulkResponse` to the `app.schemas.photo` import in `backend/app/api/routes/photos.py`:

```python
from app.schemas.photo import (
    BulkRequest,
    BulkResponse,
    PhotoList,
    PhotoRead,
    PhotoUpdate,
    UsageResponse,
)
```

Then append this route to `backend/app/api/routes/photos.py`:

```python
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
```

- [ ] **Step 5: Register the albums router**

In `backend/app/api/router.py`:

```python
from app.api.routes import albums, auth, health, photos, stories

api_router.include_router(albums.router, prefix="/albums", tags=["albums"])
```

- [ ] **Step 6: Run the tests**

Run: `cd backend && .venv/bin/pytest tests/test_albums.py tests/test_photos.py -v`

Expected: all tests pass.

- [ ] **Step 7: Run the full backend suite and Ruff**

Run: `cd backend && .venv/bin/pytest -q && .venv/bin/ruff check app tests`

Expected: all tests pass; Ruff clean.

- [ ] **Step 8: Commit (only if the user asks)**

```bash
git add backend/app/api/routes/albums.py backend/app/api/routes/photos.py backend/app/api/router.py backend/tests/test_albums.py backend/tests/test_photos.py
git commit -m "feat(api): add albums and bulk photo actions"
```

---

### Task 6: Frontend Photo Vault

**Files:**
- Modify: `frontend/src/api/client.js`
- Create: `frontend/src/api/photos.js`
- Create: `frontend/src/components/photos/UploadDropzone.jsx`
- Create: `frontend/src/components/photos/PhotoCard.jsx`
- Create: `frontend/src/components/photos/AlbumRail.jsx`
- Create: `frontend/src/components/photos/BulkBar.jsx`
- Create: `frontend/src/components/photos/AlbumDialog.jsx`
- Create: `frontend/src/components/photos/PhotoDetailModal.jsx`
- Create: `frontend/src/pages/PhotoVault.jsx`
- Modify: `frontend/src/components/Sidebar.jsx`
- Modify: `frontend/src/App.jsx`
- Modify: `frontend/src/styles.css`

**Interfaces:**
- Produces: `API_BASE_URL`, `mediaUrl(path)`, and photo/album API functions.
- Produces: `<PhotoVault />` page with upload, grid, albums, search/filters/favorites, bulk actions, and detail editing.
- Consumes: backend endpoints from Tasks 4 and 5.

- [ ] **Step 1: Export the API base and media helper**

In `frontend/src/api/client.js`, change the first line to:

```js
export const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1'

export const mediaUrl = (path) => `${API_BASE_URL}${path}`
```

- [ ] **Step 2: Add the photo API module**

Create `frontend/src/api/photos.js`:

```js
import { API_BASE_URL, ApiError, apiRequest } from './client'

export { mediaUrl } from './client'

const toQuery = (params) => {
  const search = new URLSearchParams()
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') search.set(key, value)
  })
  return search.toString()
}

export const listPhotos = (token, params = {}) => {
  const query = toQuery(params)
  return apiRequest(`/photos${query ? `?${query}` : ''}`, { token })
}

export const getPhoto = (token, id) => apiRequest(`/photos/${id}`, { token })
export const updatePhoto = (token, id, updates) => apiRequest(`/photos/${id}`, { method: 'PATCH', token, body: updates })
export const deletePhoto = (token, id) => apiRequest(`/photos/${id}`, { method: 'DELETE', token })
export const getUsage = (token) => apiRequest('/photos/usage', { token })
export const bulkPhotos = (token, payload) => apiRequest('/photos/bulk', { method: 'POST', token, body: payload })

export const listAlbums = (token) => apiRequest('/albums', { token })
export const createAlbum = (token, name) => apiRequest('/albums', { method: 'POST', token, body: { name } })
export const renameAlbum = (token, id, name) => apiRequest(`/albums/${id}`, { method: 'PATCH', token, body: { name } })
export const deleteAlbum = (token, id) => apiRequest(`/albums/${id}`, { method: 'DELETE', token })

export function uploadPhoto(token, formData, onProgress) {
  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest()
    request.open('POST', `${API_BASE_URL}/photos`)
    request.setRequestHeader('Authorization', `Bearer ${token}`)
    request.upload.onprogress = (event) => {
      if (event.lengthComputable && onProgress) {
        onProgress(Math.round((event.loaded / event.total) * 100))
      }
    }
    request.onload = () => {
      let data = null
      try { data = JSON.parse(request.responseText) } catch { data = null }
      if (request.status >= 200 && request.status < 300) {
        resolve(data)
        return
      }
      const detail = data?.detail
      const objectDetail = detail && typeof detail === 'object' && !Array.isArray(detail)
      reject(new ApiError(
        objectDetail ? detail.message : detail || 'Upload failed.',
        request.status,
        objectDetail ? detail.code : null,
      ))
    }
    request.onerror = () => reject(new ApiError('Cannot reach the StoryMon API.', 0))
    request.send(formData)
  })
}
```

- [ ] **Step 3: Create the upload dropzone**

Create `frontend/src/components/photos/UploadDropzone.jsx`:

```jsx
import { useRef, useState } from 'react'
import { Upload } from 'lucide-react'

export function UploadDropzone({ onFiles, inputId = 'photo-upload' }) {
  const inputRef = useRef(null)
  const [dragging, setDragging] = useState(false)
  const choose = () => inputRef.current?.click()

  return (
    <div
      className={dragging ? 'vault-dropzone dragging' : 'vault-dropzone'}
      onDragOver={(event) => { event.preventDefault(); setDragging(true) }}
      onDragLeave={() => setDragging(false)}
      onDrop={(event) => { event.preventDefault(); setDragging(false); onFiles(event.dataTransfer.files) }}
      onClick={choose}
      role="button"
      tabIndex={0}
      onKeyDown={(event) => {
        if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); choose() }
      }}
    >
      <input
        id={inputId}
        ref={inputRef}
        type="file"
        accept="image/jpeg,image/png,image/webp,image/heic,image/heif"
        multiple
        hidden
        onChange={(event) => { onFiles(event.target.files); event.target.value = '' }}
      />
      <Upload size={22} />
      <strong>Drop photos here or choose files</strong>
      <span>JPEG, PNG, WebP, HEIC · up to 10 MB each · 500 photos per account</span>
    </div>
  )
}
```

- [ ] **Step 4: Create the photo card**

Create `frontend/src/components/photos/PhotoCard.jsx`:

```jsx
import { CheckSquare, Heart, Square } from 'lucide-react'
import { mediaUrl } from '../../api/photos'

export function PhotoCard({ photo, selected, onToggle, onOpen, onFavorite }) {
  return (
    <article className={selected ? 'photo-card selected' : 'photo-card'}>
      <button type="button" className="photo-open" onClick={onOpen} aria-label={`Open ${photo.original_filename}`}>
        <img src={mediaUrl(photo.urls.thumb)} alt={photo.caption || photo.original_filename} loading="lazy" />
      </button>
      <button
        type="button"
        className={photo.favorite ? 'photo-fav active' : 'photo-fav'}
        onClick={(event) => { event.stopPropagation(); onFavorite() }}
        aria-label={photo.favorite ? 'Remove favorite' : 'Add favorite'}
      >
        <Heart size={16} fill={photo.favorite ? 'currentColor' : 'none'} />
      </button>
      <button
        type="button"
        className="photo-select"
        onClick={(event) => { event.stopPropagation(); onToggle() }}
        aria-label={selected ? 'Deselect photo' : 'Select photo'}
      >
        {selected ? <CheckSquare size={18} /> : <Square size={18} />}
      </button>
      <div className="photo-meta">
        <strong>{photo.caption || photo.original_filename}</strong>
        <small>{photo.album ? photo.album.name : 'Unfiled'}</small>
      </div>
    </article>
  )
}
```

- [ ] **Step 5: Create the album rail**

Create `frontend/src/components/photos/AlbumRail.jsx`:

```jsx
import { Folder, Heart, Image, Inbox, Plus } from 'lucide-react'

export function AlbumRail({ albums, unfiledCount, selected, onSelect, onNew, onRename, onDelete }) {
  return (
    <div className="album-rail">
      <div className="album-chips">
        <button type="button" className={selected === 'all' ? 'album-chip active' : 'album-chip'} onClick={() => onSelect('all')}>
          <Image size={15} /> All photos
        </button>
        <button type="button" className={selected === 'favorites' ? 'album-chip active' : 'album-chip'} onClick={() => onSelect('favorites')}>
          <Heart size={15} /> Favorites
        </button>
        <button type="button" className={selected === 'unfiled' ? 'album-chip active' : 'album-chip'} onClick={() => onSelect('unfiled')}>
          <Inbox size={15} /> Unfiled <small>{unfiledCount}</small>
        </button>
        {albums.map((album) => (
          <span key={album.id} className={selected === album.id ? 'album-chip-wrap active' : 'album-chip-wrap'}>
            <button type="button" className="album-chip" onClick={() => onSelect(album.id)}>
              <Folder size={15} /> {album.name} <small>{album.photo_count}</small>
            </button>
            {selected === album.id ? (
              <span className="album-actions">
                <button type="button" onClick={() => onRename(album)}>Rename</button>
                <button type="button" onClick={() => onDelete(album)}>Delete</button>
              </span>
            ) : null}
          </span>
        ))}
        <button type="button" className="album-chip album-new" onClick={onNew}>
          <Plus size={15} /> New album
        </button>
      </div>
    </div>
  )
}
```

- [ ] **Step 6: Create the bulk bar**

Create `frontend/src/components/photos/BulkBar.jsx`:

```jsx
import { Heart, Trash2, X } from 'lucide-react'

export function BulkBar({ count, albums, onMove, onFavorite, onUnfavorite, onDelete, onClear }) {
  return (
    <div className="bulk-bar" role="region" aria-label="Bulk photo actions">
      <strong>{count} selected</strong>
      <select
        defaultValue=""
        onChange={(event) => {
          if (event.target.value) {
            onMove(event.target.value === 'unfiled' ? null : event.target.value)
            event.target.value = ''
          }
        }}
        aria-label="Move to album"
      >
        <option value="">Move to…</option>
        <option value="unfiled">Unfiled</option>
        {albums.map((album) => <option key={album.id} value={album.id}>{album.name}</option>)}
      </select>
      <button type="button" onClick={onFavorite}><Heart size={15} /> Favorite</button>
      <button type="button" onClick={onUnfavorite}><Heart size={15} /> Unfavorite</button>
      <button type="button" className="danger" onClick={onDelete}><Trash2 size={15} /> Delete</button>
      <button type="button" className="bulk-clear" onClick={onClear} aria-label="Clear selection"><X size={16} /></button>
    </div>
  )
}
```

- [ ] **Step 7: Create the album dialog**

Create `frontend/src/components/photos/AlbumDialog.jsx`:

```jsx
import { useEffect, useState } from 'react'
import { X } from 'lucide-react'

export function AlbumDialog({ album, onSave, onClose }) {
  const [name, setName] = useState(album?.name || '')

  useEffect(() => {
    const onKey = (event) => { if (event.key === 'Escape') onClose() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  return (
    <div className="modal-backdrop" role="presentation" onClick={onClose}>
      <form
        className="album-dialog"
        role="dialog"
        aria-modal="true"
        aria-label={album ? 'Rename album' : 'New album'}
        onClick={(event) => event.stopPropagation()}
        onSubmit={(event) => { event.preventDefault(); if (name.trim()) onSave(name.trim()) }}
      >
        <button type="button" className="modal-close" onClick={onClose} aria-label="Close"><X size={18} /></button>
        <h2>{album ? 'Rename album' : 'New album'}</h2>
        <label><span>Album name</span><input value={name} onChange={(event) => setName(event.target.value)} maxLength="80" required autoFocus placeholder="Beach trip" /></label>
        <div className="photo-form-actions">
          <button type="submit" className="primary-button">{album ? 'Save name' : 'Create album'}</button>
        </div>
      </form>
    </div>
  )
}
```

- [ ] **Step 8: Create the photo detail modal**

Create `frontend/src/components/photos/PhotoDetailModal.jsx`:

```jsx
import { useEffect, useState } from 'react'
import { Download, Heart, Trash2, X } from 'lucide-react'
import { mediaUrl } from '../../api/photos'

export function PhotoDetailModal({ photo, albums, onClose, onSave, onDelete }) {
  const [form, setForm] = useState({
    caption: photo.caption || '',
    album_id: photo.album?.id || '',
    tags: (photo.tags || []).join(', '),
    location: photo.location || '',
    taken_at: photo.taken_at ? photo.taken_at.slice(0, 10) : '',
    favorite: photo.favorite,
  })
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    const onKey = (event) => { if (event.key === 'Escape') onClose() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  const update = (event) => setForm((current) => ({ ...current, [event.target.name]: event.target.value }))

  const submit = async (event) => {
    event.preventDefault()
    setSaving(true)
    setError('')
    try {
      await onSave(photo.id, {
        caption: form.caption || null,
        album_id: form.album_id || null,
        tags: form.tags.split(',').map((tag) => tag.trim()).filter(Boolean),
        location: form.location || null,
        taken_at: form.taken_at ? `${form.taken_at}T00:00:00Z` : null,
        favorite: form.favorite,
      })
      onClose()
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="modal-backdrop" role="presentation" onClick={onClose}>
      <section className="photo-modal" role="dialog" aria-modal="true" aria-label="Photo details" onClick={(event) => event.stopPropagation()}>
        <button type="button" className="modal-close" onClick={onClose} aria-label="Close"><X size={18} /></button>
        <img className="photo-modal-image" src={mediaUrl(photo.urls.display)} alt={photo.caption || photo.original_filename} />
        <form className="photo-form" onSubmit={submit}>
          <label><span>Caption</span><input name="caption" value={form.caption} onChange={update} maxLength="500" placeholder="What is happening here?" /></label>
          <label><span>Album</span><select name="album_id" value={form.album_id} onChange={update}><option value="">Unfiled</option>{albums.map((album) => <option key={album.id} value={album.id}>{album.name}</option>)}</select></label>
          <label><span>Tags</span><input name="tags" value={form.tags} onChange={update} placeholder="beach, summer" /></label>
          <label><span>Location</span><input name="location" value={form.location} onChange={update} maxLength="200" placeholder="Goa" /></label>
          <label><span>Date taken</span><input name="taken_at" type="date" value={form.taken_at} onChange={update} /></label>
          <button type="button" className={form.favorite ? 'favorite-toggle active' : 'favorite-toggle'} onClick={() => setForm((current) => ({ ...current, favorite: !current.favorite }))}>
            <Heart size={16} fill={form.favorite ? 'currentColor' : 'none'} /> {form.favorite ? 'Favorite' : 'Add to favorites'}
          </button>
          {error ? <div className="form-error" role="alert">{error}</div> : null}
          <div className="photo-form-actions">
            <button type="submit" className="primary-button" disabled={saving}>{saving ? 'Saving…' : 'Save changes'}</button>
            <a className="outline-button" href={mediaUrl(photo.urls.original)} download><Download size={16} /> Original</a>
            <button type="button" className="danger-button" onClick={async () => { if (window.confirm('Delete this photo permanently?')) { try { await onDelete(photo.id) } catch (requestError) { setError(requestError.message) } } }}><Trash2 size={16} /> Delete</button>
          </div>
        </form>
      </section>
    </div>
  )
}
```

- [ ] **Step 9: Create the Photo Vault page**

Create `frontend/src/pages/PhotoVault.jsx`:

```jsx
import { useCallback, useEffect, useState } from 'react'
import { Images, LoaderCircle, Plus, Search } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import {
  bulkPhotos, createAlbum, deleteAlbum, deletePhoto, getUsage, listAlbums, listPhotos,
  renameAlbum, updatePhoto, uploadPhoto,
} from '../api/photos'
import { AlbumDialog } from '../components/photos/AlbumDialog'
import { AlbumRail } from '../components/photos/AlbumRail'
import { BulkBar } from '../components/photos/BulkBar'
import { PhotoCard } from '../components/photos/PhotoCard'
import { PhotoDetailModal } from '../components/photos/PhotoDetailModal'
import { UploadDropzone } from '../components/photos/UploadDropzone'

const PAGE_SIZE = 50
const emptyFilters = { album: 'all', q: '', favorite: false, dateFrom: '', dateTo: '', sort: 'newest' }

export function PhotoVault() {
  const { token } = useAuth()
  const [filters, setFilters] = useState(emptyFilters)
  const [search, setSearch] = useState('')
  const [photos, setPhotos] = useState([])
  const [albums, setAlbums] = useState([])
  const [unfiledCount, setUnfiledCount] = useState(0)
  const [usage, setUsage] = useState({ used: 0, limit: 500 })
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [selected, setSelected] = useState(() => new Set())
  const [detail, setDetail] = useState(null)
  const [albumDialog, setAlbumDialog] = useState(null)
  const [uploading, setUploading] = useState([])
  const [uploadError, setUploadError] = useState('')

  useEffect(() => {
    const id = window.setTimeout(() => setFilters((current) => ({ ...current, q: search.trim() })), 300)
    return () => window.clearTimeout(id)
  }, [search])

  useEffect(() => { setSelected(new Set()) }, [filters])

  const query = useCallback((offset) => {
    const params = { limit: PAGE_SIZE, offset, sort: filters.sort }
    if (filters.q) params.q = filters.q
    if (filters.album === 'unfiled') params.album_id = 'unfiled'
    else if (filters.album !== 'all' && filters.album !== 'favorites') params.album_id = filters.album
    if (filters.favorite || filters.album === 'favorites') params.favorite = true
    if (filters.dateFrom) params.date_from = filters.dateFrom
    if (filters.dateTo) params.date_to = filters.dateTo
    return params
  }, [filters])

  const refresh = useCallback(async () => {
    if (!token) return
    setLoading(true)
    setError('')
    try {
      const [page, albumData, usageData] = await Promise.all([
        listPhotos(token, query(0)),
        listAlbums(token),
        getUsage(token),
      ])
      setPhotos(page.items)
      setTotal(page.total)
      setAlbums(albumData.items)
      setUnfiledCount(albumData.unfiled_count)
      setUsage(usageData)
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setLoading(false)
    }
  }, [token, query])

  useEffect(() => { refresh() }, [refresh])

  const loadMore = async () => {
    if (!token || loading) return
    setLoading(true)
    try {
      const page = await listPhotos(token, query(photos.length))
      setPhotos((current) => [...current, ...page.items])
      setTotal(page.total)
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setLoading(false)
    }
  }

  const toggleSelected = (id) => {
    setSelected((current) => {
      const next = new Set(current)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  const toggleFavorite = async (photo) => {
    setPhotos((current) => current.map((item) => item.id === photo.id ? { ...item, favorite: !item.favorite } : item))
    try {
      await updatePhoto(token, photo.id, { favorite: !photo.favorite })
    } catch (requestError) {
      setPhotos((current) => current.map((item) => item.id === photo.id ? { ...item, favorite: photo.favorite } : item))
      setError(requestError.message)
    }
  }

  const handleFiles = async (fileList) => {
    if (!token) return
    const files = Array.from(fileList)
    if (!files.length) return
    setUploadError('')
    const queue = files.map((file) => ({ name: file.name, progress: 0, status: 'waiting' }))
    setUploading(queue)
    const update = (index, patch) => setUploading((current) => current.map((item, i) => i === index ? { ...item, ...patch } : item))
    for (let start = 0; start < files.length; start += 3) {
      await Promise.all(files.slice(start, start + 3).map(async (file, offset) => {
        const index = start + offset
        if (file.size > 10 * 1024 * 1024) {
          update(index, { status: 'error', message: 'Larger than 10 MB' })
          return
        }
        const form = new FormData()
        form.append('file', file)
        if (filters.album !== 'all' && filters.album !== 'favorites' && filters.album !== 'unfiled') {
          form.append('album_id', filters.album)
        }
        update(index, { status: 'uploading' })
        try {
          await uploadPhoto(token, form, (progress) => update(index, { progress }))
          update(index, { status: 'done', progress: 100 })
        } catch (requestError) {
          update(index, { status: 'error', message: requestError.message })
          setUploadError(requestError.message)
        }
      }))
    }
    setUploading((current) => current.filter((item) => item.status !== 'done'))
    await refresh()
  }

  const handleBulk = async (action, albumId = null) => {
    if (!token || !selected.size) return
    try {
      await bulkPhotos(token, { ids: [...selected], action, album_id: action === 'move' ? albumId : undefined })
      setSelected(new Set())
      await refresh()
    } catch (requestError) {
      setError(requestError.message)
    }
  }

  const saveAlbum = async (name) => {
    try {
      if (albumDialog?.album) await renameAlbum(token, albumDialog.album.id, name)
      else await createAlbum(token, name)
      setAlbumDialog(null)
      await refresh()
    } catch (requestError) {
      setError(requestError.message)
    }
  }

  const removeAlbum = async (album) => {
    if (!window.confirm(`Delete “${album.name}”? Its photos will move to Unfiled.`)) return
    try {
      await deleteAlbum(token, album.id)
      if (filters.album === album.id) setFilters((current) => ({ ...current, album: 'all' }))
      await refresh()
    } catch (requestError) {
      setError(requestError.message)
    }
  }

  const savePhoto = async (id, updates) => {
    const updated = await updatePhoto(token, id, updates)
    setDetail(updated)
    await refresh()
    return updated
  }

  const removePhoto = async (id) => {
    await deletePhoto(token, id)
    setDetail(null)
    setSelected((current) => { const next = new Set(current); next.delete(id); return next })
    await refresh()
  }

  const activeAlbum = albums.find((album) => album.id === filters.album) || null
  const headerTitle = filters.album === 'all' ? 'All photos' : filters.album === 'favorites' ? 'Favorites' : filters.album === 'unfiled' ? 'Unfiled' : activeAlbum?.name || 'Photo Vault'

  return (
    <div className="page vault-page">
      <header className="vault-head">
        <div>
          <span className="eyebrow">PRIVATE PHOTO REPOSITORY</span>
          <h1>{headerTitle}</h1>
          <p>{usage.used} of {usage.limit} photos used · only you can see these images.</p>
        </div>
        <button type="button" className="primary-button" onClick={() => document.getElementById('vault-upload')?.click()}>
          <Plus size={17} /> Add photos
        </button>
      </header>

      <UploadDropzone onFiles={handleFiles} inputId="vault-upload" />
      {uploading.length ? (
        <div className="upload-queue" aria-live="polite">
          {uploading.map((item, index) => (
            <div key={`${item.name}-${index}`} className={item.status === 'error' ? 'upload-row error' : 'upload-row'}>
              <span>{item.name}</span>
              <small>{item.status === 'done' ? 'Done' : item.status === 'error' ? item.message : `${item.progress}%`}</small>
              <div className="upload-track"><i style={{ width: `${item.progress}%` }} /></div>
            </div>
          ))}
        </div>
      ) : null}
      {uploadError ? <div className="form-error" role="alert">{uploadError}</div> : null}
      {error ? <div className="form-error" role="alert">{error}</div> : null}

      <div className="vault-toolbar">
        <label className="vault-search"><Search size={16} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search captions, tags, places…" /></label>
        <button type="button" className={filters.favorite || filters.album === 'favorites' ? 'vault-filter active' : 'vault-filter'} onClick={() => setFilters((current) => ({ ...current, favorite: !current.favorite, album: current.album === 'favorites' ? 'all' : current.album }))}>Favorites</button>
        <label className="vault-date">From <input type="date" value={filters.dateFrom} onChange={(event) => setFilters((current) => ({ ...current, dateFrom: event.target.value }))} /></label>
        <label className="vault-date">To <input type="date" value={filters.dateTo} onChange={(event) => setFilters((current) => ({ ...current, dateTo: event.target.value }))} /></label>
        <select value={filters.sort} onChange={(event) => setFilters((current) => ({ ...current, sort: event.target.value }))} aria-label="Sort photos">
          <option value="newest">Newest first</option>
          <option value="oldest">Oldest first</option>
          <option value="taken">Date taken</option>
        </select>
        <button type="button" className="vault-clear" onClick={() => { setSearch(''); setFilters(emptyFilters) }}>Clear</button>
      </div>

      <AlbumRail
        albums={albums}
        unfiledCount={unfiledCount}
        selected={filters.album}
        onSelect={(album) => setFilters((current) => ({ ...current, album, favorite: album === 'favorites' }))}
        onNew={() => setAlbumDialog({ mode: 'create' })}
        onRename={(album) => setAlbumDialog({ mode: 'rename', album })}
        onDelete={removeAlbum}
      />

      {selected.size ? <BulkBar count={selected.size} albums={albums} onMove={(albumId) => handleBulk('move', albumId)} onFavorite={() => handleBulk('favorite')} onUnfavorite={() => handleBulk('unfavorite')} onDelete={() => { if (window.confirm(`Delete ${selected.size} photos?`)) handleBulk('delete') }} onClear={() => setSelected(new Set())} /> : null}

      {loading && !photos.length ? <div className="content-state"><LoaderCircle className="spin" /> Loading photos…</div> : photos.length ? (
        <div className="photo-grid">
          {photos.map((photo) => (
            <PhotoCard key={photo.id} photo={photo} selected={selected.has(photo.id)} onToggle={() => toggleSelected(photo.id)} onOpen={() => setDetail(photo)} onFavorite={() => toggleFavorite(photo)} />
          ))}
        </div>
      ) : (
        <div className="content-state">
          <Images size={30} />
          <strong>{filters.q || filters.favorite || filters.album !== 'all' ? 'No photos match these filters.' : 'Your vault is empty.'}</strong>
          <span>{filters.q || filters.favorite || filters.album !== 'all' ? 'Try clearing the search or filters.' : 'Add your first photos and they will appear here.'}</span>
        </div>
      )}

      {photos.length < total ? <button type="button" className="outline-button vault-more" onClick={loadMore} disabled={loading}>{loading ? 'Loading…' : 'Load more'}</button> : null}

      {detail ? <PhotoDetailModal photo={detail} albums={albums} onClose={() => setDetail(null)} onSave={savePhoto} onDelete={removePhoto} /> : null}
      {albumDialog ? <AlbumDialog album={albumDialog.album} onSave={saveAlbum} onClose={() => setAlbumDialog(null)} /> : null}
    </div>
  )
}
```

- [ ] **Step 10: Add the sidebar item and route**

In `frontend/src/components/Sidebar.jsx`, import `Images` and add the item after `My stories`:

```jsx
import { BookOpen, Home, Images, LayoutGrid, LogOut, Plus, Sparkles, Users, WalletCards } from 'lucide-react'
```

```jsx
  ['library', BookOpen, 'My stories'],
  ['photos', Images, 'Photo Vault'],
```

In `frontend/src/App.jsx`, import `PhotoVault` and add the page branch:

```jsx
import { PhotoVault } from './pages/PhotoVault'
```

```jsx
  const content = page === 'photos'
    ? <PhotoVault />
    : page === 'create'
      ? <CreateStory onDone={finishStory} />
      : page === 'library'
        ? <Library stories={stories} loading={storiesLoading} onShare={setShareStory} setPage={setPage} />
        : page === 'features'
          ? <Features />
          : page === 'plans'
            ? <Plans />
            : page === 'family'
              ? <Family users={familyUsers} />
              : <Home user={user} stories={stories.slice(0, 3)} loading={storiesLoading} setPage={setPage} onShare={setShareStory} />
```

- [ ] **Step 11: Add the styles**

Append to `frontend/src/styles.css`:

```css
.vault-page{display:grid;gap:18px}
.vault-head{display:flex;justify-content:space-between;gap:20px;align-items:flex-start}
.vault-head h1{font:700 clamp(32px,4vw,46px)/1.05 'Fraunces',serif;letter-spacing:-1.5px;margin:8px 0 6px}
.vault-head p{color:var(--muted);font-size:13px;margin:0}
.vault-dropzone{display:grid;justify-items:center;gap:5px;padding:26px;border:1.5px dashed #b6ac99;border-radius:18px;background:#fbfaf6;cursor:pointer;text-align:center}
.vault-dropzone.dragging{border-color:var(--purple);background:#f8f5ff}
.vault-dropzone svg{color:var(--purple)}
.vault-dropzone strong{font-size:14px}
.vault-dropzone span{font-size:11px;color:var(--muted)}
.upload-queue{display:grid;gap:8px;padding:14px;border:1px solid var(--line);border-radius:14px;background:var(--paper)}
.upload-row{display:grid;grid-template-columns:1fr auto;gap:5px 12px;font-size:12px}
.upload-row.error{color:#9c382b}
.upload-row small{color:var(--muted)}
.upload-row.error small{color:#9c382b}
.upload-track{grid-column:1/-1;height:5px;border-radius:4px;background:#e9e4d9;overflow:hidden}
.upload-track i{display:block;height:100%;background:var(--purple)}
.vault-toolbar{display:flex;flex-wrap:wrap;gap:9px;align-items:center}
.vault-search{display:flex;align-items:center;gap:7px;flex:1;min-width:220px;padding:0 12px;border:1px solid #d7d0c2;border-radius:11px;background:white;color:var(--muted)}
.vault-search input{flex:1;height:42px;border:0;background:transparent;color:var(--ink);outline:0}
.vault-filter,.vault-clear{border:1px solid var(--line);border-radius:10px;background:white;padding:9px 12px;font-weight:700;font-size:12px;cursor:pointer}
.vault-filter.active{border-color:var(--purple);color:var(--purple);background:#f8f5ff}
.vault-date{display:flex;align-items:center;gap:6px;font-size:11px;font-weight:700;color:var(--muted)}
.vault-date input{height:34px;border:1px solid var(--line);border-radius:8px;padding:0 7px;background:white;color:var(--ink)}
.vault-toolbar>select{height:38px;border:1px solid var(--line);border-radius:10px;background:white;padding:0 9px;font-size:12px;font-weight:700}
.album-rail{overflow-x:auto;padding-bottom:3px}
.album-chips{display:flex;gap:8px;align-items:center;min-width:max-content}
.album-chip-wrap{display:inline-flex;align-items:center;gap:4px;border-radius:30px;background:white;border:1px solid var(--line);padding:2px}
.album-chip-wrap.active{border-color:var(--purple);background:#f8f5ff}
.album-chip{display:inline-flex;align-items:center;gap:6px;border:0;border-radius:30px;background:white;padding:8px 12px;font-size:12px;font-weight:700;cursor:pointer;white-space:nowrap}
.album-chip.active{background:var(--ink);color:white}
.album-chip small{font-size:10px;color:var(--muted)}
.album-chip.active small{color:#c8d0dd}
.album-actions{display:inline-flex;gap:2px;padding-right:5px}
.album-actions button{border:0;background:none;font-size:10px;font-weight:700;color:var(--purple);cursor:pointer;padding:3px}
.album-new{border:1px dashed #b6ac99;background:#fffaf0}
.photo-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(190px,1fr));gap:14px}
.photo-card{position:relative;border:1px solid var(--line);border-radius:16px;overflow:hidden;background:var(--paper);transition:transform .18s ease,box-shadow .18s ease}
.photo-card:hover{transform:translateY(-2px);box-shadow:0 12px 26px #12223f12}
.photo-card.selected{outline:3px solid #7767e855;outline-offset:1px}
.photo-open{display:block;width:100%;border:0;padding:0;background:#eee;cursor:pointer}
.photo-open img{display:block;width:100%;height:180px;object-fit:cover}
.photo-fav,.photo-select{position:absolute;top:8px;display:grid;place-items:center;width:31px;height:31px;border:0;border-radius:50%;background:#ffffffdd;color:var(--ink);cursor:pointer;box-shadow:0 3px 9px #12223f1f}
.photo-fav{right:8px}
.photo-fav.active{color:#d95050}
.photo-select{left:8px}
.photo-meta{display:grid;gap:2px;padding:10px 12px 12px}
.photo-meta strong{font-size:12px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.photo-meta small{font-size:10px;color:var(--muted)}
.bulk-bar{position:sticky;top:12px;z-index:10;display:flex;flex-wrap:wrap;align-items:center;gap:8px;padding:10px 12px;border:1px solid #bdb2ff;border-radius:13px;background:#f8f5ff;box-shadow:0 8px 22px #12223f14}
.bulk-bar strong{font-size:12px}
.bulk-bar select,.bulk-bar button{height:34px;border:1px solid var(--line);border-radius:9px;background:white;padding:0 9px;font-size:11px;font-weight:700;cursor:pointer;display:inline-flex;align-items:center;gap:5px}
.bulk-bar .danger{color:#9c382b;border-color:#edaa9e}
.bulk-clear{margin-left:auto}
.vault-more{justify-self:center}
.modal-backdrop{position:fixed;inset:0;z-index:80;display:grid;place-items:center;padding:18px;background:#101b34cc;backdrop-filter:blur(3px)}
.photo-modal,.album-dialog,.picker-modal{position:relative;background:var(--paper);border:1px solid var(--line);border-radius:20px;box-shadow:0 25px 70px #00000040;max-height:92vh;overflow:auto}
.photo-modal{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(320px,.9fr);width:min(980px,100%)}
.photo-modal-image{width:100%;height:100%;max-height:92vh;object-fit:contain;background:#0c1426;border-radius:20px 0 0 20px}
.photo-form{display:grid;gap:12px;padding:34px 26px 24px}
.photo-form label{display:grid;gap:5px}
.photo-form label>span{font-size:10px;font-weight:800;color:#3f495a}
.photo-form input,.photo-form select{height:42px;border:1px solid #d7d0c2;border-radius:10px;background:white;padding:0 11px;color:var(--ink)}
.favorite-toggle{display:inline-flex;align-items:center;gap:7px;justify-self:start;border:1px solid var(--line);border-radius:10px;background:white;padding:8px 11px;font-size:11px;font-weight:700;cursor:pointer}
.favorite-toggle.active{color:#d95050;border-color:#edaa9e;background:#fff5f2}
.photo-form-actions{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.photo-form-actions .outline-button,.photo-form-actions .danger-button{min-height:42px}
.danger-button{border:1px solid #edaa9e;border-radius:12px;background:#fff0ed;color:#9c382b;padding:10px 13px;font-weight:700;cursor:pointer;display:inline-flex;align-items:center;gap:6px}
.modal-close{position:absolute;right:10px;top:10px;z-index:2;width:34px;height:34px;display:grid;place-items:center;border:0;border-radius:50%;background:#ffffffdd;cursor:pointer}
.album-dialog{width:min(420px,100%);padding:34px 24px 24px;display:grid;gap:14px}
.album-dialog h2,.picker-modal h2{font:700 26px 'Fraunces',serif;margin:0}
.album-dialog label{display:grid;gap:6px}
.album-dialog label>span{font-size:11px;font-weight:800}
.album-dialog input{height:44px;border:1px solid #d7d0c2;border-radius:10px;padding:0 11px}
.picker-modal{width:min(980px,100%);padding:26px;display:grid;gap:14px}
.picker-modal header{display:flex;justify-content:space-between;gap:14px;align-items:start}
.picker-modal header p{color:var(--muted);font-size:12px;margin:3px 0 0}
.picker-modal header button{border:0;background:none;cursor:pointer}
.picker-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(120px,1fr));gap:10px;max-height:48vh;overflow:auto}
.picker-photo{position:relative;border:2px solid transparent;border-radius:13px;padding:0;overflow:hidden;background:#eee;cursor:pointer}
.picker-photo img{display:block;width:100%;height:110px;object-fit:cover}
.picker-photo.active{border-color:var(--purple)}
.picker-photo span{position:absolute;inset:auto 5px 5px;background:#12223fdd;color:white;border-radius:7px;padding:3px;font-size:9px;font-weight:800}
.picker-empty{grid-column:1/-1;color:var(--muted);font-size:12px;text-align:center;padding:22px}
.picker-modal footer{display:flex;justify-content:flex-end;gap:8px}
@media(max-width:900px){.photo-modal{grid-template-columns:1fr}.photo-modal-image{max-height:42vh;border-radius:20px 20px 0 0}.vault-head{flex-direction:column}}
```

- [ ] **Step 12: Build the frontend**

Run: `cd frontend && npm run build`

Expected: build succeeds (warnings from Tailwind/lightningcss are pre-existing and harmless).

- [ ] **Step 13: Commit (only if the user asks)**

```bash
git add frontend/src/api/client.js frontend/src/api/photos.js frontend/src/components/photos frontend/src/pages/PhotoVault.jsx frontend/src/components/Sidebar.jsx frontend/src/App.jsx frontend/src/styles.css
git commit -m "feat(web): add photo vault"
```

---

### Task 7: Deploy foundation + organization

**Files:**
- Modify: `backend/.env.example`
- Modify: `scripts/deploy-backend.sh`
- Modify: `/opt/storymon/backend/.env` on the VPS
- Modify: `creds.txt`

**Interfaces:**
- Produces: production storage directory and photo settings.
- Consumes: migrations from Task 2.

- [ ] **Step 1: Document the new environment variables**

Append to `backend/.env.example`:

```dotenv
PHOTO_STORAGE_DIR=./.data/photos
MAX_PHOTOS_PER_USER=500
MAX_PHOTO_BYTES=10000000
MEDIA_URL_EXPIRE_MINUTES=1440
```

- [ ] **Step 2: Create the production storage directory during deploy**

In `scripts/deploy-backend.sh`, inside the remote block after `chown -R storymon:storymon '${APP_DIR}'`, add:

```sh
  install -d -o storymon -g storymon -m 750 /var/lib/storymon/photos
```

- [ ] **Step 3: Add production settings**

On the VPS, append to `/opt/storymon/backend/.env` if not already present:

```dotenv
PHOTO_STORAGE_DIR=/var/lib/storymon/photos
MAX_PHOTOS_PER_USER=500
MAX_PHOTO_BYTES=10000000
MEDIA_URL_EXPIRE_MINUTES=1440
```

Then:

```sh
chown storymon:storymon /opt/storymon/backend/.env
chmod 600 /opt/storymon/backend/.env
```

Add `PHOTO_STORAGE_DIR=/var/lib/storymon/photos` under the backend section of `creds.txt`.

- [ ] **Step 4: Deploy**

Run: `SERVER_HOST=200.97.178.9 ./scripts/deploy.sh`

Expected: migrations apply `0003_photo_vault`, API healthy, frontend builds, Nginx reloads.

- [ ] **Step 5: Verify health, routes, and storage**

```bash
curl -fsS https://storymon.tech/api/v1/health
curl -s -o /dev/null -w '%{http_code}\n' https://storymon.tech/
curl -s -o /dev/null -w '%{http_code}\n' https://storymon.tech/photos
```

Expected: `ok`, `200`, `200` (SPA fallback; the nav item drives the page, not a separate URL).

- [ ] **Step 6: Confirm the directory exists**

```bash
ssh root@200.97.178.9 'ls -ld /var/lib/storymon/photos'
```

Expected: `drwxr-x--- storymon storymon`.

- [ ] **Step 7: Commit (only if the user asks)**

```bash
git add backend/.env.example scripts/deploy-backend.sh
git commit -m "chore(deploy): configure photo vault storage"
```

---

### Task 8: Story photo links backend

**Files:**
- Modify: `backend/app/schemas/story.py`
- Modify: `backend/app/api/routes/stories.py`
- Create: `backend/tests/test_stories_photos.py`

**Interfaces:**
- Produces: `StoryCreate.photo_ids: list[str]` (max 8), `StoryRead.photo_ids: list[str]`.
- Consumes: `Photo`, `StoryPhoto`, `Story.photo_links`, `Photo.id`.

- [ ] **Step 1: Write the failing tests**

Create `backend/tests/test_stories_photos.py`:

```python
from tests.helpers import auth_headers, make_user, upload


def create_story(client, headers, photo_ids):
    return client.post(
        "/api/v1/stories",
        headers=headers,
        json={
            "title": "A Beach Day",
            "child": "Maya",
            "theme": "forest",
            "cover": "forest",
            "answers": {"hero": "Maya"},
            "photo_ids": photo_ids,
        },
    )


def test_story_stores_ordered_photo_ids(client, db_session):
    user = make_user(db_session)
    headers = auth_headers(user)
    first = upload(client, headers).json()
    second = upload(client, headers, filename="second.jpg").json()

    created = create_story(client, headers, [second["id"], first["id"]])
    assert created.status_code == 201
    assert created.json()["photo_ids"] == [second["id"], first["id"]]

    listed = client.get("/api/v1/stories", headers=headers).json()
    assert listed[0]["photo_ids"] == [second["id"], first["id"]]

    fetched = client.get(f"/api/v1/stories/{created.json()['id']}", headers=headers).json()
    assert fetched["photo_ids"] == [second["id"], first["id"]]


def test_story_rejects_foreign_photos(client, db_session):
    owner = make_user(db_session, "owner@example.com")
    other = make_user(db_session, "other@example.com")
    foreign = upload(client, auth_headers(other)).json()
    response = create_story(client, auth_headers(owner), [foreign["id"]])
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "invalid_photo"


def test_story_rejects_more_than_eight_photos(client, db_session):
    user = make_user(db_session)
    headers = auth_headers(user)
    ids = [upload(client, headers, filename=f"{index}.jpg").json()["id"] for index in range(9)]
    response = create_story(client, headers, ids)
    assert response.status_code == 422


def test_deleting_a_photo_removes_story_link(client, db_session):
    user = make_user(db_session)
    headers = auth_headers(user)
    photo = upload(client, headers).json()
    story = create_story(client, headers, [photo["id"]]).json()

    assert client.delete(f"/api/v1/photos/{photo['id']}", headers=headers).status_code == 204
    fetched = client.get(f"/api/v1/stories/{story['id']}", headers=headers).json()
    assert fetched["photo_ids"] == []
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `cd backend && .venv/bin/pytest tests/test_stories_photos.py -v`

Expected: FAIL because `photo_ids` is ignored or rejected.

- [ ] **Step 3: Add the schema fields**

In `backend/app/schemas/story.py`, add:

```python
class StoryCreate(BaseModel):
    title: str = Field(min_length=2, max_length=180)
    child: str = Field(min_length=1, max_length=100)
    theme: str = Field(default="forest", max_length=50)
    cover: str = Field(default="forest", max_length=30)
    answers: dict[str, Any] = Field(default_factory=dict)
    photo_ids: list[str] = Field(default_factory=list, max_length=8)
```

and add to `StoryRead`:

```python
    photo_ids: list[str] = Field(default_factory=list)
```

- [ ] **Step 4: Link photos in the story routes**

Replace `backend/app/api/routes/stories.py` with:

```python
from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.api.deps import CurrentUser, DbSession
from app.models.photo import Photo, StoryPhoto
from app.models.story import Story
from app.schemas.story import StoryCreate, StoryRead, StoryUpdate

router = APIRouter()


def _story_query():
    return select(Story).options(selectinload(Story.photo_links))


def owned_story_or_404(story_id: str, user_id: str, db: DbSession) -> Story:
    story = db.scalar(_story_query().where(Story.id == story_id, Story.owner_id == user_id))
    if story is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Story not found")
    return story


@router.get("", response_model=list[StoryRead])
def list_stories(current_user: CurrentUser, db: DbSession) -> list[Story]:
    statement = (
        _story_query()
        .where(Story.owner_id == current_user.id)
        .order_by(Story.created_at.desc())
    )
    return list(db.scalars(statement).all())


@router.post("", response_model=StoryRead, status_code=status.HTTP_201_CREATED)
def create_story(payload: StoryCreate, current_user: CurrentUser, db: DbSession) -> Story:
    photo_ids = list(dict.fromkeys(payload.photo_ids))
    if len(photo_ids) != len(payload.photo_ids):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "invalid_photo", "message": "Choose each photo only once."},
        )
    if photo_ids:
        owned = list(
            db.scalars(
                select(Photo.id).where(
                    Photo.id.in_(photo_ids), Photo.user_id == current_user.id
                )
            ).all()
        )
        if len(owned) != len(photo_ids):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"code": "invalid_photo", "message": "One or more photos are unavailable."},
            )

    story = Story(
        owner_id=current_user.id,
        **payload.model_dump(exclude={"photo_ids"}),
    )
    db.add(story)
    db.flush()
    for position, photo_id in enumerate(photo_ids):
        db.add(StoryPhoto(story_id=story.id, photo_id=photo_id, position=position))
    db.commit()
    return owned_story_or_404(story.id, current_user.id, db)


@router.get("/{story_id}", response_model=StoryRead)
def get_story(story_id: str, current_user: CurrentUser, db: DbSession) -> Story:
    return owned_story_or_404(story_id, current_user.id, db)


@router.patch("/{story_id}", response_model=StoryRead)
def update_story(
    story_id: str,
    payload: StoryUpdate,
    current_user: CurrentUser,
    db: DbSession,
) -> Story:
    story = owned_story_or_404(story_id, current_user.id, db)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(story, field, value)
    db.commit()
    return owned_story_or_404(story.id, current_user.id, db)


@router.delete("/{story_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_story(story_id: str, current_user: CurrentUser, db: DbSession) -> Response:
    story = owned_story_or_404(story_id, current_user.id, db)
    db.delete(story)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
```

- [ ] **Step 5: Run the tests**

Run: `cd backend && .venv/bin/pytest tests/test_stories_photos.py -v`

Expected: 4 passed.

- [ ] **Step 6: Run the full backend suite and Ruff**

Run: `cd backend && .venv/bin/pytest -q && .venv/bin/ruff check app tests`

Expected: all tests pass; Ruff clean.

- [ ] **Step 7: Commit (only if the user asks)**

```bash
git add backend/app/schemas/story.py backend/app/api/routes/stories.py backend/tests/test_stories_photos.py
git commit -m "feat(api): link story photos to the vault"
```

---

### Task 9: Story builder vault picker

**Files:**
- Create: `frontend/src/components/photos/PhotoPicker.jsx`
- Modify: `frontend/src/pages/CreateStory.jsx`
- Modify: `frontend/src/styles.css`

**Interfaces:**
- Produces: `<PhotoPicker token selected max onChange onClose />`.
- Consumes: `listPhotos`, `uploadPhoto`, `mediaUrl`, `StoryCreate.photo_ids`.

- [ ] **Step 1: Create the picker**

Create `frontend/src/components/photos/PhotoPicker.jsx`:

```jsx
import { useEffect, useState } from 'react'
import { Search, X } from 'lucide-react'
import { listPhotos, mediaUrl, uploadPhoto } from '../../api/photos'
import { UploadDropzone } from './UploadDropzone'

export function PhotoPicker({ token, selected, max = 8, onChange, onClose }) {
  const [photos, setPhotos] = useState([])
  const [query, setQuery] = useState('')
  const [debounced, setDebounced] = useState('')
  const [chosen, setChosen] = useState(selected)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    const id = window.setTimeout(() => setDebounced(query.trim()), 300)
    return () => window.clearTimeout(id)
  }, [query])

  useEffect(() => {
    let active = true
    setLoading(true)
    listPhotos(token, { limit: 100, q: debounced || undefined })
      .then((page) => { if (active) setPhotos(page.items) })
      .catch((requestError) => { if (active) setError(requestError.message) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [token, debounced])

  const toggle = (photo) => {
    const exists = chosen.some((item) => item.id === photo.id)
    if (exists) setChosen((current) => current.filter((item) => item.id !== photo.id))
    else setChosen((current) => current.length < max ? [...current, photo] : current)
  }

  const upload = async (files) => {
    setError('')
    for (const file of Array.from(files)) {
      if (file.size > 10 * 1024 * 1024) {
        setError(`${file.name} is larger than 10 MB.`)
        continue
      }
      const form = new FormData()
      form.append('file', file)
      try {
        const photo = await uploadPhoto(token, form)
        setPhotos((current) => [photo, ...current])
        setChosen((current) => current.length < max ? [...current, photo] : current)
      } catch (requestError) {
        setError(requestError.message)
      }
    }
  }

  return (
    <div className="modal-backdrop" role="presentation" onClick={onClose}>
      <section className="picker-modal" role="dialog" aria-modal="true" aria-label="Choose photos" onClick={(event) => event.stopPropagation()}>
        <header>
          <div><h2>Choose photos</h2><p>{chosen.length} of {max} selected</p></div>
          <button type="button" onClick={onClose} aria-label="Close"><X size={18} /></button>
        </header>
        <label className="vault-search"><Search size={16} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search your vault" /></label>
        <UploadDropzone onFiles={upload} inputId="picker-upload" />
        {error ? <div className="form-error" role="alert">{error}</div> : null}
        <div className="picker-grid">
          {photos.map((photo) => {
            const active = chosen.some((item) => item.id === photo.id)
            return (
              <button type="button" key={photo.id} className={active ? 'picker-photo active' : 'picker-photo'} onClick={() => toggle(photo)}>
                <img src={mediaUrl(photo.urls.thumb)} alt={photo.caption || photo.original_filename} />
                <span>{active ? 'Selected' : ''}</span>
              </button>
            )
          })}
          {!loading && !photos.length ? <p className="picker-empty">No photos yet. Upload some above.</p> : null}
        </div>
        <footer>
          <button type="button" className="outline-button" onClick={onClose}>Cancel</button>
          <button type="button" className="primary-button" onClick={() => onChange(chosen)}>Use {chosen.length} photo{chosen.length === 1 ? '' : 's'}</button>
        </footer>
      </section>
    </div>
  )
}
```

- [ ] **Step 2: Integrate the picker into the story builder**

In `frontend/src/pages/CreateStory.jsx`:

Replace the imports and state:

```jsx
import { ArrowLeft, ArrowRight, Check, ImagePlus, LoaderCircle, Sparkles, Upload, X } from 'lucide-react'
import { useMemo, useState } from 'react'
import { AgentOrb } from '../components/AgentOrb'
import { PhotoPicker } from '../components/photos/PhotoPicker'
import { mediaUrl } from '../api/photos'
import { useAuth } from '../context/AuthContext'
import { questions, themes } from '../data'

export function CreateStory({ onDone }) {
  const { token } = useAuth()
  const [step, setStep] = useState(0)
  const [selectedPhotos, setSelectedPhotos] = useState([])
  const [pickerOpen, setPickerOpen] = useState(false)
  const [theme, setTheme] = useState('forest')
  const [answers, setAnswers] = useState({ hero: '', people: '', place: '' })
  const [generating, setGenerating] = useState(false)
  const [error, setError] = useState('')
```

Remove the `inputRef` and `addFiles` lines:

```jsx
  const inputRef = useRef(null)
```

```jsx
  const addFiles = (event) => {
    const files = Array.from(event.target.files || [])
    setPhotos((old) => [...old, ...files.map((file) => ({ name: file.name, url: URL.createObjectURL(file) }))].slice(0, 8))
  }
```

Replace the upload section:

```jsx
          <section className="upload-card">
            <div className="card-title"><span><ImagePlus /></span><div><h2>Add your favorite moments</h2><p>3–8 photos work beautifully. Faces, places and candid moments are best.</p></div></div>
            <button type="button" className="dropzone" onClick={() => setPickerOpen(true)}><Upload /><strong>Choose photos</strong><span>From your vault or upload new · up to 8 photos</span></button>
            <div className="photo-strip">
              {selectedPhotos.map((photo) => (
                <div key={photo.id}>
                  <img src={mediaUrl(photo.urls.thumb)} alt={photo.caption || photo.original_filename} />
                  <button type="button" onClick={() => setSelectedPhotos((current) => current.filter((item) => item.id !== photo.id))}><X size={13} /></button>
                </div>
              ))}
              {selectedPhotos.length === 0 ? <><div className="dummy-photo one">👦🏽</div><div className="dummy-photo two">👵🏽</div><div className="dummy-photo three">🐕</div></> : null}
            </div>
          </section>
```

In `create`, add the photo ids to the payload:

```jsx
      await onDone({
        title: `${hero}'s ${selectedTheme.title} Adventure`,
        child: hero,
        theme: selectedTheme.title,
        cover: theme,
        answers,
        photo_ids: selectedPhotos.map((photo) => photo.id),
      })
```

Render the picker before the closing `</div>` of the page:

```jsx
      {pickerOpen ? (
        <PhotoPicker
          token={token}
          selected={selectedPhotos}
          max={8}
          onChange={(photos) => { setSelectedPhotos(photos); setPickerOpen(false) }}
          onClose={() => setPickerOpen(false)}
        />
      ) : null}
```

- [ ] **Step 3: Build the frontend**

Run: `cd frontend && npm run build`

Expected: build succeeds.

- [ ] **Step 4: Commit (only if the user asks)**

```bash
git add frontend/src/components/photos/PhotoPicker.jsx frontend/src/pages/CreateStory.jsx frontend/src/styles.css
git commit -m "feat(web): pick vault photos in the story builder"
```

---

### Task 10: Deploy Phase 3 and production E2E

**Files:**
- Modify: `/opt/storymon/backend/.env` on the VPS
- No repo files (unless the E2E script is kept for reuse)

**Interfaces:**
- Consumes: all backend/frontend work.
- Produces: production proof that upload, albums, search, bulk, signed files, and story links work.

- [ ] **Step 1: Deploy**

Run: `SERVER_HOST=200.97.178.9 ./scripts/deploy.sh`

Expected: migrations apply, API healthy, frontend builds, Nginx reloads.

- [ ] **Step 2: Verify the new endpoints exist**

```bash
curl -s -o /dev/null -w 'photos usage: %{http_code}\n' https://storymon.tech/api/v1/photos/usage
curl -s -o /dev/null -w 'albums: %{http_code}\n' https://storymon.tech/api/v1/albums
```

Expected: `401` for both (auth required), not `404`.

- [ ] **Step 3: Run the production E2E script**

Create `/tmp/opencode/photo_e2e.py` locally:

```python
import io
import json
import time
import urllib.error
import urllib.request
import uuid

from PIL import Image
from sqlalchemy import select

from app.core.security import create_access_token, hash_password
from app.db.session import SessionLocal
from app.models.photo import Album, Photo
from app.models.user import User

BASE = "http://127.0.0.1:8000/api/v1"
EMAIL = f"photo-e2e-{int(time.time())}@example.com"


def call(method, path, payload=None, token=None):
    data = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(BASE + path, data=data, method=method)
    if data is not None:
        request.add_header("Content-Type", "application/json")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            body = response.read()
            return response.status, json.loads(body) if body else None
    except urllib.error.HTTPError as error:
        body = error.read()
        return error.code, json.loads(body) if body else None


def multipart(fields, filename, content_type, data):
    boundary = f"----storymon{uuid.uuid4().hex}"
    chunks = []
    for key, value in fields.items():
        chunks.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{value}\r\n'.encode()
        )
    chunks.append(
        f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\nContent-Type: {content_type}\r\n\r\n'.encode()
        + data
        + b"\r\n"
    )
    chunks.append(f"--{boundary}--\r\n".encode())
    return b"".join(chunks), f"multipart/form-data; boundary={boundary}"


def upload_file(token, data):
    body, content_type = multipart({"caption": "E2E sunset", "tags": "beach,summer", "location": "Goa"}, "e2e.jpg", "image/jpeg", data)
    request = urllib.request.Request(BASE + "/photos", data=body, method="POST")
    request.add_header("Content-Type", content_type)
    request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.status, json.loads(response.read())


with SessionLocal() as db:
    user = User(
        name="Photo E2E",
        email=EMAIL,
        password_hash=hash_password("e2e-password-123"),
        email_verified=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(user.id, user.token_version)

buffer = io.BytesIO()
Image.new("RGB", (640, 480), "orange").save(buffer, format="JPEG")
status, photo = upload_file(token, buffer.getvalue())
assert status == 201, (status, photo)
assert photo["album"] is None
assert photo["tags"] == ["beach", "summer"]

status, album = call("POST", "/albums", {"name": "E2E Beach"}, token)
assert status == 201, (status, album)

status, moved = call("POST", "/photos/bulk", {"ids": [photo["id"]], "action": "move", "album_id": album["id"]}, token)
assert status == 200 and moved["updated"] == 1, (status, moved)

status, listed = call("GET", "/photos?q=sunset&favorite=false", token=token)
assert status == 200 and listed["total"] == 1, (status, listed)

thumb = BASE + photo["urls"]["thumb"]
with urllib.request.urlopen(thumb, timeout=30) as response:
    assert response.status == 200
    assert response.headers["Content-Type"].startswith("image/webp")

status, story = call(
    "POST",
    "/stories",
    {
        "title": "E2E Story",
        "child": "Maya",
        "theme": "forest",
        "cover": "forest",
        "answers": {"hero": "Maya"},
        "photo_ids": [photo["id"]],
    },
    token,
)
assert status == 201 and story["photo_ids"] == [photo["id"]], (status, story)

status, _ = call("DELETE", f"/photos/{photo['id']}", token=token)
assert status == 204, status

status, story_after = call("GET", f"/stories/{story['id']}", token=token)
assert status == 200 and story_after["photo_ids"] == [], (status, story_after)

with SessionLocal() as db:
    assert db.get(Photo, photo["id"]) is None
    album_row = db.scalar(select(Album).where(Album.id == album["id"]))
    if album_row is not None:
        db.delete(album_row)
        db.commit()
    user_row = db.scalar(select(User).where(User.email == EMAIL))
    if user_row is not None:
        db.delete(user_row)
        db.commit()

print("PHOTO_E2E_OK", EMAIL)
```

- [ ] **Step 4: Run the E2E on the VPS**

Copy the script to the server, run it as `storymon`, then remove it:

```bash
SSH_ASKPASS=/tmp/opencode/askpass.sh SSH_ASKPASS_REQUIRE=force setsid -w scp -o StrictHostKeyChecking=accept-new /tmp/opencode/photo_e2e.py root@200.97.178.9:/tmp/photo_e2e.py
SSH_ASKPASS=/tmp/opencode/askpass.sh SSH_ASKPASS_REQUIRE=force setsid -w ssh -o StrictHostKeyChecking=accept-new root@200.97.178.9 "chown storymon:storymon /tmp/photo_e2e.py && su -s /bin/bash storymon -c 'cd /opt/storymon/backend && .venv/bin/python /tmp/photo_e2e.py'; rc=\$?; rm -f /tmp/photo_e2e.py; exit \$rc"
```

Expected: `PHOTO_E2E_OK ...` and no leftover test user or photo.

- [ ] **Step 5: Manual browser smoke**

Open `https://storymon.tech`, log in, open **Photo Vault**, and verify:

- upload a JPEG and a PNG;
- thumbnails load;
- create an album, move a photo, rename it, delete it (photo moves to Unfiled);
- search by caption/tag/location;
- favorite/unfavorite;
- bulk select → favorite → move → delete;
- open a photo, edit caption/tags/location/date, download original, delete;
- open **Create a story**, pick vault photos, create a story, and confirm it succeeds.

- [ ] **Step 6: Final verification**

Run:

```bash
cd backend && .venv/bin/pytest -q && .venv/bin/ruff check app tests
cd ../frontend && npm run build
```

Expected: all backend tests pass, Ruff clean, frontend build succeeds.

- [ ] **Step 7: Commit (only if the user asks)**

```bash
git add -A
git commit -m "feat: add photo vault and story photo integration"
```

