from datetime import UTC, datetime, timedelta

from app.models.family import FamilyCircle, FamilyInvite, FamilyMembership
from app.models.user import User
from app.services.family_invites import create_invite
from tests.helpers import make_user

PASSWORD = "correct-horse-9"


def make_circle(db, owner):
    circle = FamilyCircle(owner_id=owner.id, name="Sunday cousins")
    db.add(circle)
    db.commit()
    db.refresh(circle)
    return circle


def signup(client, email, invite_token):
    return client.post(
        "/api/v1/auth/signup",
        json={
            "name": "Family Member",
            "email": email,
            "password": PASSWORD,
            "invite_token": invite_token,
        },
    )


def test_new_user_signup_with_invite_joins_circle(client, db_session, fake_email):
    owner = make_user(db_session)
    circle = make_circle(db_session, owner)
    _, raw = create_invite(db_session, circle, "family@example.com", owner)

    response = signup(client, "family@example.com", raw)

    assert response.status_code == 202
    user = db_session.query(User).filter_by(email="family@example.com").one()
    assert user.email_verified is False
    membership = db_session.query(FamilyMembership).filter_by(user_id=user.id).one()
    assert membership.circle_id == circle.id
    assert membership.role == "member"
    assert db_session.query(FamilyInvite).one().accepted_at is not None
    assert fake_email.messages[0]["to"] == "family@example.com"


def test_invite_email_mismatch_is_rejected(client, db_session):
    owner = make_user(db_session)
    circle = make_circle(db_session, owner)
    _, raw = create_invite(db_session, circle, "family@example.com", owner)

    response = signup(client, "other@example.com", raw)

    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "invalid_invite"
    assert db_session.query(User).filter_by(email="other@example.com").count() == 0


def test_existing_verified_user_signup_with_invite_joins_circle(
    client, db_session, fake_email
):
    owner = make_user(db_session)
    invitee = make_user(db_session, "family@example.com")
    circle = make_circle(db_session, owner)
    _, raw = create_invite(db_session, circle, invitee.email, owner)

    response = signup(client, invitee.email, raw)

    assert response.status_code == 202
    membership = db_session.query(FamilyMembership).filter_by(user_id=invitee.id).one()
    assert membership.circle_id == circle.id
    assert "already have" in fake_email.messages[0]["subject"].lower()


def test_expired_invite_is_rejected(client, db_session):
    owner = make_user(db_session)
    circle = make_circle(db_session, owner)
    invite, raw = create_invite(db_session, circle, "family@example.com", owner)
    invite.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db_session.commit()

    response = signup(client, "family@example.com", raw)

    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "invalid_invite"
