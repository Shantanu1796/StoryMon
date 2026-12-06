import re

from app.models.family import FamilyMembership
from tests.helpers import auth_headers, make_user


def create_circle(client, headers, name="Sunday cousins"):
    return client.post("/api/v1/family/circles", headers=headers, json={"name": name})


def invite(client, headers, circle_id, email):
    return client.post(
        f"/api/v1/family/circles/{circle_id}/invites",
        headers=headers,
        json={"email": email},
    )


def token_from_message(text):
    match = re.search(r"accept-invite\?token=([A-Za-z0-9_\-]+)", text)
    assert match, text
    return match.group(1)


def test_invite_preview_and_accept(client, db_session, fake_email):
    owner = make_user(db_session, "owner@example.com")
    invitee = make_user(db_session, "family@example.com")
    circle = create_circle(client, auth_headers(owner)).json()

    sent = invite(client, auth_headers(owner), circle["id"], invitee.email)
    assert sent.status_code == 201
    assert sent.json()["email"] == invitee.email
    token = token_from_message(fake_email.messages[0]["text"])

    preview = client.get(f"/api/v1/family/invites/{token}")
    assert preview.status_code == 200
    assert preview.json()["circle_name"] == "Sunday cousins"
    assert preview.json()["inviter_name"] == owner.name

    accepted = client.post(
        f"/api/v1/family/invites/accept?token={token}",
        headers=auth_headers(invitee),
    )
    assert accepted.status_code == 200
    assert accepted.json()["id"] == circle["id"]
    membership = db_session.query(FamilyMembership).filter_by(user_id=invitee.id).one()
    assert membership.role == "member"

    again = client.post(
        f"/api/v1/family/invites/accept?token={token}",
        headers=auth_headers(invitee),
    )
    assert again.status_code == 200
    assert again.json()["id"] == circle["id"]

    assert client.get(f"/api/v1/family/invites/{token}").status_code == 404


def test_inviting_existing_member_is_rejected(client, db_session, fake_email):
    owner = make_user(db_session, "owner@example.com")
    member = make_user(db_session, "member@example.com")
    circle = create_circle(client, auth_headers(owner)).json()
    db_session.add(FamilyMembership(circle_id=circle["id"], user_id=member.id))
    db_session.commit()

    response = invite(client, auth_headers(owner), circle["id"], member.email)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "already_member"
    assert fake_email.messages == []


def test_new_invite_invalidates_old_token(client, db_session, fake_email):
    owner = make_user(db_session, "owner@example.com")
    circle = create_circle(client, auth_headers(owner)).json()
    assert invite(client, auth_headers(owner), circle["id"], "family@example.com").status_code == 201
    first = token_from_message(fake_email.messages[0]["text"])
    assert invite(client, auth_headers(owner), circle["id"], "family@example.com").status_code == 201
    second = token_from_message(fake_email.messages[1]["text"])

    assert client.get(f"/api/v1/family/invites/{first}").status_code == 404
    assert client.get(f"/api/v1/family/invites/{second}").status_code == 200


def test_invalid_invite_is_404(client):
    assert client.get("/api/v1/family/invites/not-a-real-token").status_code == 404
