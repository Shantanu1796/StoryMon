from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.api.deps import CurrentUser, DbSession
from app.models.family import FamilyCircle, FamilyMembership, StoryShare
from app.models.story import Story
from app.models.user import User
from app.schemas.family import (
    FamilyCircleCreate,
    FamilyCircleDetail,
    FamilyCircleRead,
    FamilyCircleUpdate,
    FamilyMemberRead,
    InviteCreate,
    InviteCreated,
    InvitePreview,
    SharedStoryRead,
)
from app.services.email import EmailSender, get_email_sender, send_family_invite_email
from app.services.family_invites import (
    InvalidInvite,
    accept_invite_token,
    create_invite,
    require_invite,
)

router = APIRouter()
EmailSenderDep = Annotated[EmailSender, Depends(get_email_sender)]


def _not_found(message: str = "Family circle not found") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail={"code": "not_found", "message": message},
    )


def _forbidden(message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail={"code": "forbidden", "message": message},
    )


def _circle_or_404(circle_id: str, db: Session) -> FamilyCircle:
    circle = db.scalar(select(FamilyCircle).where(FamilyCircle.id == circle_id))
    if circle is None:
        raise _not_found()
    return circle


def _membership(
    circle_id: str, user_id: str, db: Session
) -> FamilyMembership | None:
    return db.scalar(
        select(FamilyMembership).where(
            FamilyMembership.circle_id == circle_id,
            FamilyMembership.user_id == user_id,
        )
    )


def _require_member(
    circle_id: str, user_id: str, db: Session
) -> tuple[FamilyCircle, FamilyMembership]:
    circle = _circle_or_404(circle_id, db)
    membership = _membership(circle_id, user_id, db)
    if membership is None:
        raise _not_found()
    return circle, membership


def _require_owner(
    circle_id: str, user_id: str, db: Session
) -> tuple[FamilyCircle, FamilyMembership]:
    circle, membership = _require_member(circle_id, user_id, db)
    if membership.role != "owner":
        raise _forbidden("Only the circle owner can do this.")
    return circle, membership


def _circle_read(circle: FamilyCircle, membership: FamilyMembership) -> FamilyCircleRead:
    return FamilyCircleRead(
        id=circle.id,
        name=circle.name,
        owner_id=circle.owner_id,
        owner_name=circle.owner.name,
        my_role=membership.role,
        member_count=len(circle.memberships),
        created_at=circle.created_at,
    )


def _circle_detail(
    circle: FamilyCircle, membership: FamilyMembership
) -> FamilyCircleDetail:
    base = _circle_read(circle, membership)
    return FamilyCircleDetail(
        **base.model_dump(),
        members=[
            FamilyMemberRead(
                user_id=item.user_id,
                name=item.user.name,
                email=item.user.email,
                role=item.role,
                joined_at=item.joined_at,
            )
            for item in sorted(circle.memberships, key=lambda item: item.joined_at)
        ],
    )


def _shared_story(share: StoryShare) -> SharedStoryRead:
    return SharedStoryRead(
        id=share.story.id,
        title=share.story.title,
        child=share.story.child,
        theme=share.story.theme,
        cover=share.story.cover,
        shared_by_name=share.shared_by.name,
        created_at=share.created_at,
    )


@router.get("/circles", response_model=list[FamilyCircleRead])
def list_circles(current_user: CurrentUser, db: DbSession) -> list[FamilyCircleRead]:
    memberships = db.scalars(
        select(FamilyMembership)
        .where(FamilyMembership.user_id == current_user.id)
        .options(
            joinedload(FamilyMembership.circle).joinedload(FamilyCircle.owner),
            joinedload(FamilyMembership.circle).selectinload(FamilyCircle.memberships),
        )
        .order_by(FamilyMembership.joined_at.asc())
    ).all()
    result = []
    for membership in memberships:
        circle = membership.circle
        result.append(_circle_read(circle, membership))
    return result


