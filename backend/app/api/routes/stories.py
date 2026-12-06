from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.api.deps import CurrentUser, DbSession
from app.api.routes.storybooks import storybook_to_read
from app.models.photo import Photo, StoryPhoto
from app.models.story import Story
from app.schemas.story import StoryCreate, StoryRead, StoryUpdate
from app.schemas.storybook import StorybookRead
from app.services.storybook_jobs import enqueue_storybook

router = APIRouter()


def _story_query():
    return select(Story).options(selectinload(Story.photo_links))


def owned_story_or_404(story_id: str, user_id: str, db: DbSession) -> Story:
    story = db.scalar(_story_query().where(Story.id == story_id, Story.owner_id == user_id))
    if story is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Story not found")
    return story


@router.get("", response_model=list[StoryRead])
def list_stories(current_user: CurrentUser, db: DbSession) -> list[Story]:
    statement = (
        _story_query()
        .where(Story.owner_id == current_user.id)
        .order_by(Story.created_at.desc())
    )
    return list(db.scalars(statement).all())


@router.post("", response_model=StoryRead, status_code=status.HTTP_201_CREATED)
def create_story(payload: StoryCreate, current_user: CurrentUser, db: DbSession) -> Story:
    photo_ids = list(dict.fromkeys(payload.photo_ids))
    if len(photo_ids) != len(payload.photo_ids):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "invalid_photo", "message": "Choose each photo only once."},
        )
    if photo_ids:
        owned = list(
            db.scalars(
                select(Photo.id).where(
                    Photo.id.in_(photo_ids), Photo.user_id == current_user.id
                )
            ).all()
        )
        if len(owned) != len(photo_ids):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"code": "invalid_photo", "message": "One or more photos are unavailable."},
            )

    story = Story(
        owner_id=current_user.id,
        **payload.model_dump(exclude={"photo_ids"}),
    )
    db.add(story)
    db.flush()
    for position, photo_id in enumerate(photo_ids):
        db.add(StoryPhoto(story_id=story.id, photo_id=photo_id, position=position))
    db.commit()
    return owned_story_or_404(story.id, current_user.id, db)


@router.get("/{story_id}", response_model=StoryRead)
def get_story(story_id: str, current_user: CurrentUser, db: DbSession) -> Story:
    return owned_story_or_404(story_id, current_user.id, db)


@router.post(
    "/{story_id}/storybook",
    response_model=StorybookRead,
    status_code=status.HTTP_202_ACCEPTED,
)
def generate_storybook(
    story_id: str, current_user: CurrentUser, db: DbSession
) -> StorybookRead:
    story = owned_story_or_404(story_id, current_user.id, db)
    storybook = enqueue_storybook(db, story, current_user.id)
    return storybook_to_read(storybook, current_user)


@router.patch("/{story_id}", response_model=StoryRead)
def update_story(
    story_id: str,
    payload: StoryUpdate,
    current_user: CurrentUser,
    db: DbSession,
) -> Story:
    story = owned_story_or_404(story_id, current_user.id, db)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(story, field, value)
    db.commit()
    return owned_story_or_404(story.id, current_user.id, db)


@router.delete("/{story_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_story(story_id: str, current_user: CurrentUser, db: DbSession) -> Response:
    story = owned_story_or_404(story_id, current_user.id, db)
    db.delete(story)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
