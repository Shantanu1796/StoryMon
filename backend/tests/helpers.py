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
