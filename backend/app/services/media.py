from datetime import UTC, datetime, timedelta

import jwt

from app.core.config import settings

MEDIA_TYPE = "media"
MEDIA_VARIANTS = {"thumb", "display", "original"}

STORYBOOK_MEDIA_TYPE = "storybook_media"
STORYBOOK_SCOPES = {"events", "page"}


def create_media_token(
    photo_id: str,
    user_id: str,
    token_version: int,
    variant: str,
    expires_minutes: int | None = None,
) -> str:
    expires_at = datetime.now(UTC) + timedelta(
        minutes=expires_minutes
        if expires_minutes is not None
        else settings.media_url_expire_minutes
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


def create_storybook_token(
    storybook_id: str,
    user_id: str,
    token_version: int,
    scope: str,
    page_number: int | None = None,
    expires_minutes: int | None = None,
) -> str:
    expires_at = datetime.now(UTC) + timedelta(
        minutes=expires_minutes
        if expires_minutes is not None
        else settings.storybook_event_url_expire_minutes
    )
    return jwt.encode(
        {
            "sub": storybook_id,
            "uid": user_id,
            "ver": token_version,
            "typ": STORYBOOK_MEDIA_TYPE,
            "scope": scope,
            "page": page_number,
            "exp": expires_at,
        },
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )


def decode_storybook_token(token: str) -> dict:
    payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    if (
        payload.get("typ") != STORYBOOK_MEDIA_TYPE
        or not payload.get("sub")
        or not payload.get("uid")
        or payload.get("scope") not in STORYBOOK_SCOPES
    ):
        raise jwt.InvalidTokenError("Invalid storybook token")
    return payload
