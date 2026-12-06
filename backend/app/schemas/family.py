from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, field_validator


class FamilyCircleCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Circle name cannot be empty")
        return value


class FamilyCircleUpdate(FamilyCircleCreate):
    pass


class FamilyMemberRead(BaseModel):
    user_id: str
    name: str
    email: EmailStr
    role: str
    joined_at: datetime


class FamilyCircleRead(BaseModel):
    id: str
    name: str
    owner_id: str
    owner_name: str
    my_role: str
    member_count: int
    created_at: datetime


class FamilyCircleDetail(FamilyCircleRead):
    members: list[FamilyMemberRead]


class InviteCreate(BaseModel):
    email: EmailStr


class InviteCreated(BaseModel):
    email: EmailStr
    expires_at: datetime


class InvitePreview(BaseModel):
    circle_name: str
    inviter_name: str
    email: EmailStr
    expires_at: datetime


class SharedStoryRead(BaseModel):
    id: str
    title: str
    child: str
    theme: str
    cover: str
    shared_by_name: str
    created_at: datetime
