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
    assert (
        client.post("/api/v1/albums", headers=auth_headers(first), json={"name": "Beach"}).status_code
        == 201
    )
    assert (
        client.post("/api/v1/albums", headers=auth_headers(second), json={"name": "Beach"}).status_code
        == 201
    )


def test_album_ownership_is_enforced(client, db_session):
    owner = make_user(db_session, "owner@example.com")
    other = make_user(db_session, "other@example.com")
    album = client.post(
        "/api/v1/albums", headers=auth_headers(owner), json={"name": "Beach"}
    ).json()
    assert (
        client.patch(
            f"/api/v1/albums/{album['id']}", headers=auth_headers(other), json={"name": "X"}
        ).status_code
        == 404
    )
    assert (
        client.delete(f"/api/v1/albums/{album['id']}", headers=auth_headers(other)).status_code
        == 404
    )
