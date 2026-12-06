from datetime import UTC, datetime, timedelta

import pytest

from app.models.family import FamilyCircle, FamilyMembership
from app.services.family_invites import (
    InvalidInvite,
    accept_invite,
    create_invite,
    find_invite,
    invite_is_valid,
    require_invite,
)
from tests.helpers import make_user


def make_circle(db, owner):
    circle = FamilyCircle(owner_id=owner.id, name="Sunday cousins")
    db.add(circle)
    db.commit()
    db.refresh(circle)
    return circle


def test_create_invite_hashes_token(db_session):
    owner = make_user(db_session)
    circle = make_circle(db_session, owner)
    invite, raw = create_invite(db_session, circle, "Family@Example.com", owner)

    assert invite.email == "family@example.com"
    assert invite.token_hash != raw
    assert find_invite(db_session, raw).id == invite.id


def test_new_invite_invalidates_previous_pending_invite(db_session):
    owner = make_user(db_session)
    circle = make_circle(db_session, owner)
    _, first = create_invite(db_session, circle, "family@example.com", owner)
    _, second = create_invite(db_session, circle, "family@example.com", owner)

    assert find_invite(db_session, first) is None
    assert find_invite(db_session, second) is not None


def test_expired_or_used_invite_is_rejected(db_session):
    owner = make_user(db_session)
    circle = make_circle(db_session, owner)
    invite, raw = create_invite(db_session, circle, "family@example.com", owner)
    invite.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db_session.commit()
    assert not invite_is_valid(invite)
    with pytest.raises(InvalidInvite):
        require_invite(db_session, raw)

    invite, raw = create_invite(db_session, circle, "family@example.com", owner)
    invite.accepted_at = datetime.now(UTC)
    db_session.commit()
    assert not invite_is_valid(invite)


def test_accept_invite_creates_one_membership(db_session):
    owner = make_user(db_session)
    invitee = make_user(db_session, "family@example.com")
    circle = make_circle(db_session, owner)
    invite, _ = create_invite(db_session, circle, invitee.email, owner)

    membership = accept_invite(db_session, invite, invitee)
    again = accept_invite(db_session, invite, invitee)

    assert membership.id == again.id
    assert membership.role == "member"
    assert db_session.query(FamilyMembership).count() == 1


def test_accept_invite_rejects_email_mismatch(db_session):
    owner = make_user(db_session)
    invitee = make_user(db_session, "family@example.com")
    other = make_user(db_session, "other@example.com")
    circle = make_circle(db_session, owner)
    invite, _ = create_invite(db_session, circle, invitee.email, owner)

    with pytest.raises(InvalidInvite):
        accept_invite(db_session, invite, other)
