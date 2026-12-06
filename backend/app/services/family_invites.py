import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.family import FamilyCircle, FamilyInvite, FamilyMembership
from app.models.user import User
from app.services.auth_tokens import hash_token


class InvalidInvite(Exception):
    pass


def _now() -> datetime:
    return datetime.now(UTC)


def _aware(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def invite_is_valid(invite: FamilyInvite) -> bool:
    return invite.accepted_at is None and _aware(invite.expires_at) > _now()


def create_invite(
    db: Session,
    circle: FamilyCircle,
    email: str,
    invited_by: User,
) -> tuple[FamilyInvite, str]:
    normalized = email.strip().lower()
    db.execute(
        delete(FamilyInvite).where(
            FamilyInvite.circle_id == circle.id,
            FamilyInvite.email == normalized,
            FamilyInvite.accepted_at.is_(None),
        )
    )
    raw_token = secrets.token_urlsafe(32)
    invite = FamilyInvite(
        circle_id=circle.id,
        email=normalized,
        token_hash=hash_token(raw_token),
        invited_by_id=invited_by.id,
        expires_at=_now() + timedelta(days=settings.family_invite_expire_days),
    )
    db.add(invite)
    db.commit()
    db.refresh(invite)
    return invite, raw_token


def find_invite(db: Session, raw_token: str) -> FamilyInvite | None:
    return db.scalar(
        select(FamilyInvite).where(FamilyInvite.token_hash == hash_token(raw_token))
    )


def require_invite(db: Session, raw_token: str) -> FamilyInvite:
    invite = find_invite(db, raw_token)
    if invite is None or not invite_is_valid(invite):
        raise InvalidInvite("This invitation is invalid or has expired.")
    return invite


def accept_invite(db: Session, invite: FamilyInvite, user: User) -> FamilyMembership:
    if invite.email != user.email.lower():
        raise InvalidInvite("This invitation belongs to a different email address.")
    membership = db.scalar(
        select(FamilyMembership).where(
            FamilyMembership.circle_id == invite.circle_id,
            FamilyMembership.user_id == user.id,
        )
    )
    if membership is None:
        role = "owner" if invite.circle.owner_id == user.id else "member"
        membership = FamilyMembership(
            circle_id=invite.circle_id,
            user_id=user.id,
            role=role,
        )
        db.add(membership)
    invite.accepted_at = _now()
    db.commit()
    db.refresh(membership)
    return membership


def accept_invite_token(
    db: Session, raw_token: str, user: User
) -> tuple[FamilyMembership, FamilyInvite]:
    invite = find_invite(db, raw_token)
    if invite is None or invite.email != user.email.lower():
        raise InvalidInvite("This invitation is invalid or belongs to a different email.")
    if invite.accepted_at is not None:
        membership = db.scalar(
            select(FamilyMembership).where(
                FamilyMembership.circle_id == invite.circle_id,
                FamilyMembership.user_id == user.id,
            )
        )
        if membership is None:
            raise InvalidInvite("This invitation has already been used.")
        return membership, invite
    if not invite_is_valid(invite):
        raise InvalidInvite("This invitation is invalid or has expired.")
    return accept_invite(db, invite, user), invite
