from __future__ import annotations

import io

from PIL import Image

import app.services.storybook_jobs as jobs
import app.services.storybook_pipeline as pipeline_module
from app.core.config import settings
from app.models.story import Story
from app.models.storybook import Storybook, StorybookEvent, StorybookPage
from app.services.media import create_storybook_token
from app.services.storybook_providers import LocalImageProvider
from app.storage.storybooks import StorybookStorage
from tests.helpers import auth_headers, image_bytes, make_user, upload


def _create_story(client, headers, photo_ids):
    response = client.post(
        "/api/v1/stories",
        headers=headers,
        json={
            "title": "Maya and the Lantern Trail",
            "child": "Maya",
            "theme": "Enchanted Forest",
            "cover": "forest",
            "answers": {
                "hero": "Maya, age 7, who can talk to fireflies",
                "people": "Nani and Momo the dog",
                "place": "the old mango tree",
                "object": "a red paper lantern",
                "lesson": "being brave does not mean being unafraid",
                "mood": "warm and a little mysterious",
                "ending": "Adventure always finds us together.",
            },
            "photo_ids": photo_ids,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _process(monkeypatch, db, storybook, photo_storage, storybook_storage):
    monkeypatch.setattr(jobs, "get_photo_storage", lambda: photo_storage)
    monkeypatch.setattr(pipeline_module, "get_storybook_storage", lambda: storybook_storage)
    return jobs.run_storybook(db, storybook)


def test_local_provider_returns_png():
    data = LocalImageProvider().generate("a brave little hero", aspect_ratio="4:3")
    image = Image.open(io.BytesIO(data))
    assert image.format == "PNG"
    assert image.size == (896, 672)


def test_enqueue_process_and_read_storybook(
    client, db_session, monkeypatch, photo_storage, storybook_storage
):
    user = make_user(db_session)
    headers = auth_headers(user)
    photo = upload(client, headers).json()
    story = _create_story(client, headers, [photo["id"]])

    response = client.post(f"/api/v1/stories/{story['id']}/storybook", headers=headers)
    assert response.status_code == 202, response.text
    queued = response.json()
    assert queued["status"] == "queued"
    assert queued["story_id"] == story["id"]

    duplicate = client.post(f"/api/v1/stories/{story['id']}/storybook", headers=headers)
    assert duplicate.json()["id"] == queued["id"]

    book = db_session.get(Storybook, queued["id"])
    assert _process(monkeypatch, db_session, book, photo_storage, storybook_storage)

    detail = client.get(f"/api/v1/storybooks/{queued['id']}", headers=headers).json()
    assert detail["status"] == "completed"
    assert detail["page_count"] == settings.storybook_max_pages
    assert len(detail["pages"]) == settings.storybook_max_pages
    assert all(page["image_url"] for page in detail["pages"])

    story_row = db_session.get(Story, story["id"])
    assert story_row.status == "ready"
    assert "Maya" in story_row.content

    page_count = db_session.query(StorybookPage).count()
    assert page_count == settings.storybook_max_pages
    event_types = {
        event.type
        for event in db_session.query(StorybookEvent).filter_by(storybook_id=book.id)
    }
    assert {"run.started", "plan.updated", "page.ready", "storybook.completed"} <= event_types

    image_url = detail["pages"][0]["image_url"]
    image_response = client.get(f"/api/v1{image_url}")
    assert image_response.status_code == 200
    assert image_response.headers["content-type"] == "image/png"
    assert image_response.content[:8] == b"\x89PNG\r\n\x1a\n"

    listed = client.get("/api/v1/storybooks", headers=headers).json()
    assert listed[0]["id"] == book.id
    assert listed[0]["cover_url"]


def test_storybook_events_stream_replays(
    client, db_session, monkeypatch, photo_storage, storybook_storage
):
    user = make_user(db_session)
    headers = auth_headers(user)
    story = _create_story(client, headers, [])
    book_id = client.post(
        f"/api/v1/stories/{story['id']}/storybook", headers=headers
    ).json()["id"]
    book = db_session.get(Storybook, book_id)
    assert _process(monkeypatch, db_session, book, photo_storage, storybook_storage)

    token = create_storybook_token(book.id, user.id, user.token_version, "events")
    response = client.get(f"/api/v1/storybooks/{book.id}/events?token={token}")
    assert response.status_code == 200
    body = response.text
    assert "event: storybook.completed" in body
    assert "event: plan.updated" in body
    assert "stream.end" in body

    bad = client.get(f"/api/v1/storybooks/{book.id}/events?token=not-a-token")
    assert bad.status_code == 401


def test_storybook_is_private(client, db_session, monkeypatch, photo_storage, storybook_storage):
    owner = make_user(db_session, "owner@example.com")
    other = make_user(db_session, "other@example.com")
    story = _create_story(client, auth_headers(owner), [])
    book_id = client.post(
        f"/api/v1/stories/{story['id']}/storybook", headers=auth_headers(owner)
    ).json()["id"]

    assert (
        client.get(f"/api/v1/storybooks/{book_id}", headers=auth_headers(other)).status_code
        == 404
    )
    assert (
        client.get(
            f"/api/v1/storybooks/{book_id}/export.pdf", headers=auth_headers(other)
        ).status_code
        == 404
    )
    assert (
        client.get(f"/api/v1/storybooks/{book_id}/events", headers=auth_headers(other)).status_code
        in {401, 422}
    )
    assert (
        client.post(
            f"/api/v1/stories/{story['id']}/storybook", headers=auth_headers(other)
        ).status_code
        == 404
    )


def test_retry_requeues_failed_storybook(client, db_session):
    user = make_user(db_session)
    headers = auth_headers(user)
    story = _create_story(client, headers, [])
    book_id = client.post(
        f"/api/v1/stories/{story['id']}/storybook", headers=headers
    ).json()["id"]
    book = db_session.get(Storybook, book_id)
    book.status = "failed"
    book.error = "boom"
    db_session.commit()

    response = client.post(f"/api/v1/storybooks/{book_id}/retry", headers=headers)
    assert response.status_code == 202
    assert response.json()["status"] == "queued"
    assert response.json()["error"] is None


def test_run_next_storybook_claims_oldest_queued(
    client, db_session, monkeypatch, photo_storage, storybook_storage
):
    user = make_user(db_session)
    headers = auth_headers(user)
    story = _create_story(client, headers, [])
    queued_id = client.post(
        f"/api/v1/stories/{story['id']}/storybook", headers=headers
    ).json()["id"]

    monkeypatch.setattr(jobs, "get_photo_storage", lambda: photo_storage)
    monkeypatch.setattr(pipeline_module, "get_storybook_storage", lambda: storybook_storage)
    processed = jobs.run_next_storybook(db_session)
    assert processed is not None
    assert processed.id == queued_id
    assert processed.status == "completed"
    assert jobs.run_next_storybook(db_session) is None


def test_storage_rejects_escape(tmp_path):
    storage = StorybookStorage(str(tmp_path))
    try:
        storage.path("../escape.png")
    except ValueError:
        pass
    else:  # pragma: no cover
        raise AssertionError("expected ValueError")
    data = image_bytes()
    storage.save(StorybookStorage.page_key("book", 1), data)
    assert storage.path(StorybookStorage.page_key("book", 1)).read_bytes() == data


def test_export_storybook_pdf(
    client, db_session, monkeypatch, photo_storage, storybook_storage
):
    user = make_user(db_session)
    headers = auth_headers(user)
    story = _create_story(client, headers, [])
    book_id = client.post(
        f"/api/v1/stories/{story['id']}/storybook", headers=headers
    ).json()["id"]
    book = db_session.get(Storybook, book_id)
    assert _process(monkeypatch, db_session, book, photo_storage, storybook_storage)

    response = client.get(
        f"/api/v1/storybooks/{book_id}/export.pdf", headers=headers
    )
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    disposition = response.headers["content-disposition"]
    assert "attachment" in disposition
    assert disposition.rstrip('"').endswith(".pdf")
    assert response.content[:5] == b"%PDF-"
    assert len(response.content) > 5000


def test_export_pdf_requires_completed_storybook(client, db_session):
    user = make_user(db_session)
    headers = auth_headers(user)
    story = _create_story(client, headers, [])
    book_id = client.post(
        f"/api/v1/stories/{story['id']}/storybook", headers=headers
    ).json()["id"]

    response = client.get(
        f"/api/v1/storybooks/{book_id}/export.pdf", headers=headers
    )
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "storybook_not_ready"
