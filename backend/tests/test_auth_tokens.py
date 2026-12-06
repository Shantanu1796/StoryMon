from datetime import UTC, datetime, timedelta

from app.models.auth_token import AuthToken
from app.models.user import User
from app.services.auth_tokens import PURPOSE_VERIFY, consume_token, issue_token


def make_user(db, email="maya@example.com"):
    user = User(name="Maya", email=email, password_hash="hash")
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def test_issue_token_stores_hash_and_revokes_previous(db_session):
    user = make_user(db_session)
    first = issue_token(db_session, user, PURPOSE_VERIFY)
    second = issue_token(db_session, user, PURPOSE_VERIFY)
    rows = db_session.query(AuthToken).filter_by(user_id=user.id).all()
    assert len(rows) == 2
    assert all(row.token_hash != first and row.token_hash != second for row in rows)
    assert consume_token(db_session, first, PURPOSE_VERIFY) is None
    assert consume_token(db_session, second, PURPOSE_VERIFY) is not None


def test_consume_token_is_single_use(db_session):
    user = make_user(db_session)
    token = issue_token(db_session, user, PURPOSE_VERIFY)
    assert consume_token(db_session, token, PURPOSE_VERIFY) is not None
    assert consume_token(db_session, token, PURPOSE_VERIFY) is None


def test_expired_token_is_rejected(db_session):
    user = make_user(db_session)
    token = issue_token(db_session, user, PURPOSE_VERIFY)
    row = db_session.query(AuthToken).filter_by(user_id=user.id).one()
    row.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db_session.commit()
    assert consume_token(db_session, token, PURPOSE_VERIFY) is None
