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
