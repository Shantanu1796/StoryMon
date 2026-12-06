import re

from app.models.auth_token import AuthToken
from app.models.user import User

SIGNUP = {"name": "Maya Patel", "email": "maya@example.com", "password": "correct-horse-9"}


def token_from_message(text: str, path: str) -> str:
    match = re.search(rf"{re.escape(path)}\?token=([A-Za-z0-9_\-]+)", text)
    assert match, text
    return match.group(1)


def signup(client, payload=SIGNUP):
    return client.post("/api/v1/auth/signup", json=payload)


def test_signup_creates_unverified_user_and_sends_email(client, db_session, fake_email):
    response = signup(client)
    assert response.status_code == 202
    assert response.json() == {"status": "check_email"}
    user = db_session.query(User).filter_by(email="maya@example.com").one()
    assert user.email_verified is False
    assert len(fake_email.messages) == 1
    assert fake_email.messages[0]["to"] == "maya@example.com"
    assert db_session.query(AuthToken).filter_by(user_id=user.id).count() == 1


def test_login_blocked_until_verified(client, fake_email):
    signup(client)
    token = token_from_message(fake_email.messages[0]["text"], "/verify-email")
    blocked = client.post(
        "/api/v1/auth/login",
        json={"email": "maya@example.com", "password": SIGNUP["password"]},
    )
    assert blocked.status_code == 403
    assert blocked.json()["detail"]["code"] == "email_not_verified"

    verified = client.post("/api/v1/auth/verify-email", json={"token": token})
    assert verified.status_code == 200
    assert verified.json()["access_token"]

    logged_in = client.post(
        "/api/v1/auth/login",
        json={"email": "maya@example.com", "password": SIGNUP["password"]},
    )
    assert logged_in.status_code == 200


def test_resend_invalidates_previous_token(client, fake_email):
    signup(client)
    first = token_from_message(fake_email.messages[0]["text"], "/verify-email")
    client.post("/api/v1/auth/resend-verification", json={"email": "maya@example.com"})
    second = token_from_message(fake_email.messages[1]["text"], "/verify-email")
    assert client.post("/api/v1/auth/verify-email", json={"token": first}).status_code == 400
    assert client.post("/api/v1/auth/verify-email", json={"token": second}).status_code == 200


def test_forgot_password_is_generic_and_sends_for_known_users(client, fake_email):
    unknown = client.post("/api/v1/auth/forgot-password", json={"email": "nobody@example.com"})
    assert unknown.status_code == 202
    assert fake_email.messages == []

    signup(client)
    fake_email.messages.clear()
    known = client.post("/api/v1/auth/forgot-password", json={"email": "maya@example.com"})
    assert known.status_code == 202
    assert len(fake_email.messages) == 1


def test_reset_changes_password_and_revokes_old_sessions(client, fake_email):
    signup(client)
    verify_token = token_from_message(fake_email.messages[0]["text"], "/verify-email")
    session = client.post("/api/v1/auth/verify-email", json={"token": verify_token}).json()
    old_headers = {"Authorization": f"Bearer {session['access_token']}"}

    fake_email.messages.clear()
    client.post("/api/v1/auth/forgot-password", json={"email": "maya@example.com"})
    reset_token = token_from_message(fake_email.messages[0]["text"], "/reset-password")

    reset = client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "new_password": "new-password-123"},
    )
    assert reset.status_code == 200

    assert client.get("/api/v1/auth/me", headers=old_headers).status_code == 401
    assert client.post(
        "/api/v1/auth/login",
        json={"email": "maya@example.com", "password": SIGNUP["password"]},
    ).status_code == 401
    assert client.post(
        "/api/v1/auth/login",
        json={"email": "maya@example.com", "password": "new-password-123"},
    ).status_code == 200
    assert client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "new_password": "another-password-1"},
    ).status_code == 400


def test_signup_does_not_reveal_existing_account(client, fake_email):
    signup(client)
    response = signup(client)
    assert response.status_code == 202
    assert response.json() == {"status": "check_email"}
