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
