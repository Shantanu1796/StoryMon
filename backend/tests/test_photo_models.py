import pytest
from sqlalchemy.exc import IntegrityError

from app.models.photo import Album, Photo, StoryPhoto
from app.models.story import Story
from app.models.user import User


def make_user(db, email="owner@example.com"):
    user = User(name="Owner", email=email, password_hash="hash", email_verified=True)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def test_photo_album_and_story_links(db_session):
    user = make_user(db_session)
    album = Album(user_id=user.id, name="Beach")
    db_session.add(album)
    db_session.commit()
    db_session.refresh(album)

    photo = Photo(
        user_id=user.id,
        album_id=album.id,
        caption="Sunset",
        tags=["beach", "summer"],
        original_filename="sunset.jpg",
        mime_type="image/jpeg",
        size_bytes=10,
        width=640,
        height=480,
        storage_key=f"{user.id}/photo-1",
    )
    db_session.add(photo)
    db_session.commit()
    db_session.refresh(photo)

    story = Story(
        owner_id=user.id,
        title="A Beach Day",
        child="Maya",
        theme="forest",
        cover="forest",
        answers={},
    )
    db_session.add(story)
    db_session.commit()
    db_session.refresh(story)
    db_session.add(StoryPhoto(story_id=story.id, photo_id=photo.id, position=0))
    db_session.commit()
    db_session.expire_all()

    assert db_session.get(Photo, photo.id).album.name == "Beach"
    assert db_session.get(Story, story.id).photo_ids == [photo.id]


def test_album_names_are_case_insensitively_unique(db_session):
    user = make_user(db_session)
    db_session.add(Album(user_id=user.id, name="Beach"))
    db_session.commit()
    db_session.add(Album(user_id=user.id, name="beach"))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