@router.post(
    "/circles", response_model=FamilyCircleRead, status_code=status.HTTP_201_CREATED
)
def create_circle(
    payload: FamilyCircleCreate, current_user: CurrentUser, db: DbSession
) -> FamilyCircleRead:
    existing = db.scalar(
        select(FamilyCircle).where(
            FamilyCircle.owner_id == current_user.id,
            func.lower(FamilyCircle.name) == payload.name.lower(),
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "circle_exists", "message": "You already have a circle with that name."},
        )
    circle = FamilyCircle(owner_id=current_user.id, name=payload.name)
    db.add(circle)
    db.flush()
    membership = FamilyMembership(circle_id=circle.id, user_id=current_user.id, role="owner")
    db.add(membership)
    db.commit()
    db.refresh(circle)
    db.refresh(membership)
    circle = db.scalar(
        select(FamilyCircle)
        .where(FamilyCircle.id == circle.id)
        .options(
            joinedload(FamilyCircle.owner),
            selectinload(FamilyCircle.memberships),
        )
    )
    return _circle_read(circle, membership)


@router.get("/circles/{circle_id}", response_model=FamilyCircleDetail)
def get_circle(
    circle_id: str, current_user: CurrentUser, db: DbSession
) -> FamilyCircleDetail:
    circle, membership = _require_member(circle_id, current_user.id, db)
    circle = db.scalar(
        select(FamilyCircle)
        .where(FamilyCircle.id == circle.id)
        .options(
            joinedload(FamilyCircle.owner),
            selectinload(FamilyCircle.memberships).joinedload(FamilyMembership.user),
        )
    )
    return _circle_detail(circle, membership)


@router.patch("/circles/{circle_id}", response_model=FamilyCircleRead)
def update_circle(
    circle_id: str,
    payload: FamilyCircleUpdate,
    current_user: CurrentUser,
    db: DbSession,
) -> FamilyCircleRead:
    circle, membership = _require_owner(circle_id, current_user.id, db)
    duplicate = db.scalar(
        select(FamilyCircle).where(
            FamilyCircle.owner_id == current_user.id,
            func.lower(FamilyCircle.name) == payload.name.lower(),
            FamilyCircle.id != circle.id,
        )
    )
    if duplicate is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "circle_exists", "message": "You already have a circle with that name."},
        )
    circle.name = payload.name
    db.commit()
    db.refresh(circle)
    circle = db.scalar(
        select(FamilyCircle)
        .where(FamilyCircle.id == circle.id)
        .options(
            joinedload(FamilyCircle.owner),
            selectinload(FamilyCircle.memberships),
        )
    )
    return _circle_read(circle, membership)


@router.delete("/circles/{circle_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_circle(
    circle_id: str, current_user: CurrentUser, db: DbSession
) -> Response:
    circle, _ = _require_owner(circle_id, current_user.id, db)
    db.delete(circle)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/circles/{circle_id}/members/me", status_code=status.HTTP_204_NO_CONTENT)
def leave_circle(
    circle_id: str, current_user: CurrentUser, db: DbSession
) -> Response:
    _, membership = _require_member(circle_id, current_user.id, db)
    if membership.role == "owner":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "owner_cannot_leave", "message": "Delete the circle instead."},
        )
    db.execute(
        StoryShare.__table__.delete().where(
            StoryShare.circle_id == circle_id,
            StoryShare.shared_by_id == current_user.id,
        )
    )
    db.delete(membership)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/circles/{circle_id}/invites",
    response_model=InviteCreated,
    status_code=status.HTTP_201_CREATED,
)
def invite_member(
    circle_id: str,
    payload: InviteCreate,
    background_tasks: BackgroundTasks,
    current_user: CurrentUser,
    db: DbSession,
    email_sender: EmailSenderDep,
) -> InviteCreated:
    circle, _ = _require_member(circle_id, current_user.id, db)
    email = payload.email.lower()
    existing_user = db.scalar(select(User).where(User.email == email))
    if existing_user is not None and _membership(circle.id, existing_user.id, db) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "already_member", "message": "That person is already in this circle."},
        )
    invite, raw_token = create_invite(db, circle, email, current_user)
    background_tasks.add_task(
        send_family_invite_email,
        email_sender,
        email,
        current_user.name,
        circle.name,
        raw_token,
    )
    return InviteCreated(email=invite.email, expires_at=invite.expires_at)


