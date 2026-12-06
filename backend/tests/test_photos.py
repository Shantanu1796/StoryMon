from app.core.config import settings
from tests.helpers import auth_headers, make_user, upload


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
