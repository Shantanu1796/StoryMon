import pytest
from sqlalchemy.exc import IntegrityError

from app.models.family import FamilyCircle, FamilyInvite, FamilyMembership, StoryShare
from app.models.story import Story
from tests.helpers import make_user


def test_membership_is_unique_per_circle_and_user(db_session):
    user = make_user(db_session)
    circle = FamilyCircle(owner_id=user.id, name="Sunday cousins")
    db_session.add(circle)
    db_session.flush()
    db_session.add(FamilyMembership(circle_id=circle.id, user_id=user.id, role="owner"))
    db_session.commit()

    db_session.add(FamilyMembership(circle_id=circle.id, user_id=user.id))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_story_share_is_unique_per_story_and_circle(db_session):
    user = make_user(db_session)
    circle = FamilyCircle(owner_id=user.id, name="Sunday cousins")
    story = Story(owner_id=user.id, title="A Beach Day", child="Maya", theme="forest")
    db_session.add_all([circle, story])
    db_session.flush()
    db_session.add(
        StoryShare(story_id=story.id, circle_id=circle.id, shared_by_id=user.id)
    )
    db_session.commit()

    db_session.add(
        StoryShare(story_id=story.id, circle_id=circle.id, shared_by_id=user.id)
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_deleting_circle_removes_members_invites_and_shares(db_session):
    user = make_user(db_session)
    circle = FamilyCircle(owner_id=user.id, name="Sunday cousins")
    story = Story(owner_id=user.id, title="A Beach Day", child="Maya", theme="forest")
    db_session.add_all([circle, story])
    db_session.flush()
    db_session.add_all(
        [
            FamilyMembership(circle_id=circle.id, user_id=user.id, role="owner"),
            FamilyInvite(
                circle_id=circle.id,
                email="family@example.com",
                token_hash="x" * 64,
                invited_by_id=user.id,
                expires_at=circle.created_at,
            ),
            StoryShare(story_id=story.id, circle_id=circle.id, shared_by_id=user.id),
        ]
    )
    db_session.commit()

    db_session.delete(circle)
    db_session.commit()

    assert db_session.query(FamilyMembership).count() == 0
    assert db_session.query(FamilyInvite).count() == 0
    assert db_session.query(StoryShare).count() == 0
