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
