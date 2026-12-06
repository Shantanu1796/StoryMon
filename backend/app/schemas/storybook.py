from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class StorybookPageRead(BaseModel):
    page_number: int
    text: str
    status: str
    image_url: str | None = None

    model_config = ConfigDict(from_attributes=True)


class StorybookRead(BaseModel):
    id: str
    story_id: str
    status: str
    title: str
    summary: str | None
    style_guide: str | None
    cover_page_number: int | None
    page_count: int
    provider: str
    model: str
    cost_estimate: float
    error: str | None
    created_at: datetime
    updated_at: datetime
    events_url: str | None = None
    pages: list[StorybookPageRead] = Field(default_factory=list)


class StorybookListItem(BaseModel):
    id: str
    story_id: str
    status: str
    title: str
    page_count: int
    cover_url: str | None = None
    created_at: datetime


class StorybookEventRead(BaseModel):
    seq: int
    type: str
    agent: str | None
    title: str
    payload: dict[str, Any]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