@router.get("/invites/{token}", response_model=InvitePreview)
def preview_invite(token: str, db: DbSession) -> InvitePreview:
    try:
        invite = require_invite(db, token)
    except InvalidInvite as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "invalid_invite", "message": str(error)},
        ) from error
    return InvitePreview(
        circle_name=invite.circle.name,
        inviter_name=invite.invited_by.name,
        email=invite.email,
        expires_at=invite.expires_at,
    )


@router.post("/invites/accept", response_model=FamilyCircleRead)
def accept_invite_route(
    token: str, current_user: CurrentUser, db: DbSession
) -> FamilyCircleRead:
    try:
        membership, invite = accept_invite_token(db, token, current_user)
    except InvalidInvite as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "invalid_invite", "message": str(error)},
        ) from error
    circle = db.scalar(
        select(FamilyCircle)
        .where(FamilyCircle.id == invite.circle_id)
        .options(
            joinedload(FamilyCircle.owner),
            selectinload(FamilyCircle.memberships),
        )
    )
    return _circle_read(circle, membership)


@router.get("/circles/{circle_id}/stories", response_model=list[SharedStoryRead])
def list_circle_stories(
    circle_id: str, current_user: CurrentUser, db: DbSession
) -> list[SharedStoryRead]:
    _require_member(circle_id, current_user.id, db)
    shares = db.scalars(
        select(StoryShare)
        .where(StoryShare.circle_id == circle_id)
        .options(joinedload(StoryShare.story), joinedload(StoryShare.shared_by))
        .order_by(StoryShare.created_at.desc())
    ).all()
    return [_shared_story(share) for share in shares]


@router.post(
    "/circles/{circle_id}/stories/{story_id}",
    response_model=SharedStoryRead,
    status_code=status.HTTP_201_CREATED,
)
def share_story(
    circle_id: str, story_id: str, current_user: CurrentUser, db: DbSession
) -> SharedStoryRead:
    _require_member(circle_id, current_user.id, db)
    story = db.scalar(
        select(Story).where(Story.id == story_id, Story.owner_id == current_user.id)
    )
    if story is None:
        raise _not_found("Story not found")
    existing = db.scalar(
        select(StoryShare).where(
            StoryShare.story_id == story_id,
            StoryShare.circle_id == circle_id,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "already_shared", "message": "This story is already shared here."},
        )
    share = StoryShare(
        story_id=story_id,
        circle_id=circle_id,
        shared_by_id=current_user.id,
    )
    db.add(share)
    db.commit()
    share = db.scalar(
        select(StoryShare)
        .where(StoryShare.id == share.id)
        .options(joinedload(StoryShare.story), joinedload(StoryShare.shared_by))
    )
    return _shared_story(share)


@router.delete(
    "/circles/{circle_id}/stories/{story_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def unshare_story(
    circle_id: str, story_id: str, current_user: CurrentUser, db: DbSession
) -> Response:
    _, membership = _require_member(circle_id, current_user.id, db)
    story = db.scalar(select(Story).where(Story.id == story_id))
    if story is None:
        raise _not_found("Story not found")
    if story.owner_id != current_user.id and membership.role != "owner":
        raise _forbidden("Only the story owner or circle owner can unshare this story.")
    share = db.scalar(
        select(StoryShare).where(
            StoryShare.story_id == story_id,
            StoryShare.circle_id == circle_id,
        )
    )
    if share is None:
        raise _not_found("Shared story not found")
    db.delete(share)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
