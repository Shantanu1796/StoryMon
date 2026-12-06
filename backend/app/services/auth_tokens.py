import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.auth_token import AuthToken
from app.models.user import User

PURPOSE_VERIFY = "verify_email"
PURPOSE_RESET = "reset_password"

TOKEN_TTL = {
    PURPOSE_VERIFY: timedelta(hours=24),
    PURPOSE_RESET: timedelta(minutes=30),
}


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _is_expired(expires_at: datetime) -> bool:
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    return expires_at <= datetime.now(UTC)


def issue_token(db: Session, user: User, purpose: str) -> str:
    now = datetime.now(UTC)
    db.execute(
        update(AuthToken)
        .where(
            AuthToken.user_id == user.id,
            AuthToken.purpose == purpose,
            AuthToken.used_at.is_(None),
        )
        .values(used_at=now)
    )
    raw_token = secrets.token_urlsafe(32)
    db.add(
        AuthToken(
            user_id=user.id,
            purpose=purpose,
            token_hash=hash_token(raw_token),
            expires_at=now + TOKEN_TTL[purpose],
        )
    )
    db.commit()
    return raw_token


def consume_token(db: Session, raw_token: str, purpose: str) -> AuthToken | None:
    token = db.scalar(
        select(AuthToken).where(
            AuthToken.token_hash == hash_token(raw_token),
            AuthToken.purpose == purpose,
            AuthToken.used_at.is_(None),
        )
    )
    if token is None or _is_expired(token.expires_at):
        return None
    token.used_at = datetime.now(UTC)
    db.commit()
    db.refresh(token)
    return token
