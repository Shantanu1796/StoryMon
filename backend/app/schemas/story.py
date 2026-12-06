from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class StoryCreate(BaseModel):
    title: str = Field(min_length=2, max_length=180)
    child: str = Field(min_length=1, max_length=100)
    theme: str = Field(default="forest", max_length=50)
    cover: str = Field(default="forest", max_length=30)
    answers: dict[str, Any] = Field(default_factory=dict)
    photo_ids: list[str] = Field(default_factory=list, max_length=8)


class StoryUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=180)
    status: str | None = Field(default=None, max_length=30)
    content: str | None = None


class StoryRead(BaseModel):
    id: str
    title: str
    child: str
    theme: str
    status: str
    cover: str
    answers: dict[str, Any]
    content: str | None
    created_at: datetime
    updated_at: datetime
    photo_ids: list[str] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)

