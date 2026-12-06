# Auth Email Verification & Password Reset Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Require email verification before login, send branded transactional email via Gmail SMTP, and add forgot/reset-password with session revocation.

**Architecture:** Extend the existing FastAPI/SQLAlchemy auth routes with an `auth_tokens` table and Alembic migrations. A small email service wraps Gmail SMTP. React gains three token-driven auth screens using lightweight path routing. On password reset, `users.token_version` increments and stale JWTs are rejected.

**Tech Stack:** FastAPI, SQLAlchemy 2, psycopg 3, Alembic, pytest, React 19, Vite, Gmail SMTP, Nginx/systemd.

**Spec:** `docs/superpowers/specs/2026-12-05-auth-email-verification-password-reset-design.md`

## Global Constraints

- Python `>=3.11`; backend runs with the existing `.venv` and `uvicorn`.
- Postgres 17 via Docker on the VPS; DB bound to `127.0.0.1:5432`.
- Production frontend origin: `https://storymon.tech`.
- Verification tokens: 24 hours. Reset tokens: 30 minutes. Both single-use.
- Store only SHA-256 token hashes; never log raw tokens or passwords.
- SMTP: `smtp.gmail.com:587`, STARTTLS. App password keeps its spaces.
- New users are unverified; existing users are backfilled verified.
- Remove the demo-login button from the production UI.
- No CAPTCHA or rate limiting in this iteration.
- Do not commit secrets. `creds.txt` is gitignored.
- Do not remove `SEED_DEMO_USER=false` on the production server.
- Do not run the `git commit` steps unless the user explicitly asks; they are listed for completeness.

---

## File Structure

**Backend**
- `backend/app/core/config.py` — add SMTP + frontend base URL settings.
- `backend/app/services/email.py` — sender interface, Gmail sender, templates.
- `backend/app/models/auth_token.py` — auth token table.
- `backend/app/models/user.py` — `email_verified`, `token_version`.
- `backend/app/models/__init__.py` — export `AuthToken`.
- `backend/app/core/security.py` — JWT `ver` claim.
- `backend/app/api/deps.py` — reject stale token versions.
- `backend/app/services/auth_tokens.py` — issue/consume hashed tokens.
- `backend/app/schemas/auth.py` — new request/response models.
- `backend/app/api/routes/auth.py` — signup/login/verify/resend/forgot/reset.
- `backend/app/main.py` — stop creating tables at startup.
- `backend/app/db/seed.py` — demo user is verified when seeding.
- `backend/migrations/` — Alembic environment and revisions.
- `backend/scripts/migrate.sh` — safe migrate with baseline stamping.
- `backend/tests/conftest.py`, `test_email.py`, `test_auth_tokens.py`, `test_security.py`, `test_auth_routes.py`.

**Frontend**
- `frontend/src/api/client.js` — preserve error `code`.
- `frontend/src/api/auth.js` — new auth requests.
- `frontend/src/context/AuthContext.jsx` — signup no longer logs in; verify does.
- `frontend/src/App.jsx` — path routing wrapper.
- `frontend/src/pages/Auth.jsx` — check-email state, resend, forgot link, no demo.
- `frontend/src/pages/VerifyEmail.jsx` — new.
- `frontend/src/pages/ForgotPassword.jsx` — new.
- `frontend/src/pages/ResetPassword.jsx` — new.
- `frontend/src/styles.css` — small status-panel styles.

**Deploy**
- `backend/.env.example` — document new variables.
- `scripts/deploy-backend.sh` — run migrations before restart.
- `/opt/storymon/backend/.env` — SMTP secrets and frontend URL.

---

### Task 1: Email service, settings, and test harness

**Files:**
- Create: `backend/app/services/__init__.py`
- Create: `backend/app/services/email.py`
- Create: `backend/tests/conftest.py`
- Create: `backend/tests/test_email.py`
- Modify: `backend/app/core/config.py`
- Modify: `backend/app/main.py`
- Modify: `backend/.env.example`

**Interfaces:**
- Produces: `EmailSender` protocol with `send(to, subject, text, html) -> None`.
- Produces: `get_email_sender() -> EmailSender` FastAPI dependency.
- Produces: `render_verification_email(name, link) -> tuple[str, str, str]`, `render_reset_email(name, link)`, `render_account_exists_email(name, login_url, reset_url)`.
- Produces: `send_verification_email(sender, to, name, token)`, `send_reset_email(sender, to, name, token)`, `send_account_exists_email(sender, to, name)`.
- Consumes: `settings.frontend_base_url`, `settings.smtp_*`.

- [ ] **Step 1: Extend settings**

In `backend/app/core/config.py`, add after `demo_user_password`:

```python
    frontend_base_url: str = "http://localhost:5173"
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from_email: str = ""
    smtp_from_name: str = "StoryMon"
```

- [ ] **Step 2: Write failing email template tests**

Create `backend/tests/test_email.py`:

```python
from app.services.email import (
    GmailSMTPSender,
    render_account_exists_email,
    render_reset_email,
    render_verification_email,
)

LINK = "https://storymon.test/verify-email?token=abc123"


def test_verification_email_contains_name_and_link():
    subject, text, html = render_verification_email("Maya", LINK)
    assert subject == "Confirm your StoryMon email"
    assert "Maya" in text
    assert LINK in text
    assert LINK in html
    assert "24 hours" in text


def test_reset_email_contains_link_and_expiry():
    subject, text, html = render_reset_email("Maya", "https://storymon.test/reset-password?token=xyz")
    assert subject == "Reset your StoryMon password"
    assert "30 minutes" in text
    assert "reset-password?token=xyz" in html


def test_account_exists_email_has_login_and_reset_links():
    subject, text, html = render_account_exists_email(
        "Maya",
        "https://storymon.test/",
        "https://storymon.test/forgot-password",
    )
    assert "already have" in subject.lower()
    assert "https://storymon.test/" in text
    assert "https://storymon.test/forgot-password" in html


def test_sender_builds_multipart_message():
    sender = GmailSMTPSender(
        host="smtp.gmail.com",
        port=587,
        user="test@example.com",
        password="secret",
        from_email="test@example.com",
        from_name="StoryMon",
    )
    message = sender.build_message("maya@example.com", "Hi", "plain", "<p>html</p>")
    assert message["To"] == "maya@example.com"
    assert message["Subject"] == "Hi"
    assert "StoryMon" in message["From"]
    assert message.is_multipart()
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `cd backend && .venv/bin/pytest tests/test_email.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.services'`.

- [ ] **Step 4: Create the email service**

Create `backend/app/services/__init__.py` (empty file).

Create `backend/app/services/email.py`:

```python
from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr
from html import escape
from typing import Protocol
from urllib.parse import quote

from app.core.config import settings


class EmailSender(Protocol):
    def send(self, to: str, subject: str, text: str, html: str) -> None: ...


class GmailSMTPSender:
    def __init__(
        self,
        host: str,
        port: int,
        user: str,
        password: str,
        from_email: str,
        from_name: str,
    ) -> None:
        self.host = host
        self.port = port
        self.user = user
        self.password = password
        self.from_email = from_email
        self.from_name = from_name

    def build_message(self, to: str, subject: str, text: str, html: str) -> EmailMessage:
        message = EmailMessage()
        message["From"] = formataddr((self.from_name, self.from_email))
        message["To"] = to
        message["Subject"] = subject
        message.set_content(text)
        message.add_alternative(html, subtype="html")
        return message

    def send(self, to: str, subject: str, text: str, html: str) -> None:
        message = self.build_message(to, subject, text, html)
        with smtplib.SMTP(self.host, self.port, timeout=10) as smtp:
            smtp.ehlo()
            smtp.starttls(context=ssl.create_default_context())
            smtp.ehlo()
            smtp.login(self.user, self.password)
            smtp.send_message(message)


def get_email_sender() -> EmailSender:
    if not settings.smtp_user or not settings.smtp_password:
        raise RuntimeError("SMTP_USER and SMTP_PASSWORD must be configured")
    return GmailSMTPSender(
        host=settings.smtp_host,
        port=settings.smtp_port,
        user=settings.smtp_user,
        password=settings.smtp_password,
        from_email=settings.smtp_from_email or settings.smtp_user,
        from_name=settings.smtp_from_name,
    )


def _layout(title: str, heading: str, body: str, cta_label: str, link: str, note: str) -> str:
    safe_heading = escape(heading)
    safe_note = escape(note)
    return f"""<!doctype html>
<html>
  <body style="margin:0;background:#f7f4ed;font-family:Arial,sans-serif;color:#12223f">
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
      <tr><td align="center" style="padding:32px 12px">
        <table role="presentation" width="100%" style="max-width:560px;background:#fffdf8;border:1px solid #e8e3d8;border-radius:18px">
          <tr><td style="padding:30px 32px">
            <div style="font-size:13px;font-weight:bold;letter-spacing:2px;color:#7767e8">STORYMON</div>
            <h1 style="font-size:26px;margin:14px 0 12px">{safe_heading}</h1>
            <div style="font-size:15px;line-height:1.6;color:#3f495a">{body}</div>
            <p style="margin:26px 0">
              <a href="{escape(link)}" style="background:#12223f;color:#ffffff;text-decoration:none;padding:13px 20px;border-radius:10px;font-weight:bold;display:inline-block">{escape(cta_label)}</a>
            </p>
            <p style="font-size:12px;line-height:1.5;color:#6d7480">{safe_note}</p>
            <p style="font-size:11px;color:#8a8f98;margin-top:24px">StoryMon · Your memories, made magical</p>
          </td></tr>
        </table>
      </td></tr>
    </table>
  </body>
</html>"""


def render_verification_email(name: str, link: str) -> tuple[str, str, str]:
    subject = "Confirm your StoryMon email"
    text = (
        f"Hi {name},\n\n"
        "Welcome to StoryMon. Confirm your email to activate your account:\n\n"
        f"{link}\n\n"
        "This link expires in 24 hours. If you did not sign up, ignore this email.\n"
    )
    html = _layout(
        subject,
        "Confirm your email",
        f"<p>Hi {escape(name)},</p><p>Welcome to StoryMon. Confirm your email to activate your account.</p>",
        "Confirm my email",
        link,
        "This link expires in 24 hours. If you did not sign up, ignore this email.",
    )
    return subject, text, html


def render_reset_email(name: str, link: str) -> tuple[str, str, str]:
    subject = "Reset your StoryMon password"
    text = (
        f"Hi {name},\n\n"
        "We received a request to reset your StoryMon password:\n\n"
        f"{link}\n\n"
        "This link expires in 30 minutes and can be used once. "
        "If you did not request this, you can ignore this email.\n"
    )
    html = _layout(
        subject,
        "Reset your password",
        f"<p>Hi {escape(name)},</p><p>We received a request to reset your StoryMon password.</p>",
        "Choose a new password",
        link,
        "This link expires in 30 minutes and can be used once. If you did not request this, ignore this email.",
    )
    return subject, text, html


def render_account_exists_email(name: str, login_url: str, reset_url: str) -> tuple[str, str, str]:
    subject = "You already have a StoryMon account"
    text = (
        f"Hi {name},\n\n"
        "Someone tried to create a StoryMon account with this email, but one already exists.\n\n"
        f"Log in: {login_url}\n"
        f"Forgot your password? {reset_url}\n\n"
        "If this was not you, you can ignore this email.\n"
    )
    html = _layout(
        subject,
        "Your account is already here",
        f"<p>Hi {escape(name)},</p><p>Someone tried to create a StoryMon account with this email, but one already exists.</p>",
        "Log in to StoryMon",
        login_url,
        f"Forgot your password? {reset_url}",
    )
    return subject, text, html


def send_verification_email(sender: EmailSender, to: str, name: str, token: str) -> None:
    link = f"{settings.frontend_base_url}/verify-email?token={quote(token)}"
    subject, text, html = render_verification_email(name, link)
    sender.send(to, subject, text, html)


def send_reset_email(sender: EmailSender, to: str, name: str, token: str) -> None:
    link = f"{settings.frontend_base_url}/reset-password?token={quote(token)}"
    subject, text, html = render_reset_email(name, link)
    sender.send(to, subject, text, html)


def send_account_exists_email(sender: EmailSender, to: str, name: str) -> None:
    login_url = f"{settings.frontend_base_url}/"
    reset_url = f"{settings.frontend_base_url}/forgot-password"
    subject, text, html = render_account_exists_email(name, login_url, reset_url)
    sender.send(to, subject, text, html)
```

- [ ] **Step 5: Create the test harness**

Create `backend/tests/conftest.py`:

```python
import os

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["SEED_DEMO_USER"] = "false"
os.environ["SMTP_USER"] = "test@example.com"
os.environ["SMTP_PASSWORD"] = "test-password"
os.environ["SMTP_FROM_EMAIL"] = "test@example.com"
os.environ["FRONTEND_BASE_URL"] = "https://storymon.test"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.services.email import get_email_sender


class FakeEmailSender:
    def __init__(self) -> None:
        self.messages: list[dict[str, str]] = []

    def send(self, to: str, subject: str, text: str, html: str) -> None:
        self.messages.append({"to": to, "subject": subject, "text": text, "html": html})


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with Session() as session:
        yield session
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture()
def fake_email() -> FakeEmailSender:
    return FakeEmailSender()


@pytest.fixture()
def client(db_session, fake_email):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_email_sender] = lambda: fake_email
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
```

- [ ] **Step 6: Stop creating tables at startup**

In `backend/app/main.py`, remove this line from `lifespan`:

```python
    Base.metadata.create_all(bind=engine)
```

Remove the now-unused `Base` and `engine` imports. Keep `seed_demo_user()`; it is skipped when `SEED_DEMO_USER=false`.

- [ ] **Step 7: Document env variables**

Add to `backend/.env.example`:

```dotenv
FRONTEND_BASE_URL=http://localhost:5173
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-address@gmail.com
SMTP_PASSWORD=your-google-app-password
SMTP_FROM_EMAIL=your-address@gmail.com
SMTP_FROM_NAME=StoryMon
```

- [ ] **Step 8: Run tests**

Run: `cd backend && .venv/bin/pytest tests/test_email.py -v`
Expected: 4 passed.

- [ ] **Step 9: Commit**

```bash
git add backend/app/core/config.py backend/app/services backend/tests/conftest.py backend/tests/test_email.py backend/app/main.py backend/.env.example
git commit -m "feat(api): add transactional email service and test harness"
```

---

### Task 2: Auth token persistence, user flags, and JWT versioning

**Files:**
- Create: `backend/app/models/auth_token.py`
- Create: `backend/app/services/auth_tokens.py`
- Create: `backend/tests/test_auth_tokens.py`
- Create: `backend/tests/test_security.py`
- Modify: `backend/app/models/user.py`
- Modify: `backend/app/models/__init__.py`
- Modify: `backend/app/core/security.py`
- Modify: `backend/app/api/deps.py`
- Modify: `backend/app/db/seed.py`

**Interfaces:**
- Produces: `PURPOSE_VERIFY = "verify_email"`, `PURPOSE_RESET = "reset_password"`.
- Produces: `issue_token(db, user, purpose) -> str`.
- Produces: `consume_token(db, raw_token, purpose) -> AuthToken | None`.
- Produces: `AccessToken(subject: str, version: int)`; `create_access_token(subject, token_version=0)`; `decode_access_token(token) -> AccessToken`.
- Consumes: `User` from Task 1 routes later.

- [ ] **Step 1: Write failing token tests**

Create `backend/tests/test_auth_tokens.py`:

```python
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
```

Create `backend/tests/test_security.py`:

```python
from app.core.security import create_access_token, decode_access_token


def test_access_token_round_trip_preserves_version():
    token = create_access_token("user-123", token_version=4)
    access = decode_access_token(token)
    assert access.subject == "user-123"
    assert access.version == 4
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && .venv/bin/pytest tests/test_auth_tokens.py tests/test_security.py -v`
Expected: FAIL with `ModuleNotFoundError` / `ImportError`.

- [ ] **Step 3: Update the user model**

In `backend/app/models/user.py`, import `Boolean, Integer, text` from `sqlalchemy` and add:

```python
    email_verified: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false")
    )
    token_version: Mapped[int] = mapped_column(
        Integer, default=0, server_default=text("0")
    )
```

- [ ] **Step 4: Create the auth token model**

Create `backend/app/models/auth_token.py`:

```python
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AuthToken(Base):
    __tablename__ = "auth_tokens"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    purpose: Mapped[str] = mapped_column(String(32), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )
```

Update `backend/app/models/__init__.py`:

```python
from app.models.auth_token import AuthToken
from app.models.story import Story
from app.models.user import User

__all__ = ["AuthToken", "Story", "User"]
```

- [ ] **Step 5: Create the token service**

Create `backend/app/services/auth_tokens.py`:

```python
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
```

- [ ] **Step 6: Add JWT token version**

Replace `backend/app/core/security.py` token functions with:

```python
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

from app.core.config import settings

password_hash = PasswordHash.recommended()


@dataclass(frozen=True)
class AccessToken:
    subject: str
    version: int


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    return password_hash.verify(password, hashed_password)


def create_access_token(subject: str, token_version: int = 0) -> str:
    expires_at = datetime.now(UTC) + timedelta(minutes=settings.access_token_expire_minutes)
    return jwt.encode(
        {"sub": subject, "ver": token_version, "exp": expires_at},
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )


def decode_access_token(token: str) -> AccessToken:
    payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    subject = payload.get("sub")
    if not subject:
        raise jwt.InvalidTokenError("Token subject is missing")
    return AccessToken(subject=str(subject), version=int(payload.get("ver", 0)))
```

- [ ] **Step 7: Reject stale token versions**

In `backend/app/api/deps.py`, replace the decode section with:

```python
    try:
        access = decode_access_token(credentials.credentials)
    except jwt.InvalidTokenError as error:
        raise unauthorized from error
    user = db.get(User, access.subject)
    if user is None or user.token_version != access.version:
        raise unauthorized
    return user
```

- [ ] **Step 8: Verify demo users when seeding**

In `backend/app/db/seed.py`, include `email_verified=True` in the new `User(...)` and set it when refreshing the existing demo user:

```python
            user.email_verified = True
```

and inside the `db.add(User(...))` block:

```python
                email_verified=True,
```

- [ ] **Step 9: Run tests**

Run: `cd backend && .venv/bin/pytest tests/test_auth_tokens.py tests/test_security.py -v`
Expected: 4 passed.

- [ ] **Step 10: Commit**

```bash
git add backend/app/models backend/app/services/auth_tokens.py backend/app/core/security.py backend/app/api/deps.py backend/app/db/seed.py backend/tests/test_auth_tokens.py backend/tests/test_security.py
git commit -m "feat(api): add auth tokens and JWT versioning"
```

---

### Task 3: Auth schemas and routes

**Files:**
- Modify: `backend/app/schemas/auth.py`
- Modify: `backend/app/api/routes/auth.py`
- Create: `backend/tests/test_auth_routes.py`

**Interfaces:**
- Consumes: `issue_token`, `consume_token`, `PURPOSE_VERIFY`, `PURPOSE_RESET` from Task 2.
- Consumes: `send_verification_email`, `send_reset_email`, `send_account_exists_email`, `EmailSender`, `get_email_sender` from Task 1.
- Produces endpoints listed in the spec.

- [ ] **Step 1: Write failing route tests**

Create `backend/tests/test_auth_routes.py`:

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && .venv/bin/pytest tests/test_auth_routes.py -v`
Expected: FAIL with 404/422 responses.

- [ ] **Step 3: Add schemas**

In `backend/app/schemas/auth.py`, add:

```python
class MessageResponse(BaseModel):
    status: str


class VerifyEmailRequest(BaseModel):
    token: str = Field(min_length=10, max_length=200)


class ResendVerificationRequest(BaseModel):
    email: EmailStr


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=10, max_length=200)
    new_password: str = Field(min_length=8, max_length=128)
```

- [ ] **Step 4: Rewrite auth routes**

Create `backend/app/api/routes/auth.py` with:

```python
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User
from app.schemas.auth import (
    AuthResponse,
    ForgotPasswordRequest,
    LoginRequest,
    MessageResponse,
    ResendVerificationRequest,
    ResetPasswordRequest,
    SignupRequest,
    VerifyEmailRequest,
)
from app.schemas.user import UserRead
from app.services.auth_tokens import (
    PURPOSE_RESET,
    PURPOSE_VERIFY,
    consume_token,
    issue_token,
)
from app.services.email import (
    EmailSender,
    get_email_sender,
    send_account_exists_email,
    send_reset_email,
    send_verification_email,
)

router = APIRouter()
EmailSenderDep = Annotated[EmailSender, Depends(get_email_sender)]

CHECK_EMAIL = MessageResponse(status="check_email")


def _invalid_token() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail={"code": "invalid_token", "message": "This link is invalid or has expired."},
    )


def _auth_response(user: User) -> AuthResponse:
    return AuthResponse(
        access_token=create_access_token(user.id, user.token_version),
        user=user,
    )


@router.post("/signup", response_model=MessageResponse, status_code=status.HTTP_202_ACCEPTED)
def signup(
    payload: SignupRequest,
    background_tasks: BackgroundTasks,
    db: DbSession,
    email_sender: EmailSenderDep,
) -> MessageResponse:
    email = payload.email.lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(
            name=payload.name.strip(),
            email=email,
            password_hash=hash_password(payload.password),
            email_verified=False,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        token = issue_token(db, user, PURPOSE_VERIFY)
        background_tasks.add_task(send_verification_email, email_sender, user.email, user.name, token)
    elif not user.email_verified:
        token = issue_token(db, user, PURPOSE_VERIFY)
        background_tasks.add_task(send_verification_email, email_sender, user.email, user.name, token)
    else:
        background_tasks.add_task(send_account_exists_email, email_sender, user.email, user.name)
    return CHECK_EMAIL


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: DbSession) -> AuthResponse:
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email or password is incorrect",
        )
    if not user.email_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "email_not_verified",
                "message": "Please verify your email before logging in.",
            },
        )
    return _auth_response(user)


@router.post("/verify-email", response_model=AuthResponse)
def verify_email(payload: VerifyEmailRequest, db: DbSession) -> AuthResponse:
    token = consume_token(db, payload.token, PURPOSE_VERIFY)
    if token is None:
        raise _invalid_token()
    user = db.get(User, token.user_id)
    if user is None:
        raise _invalid_token()
    user.email_verified = True
    db.commit()
    db.refresh(user)
    return _auth_response(user)


@router.post(
    "/resend-verification",
    response_model=MessageResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def resend_verification(
    payload: ResendVerificationRequest,
    background_tasks: BackgroundTasks,
    db: DbSession,
    email_sender: EmailSenderDep,
) -> MessageResponse:
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is not None and not user.email_verified:
        token = issue_token(db, user, PURPOSE_VERIFY)
        background_tasks.add_task(send_verification_email, email_sender, user.email, user.name, token)
    return CHECK_EMAIL


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def forgot_password(
    payload: ForgotPasswordRequest,
    background_tasks: BackgroundTasks,
    db: DbSession,
    email_sender: EmailSenderDep,
) -> MessageResponse:
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is not None:
        token = issue_token(db, user, PURPOSE_RESET)
        background_tasks.add_task(send_reset_email, email_sender, user.email, user.name, token)
    return CHECK_EMAIL


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(payload: ResetPasswordRequest, db: DbSession) -> MessageResponse:
    token = consume_token(db, payload.token, PURPOSE_RESET)
    if token is None:
        raise _invalid_token()
    user = db.get(User, token.user_id)
    if user is None:
        raise _invalid_token()
    user.password_hash = hash_password(payload.new_password)
    user.email_verified = True
    user.token_version += 1
    db.commit()
    return MessageResponse(status="password_reset")


@router.get("/me", response_model=UserRead)
def me(current_user: CurrentUser) -> User:
    return current_user
```

Remove the now-unused `AuthToken` import if lint flags it. Keep only `User`.

- [ ] **Step 5: Run route tests**

Run: `cd backend && .venv/bin/pytest tests/test_auth_routes.py -v`
Expected: all tests pass.

- [ ] **Step 6: Run the full backend suite and Ruff**

Run: `cd backend && .venv/bin/pytest -v && .venv/bin/ruff check app tests`
Expected: all tests pass, Ruff clean.

- [ ] **Step 7: Commit**

```bash
git add backend/app/schemas/auth.py backend/app/api/routes/auth.py backend/tests/test_auth_routes.py
git commit -m "feat(api): require email verification and add password reset"
```

---

### Task 4: Frontend API and auth context

**Files:**
- Modify: `frontend/src/api/client.js`
- Modify: `frontend/src/api/auth.js`
- Modify: `frontend/src/context/AuthContext.jsx`

**Interfaces:**
- Produces: `ApiError.code: string | null`.
- Produces: `signup(details)`, `login(credentials)`, `getMe(token)`, `verifyEmail(token)`, `resendVerification(email)`, `forgotPassword(email)`, `resetPassword(token, newPassword)`.
- Produces: context `verifyEmail(token)` which stores the returned session.

- [ ] **Step 1: Preserve error codes in the client**

Replace the error handling block in `frontend/src/api/client.js`:

```js
export class ApiError extends Error {
  constructor(message, status, code = null) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
  }
}
```

Replace the response error block with:

```js
  if (!response.ok) {
    const detail = data?.detail
    if (detail && typeof detail === 'object' && !Array.isArray(detail)) {
      throw new ApiError(
        detail.message || 'The server could not complete this request.',
        response.status,
        detail.code || null,
      )
    }
    const message = Array.isArray(detail)
      ? detail.map((item) => item.msg).join(', ')
      : detail
    throw new ApiError(
      message || 'The server could not complete this request.',
      response.status,
    )
  }
```

- [ ] **Step 2: Add auth API calls**

Replace `frontend/src/api/auth.js` with:

```js
import { apiRequest } from './client'

export const signup = (details) => apiRequest('/auth/signup', { method: 'POST', body: details })
export const login = (credentials) => apiRequest('/auth/login', { method: 'POST', body: credentials })
export const getMe = (token) => apiRequest('/auth/me', { token })
export const verifyEmail = (token) => apiRequest('/auth/verify-email', { method: 'POST', body: { token } })
export const resendVerification = (email) => apiRequest('/auth/resend-verification', { method: 'POST', body: { email } })
export const forgotPassword = (email) => apiRequest('/auth/forgot-password', { method: 'POST', body: { email } })
export const resetPassword = (token, newPassword) => apiRequest('/auth/reset-password', { method: 'POST', body: { token, new_password: newPassword } })
```

- [ ] **Step 3: Update the auth context**

In `frontend/src/context/AuthContext.jsx`, import `verifyEmail as verifyEmailRequest` and change the context value:

```js
import { getMe, login as loginRequest, signup as signupRequest, verifyEmail as verifyEmailRequest } from '../api/auth'
```

```js
  const value = useMemo(() => ({
    token,
    user,
    loading,
    login: async (credentials) => acceptSession(await loginRequest(credentials)),
    signup: async (details) => signupRequest(details),
    verifyEmail: async (tokenValue) => {
      acceptSession(await verifyEmailRequest(tokenValue))
    },
    logout: () => {
      window.localStorage.removeItem(TOKEN_KEY)
      setToken(null)
      setUser(null)
    },
  }), [token, user, loading])
```

- [ ] **Step 4: Build the frontend**

Run: `cd frontend && npm run build`
Expected: build succeeds (the Auth page still works, but signup no longer logs in until Task 5 updates its UX).

- [ ] **Step 5: Commit**

```bash
git add frontend/src/api/client.js frontend/src/api/auth.js frontend/src/context/AuthContext.jsx
git commit -m "feat(web): add verification and password-reset API calls"
```

---

### Task 5: Auth page check-email flow and routing shell

**Files:**
- Modify: `frontend/src/pages/Auth.jsx`
- Modify: `frontend/src/App.jsx`

**Interfaces:**
- Consumes: context `signup`, `login`, `verifyEmail` from Task 4.
- Consumes: `resendVerification` from Task 4.
- Produces: path wrapper that renders `/verify-email`, `/forgot-password`, `/reset-password` before the authenticated shell.

- [ ] **Step 1: Update the Auth page**

Replace the top of `frontend/src/pages/Auth.jsx` through the `submit` function with:

```jsx
import { ArrowRight, Eye, EyeOff, Image, KeyRound, MailCheck, ShieldCheck, Sparkles } from 'lucide-react'
import { useState } from 'react'
import { AgentOrb } from '../components/AgentOrb'
import { Logo } from '../components/Logo'
import { resendVerification } from '../api/auth'
import { useAuth } from '../context/AuthContext'

export function AuthPage() {
  const { login, signup } = useAuth()
  const [mode, setMode] = useState('login')
  const [form, setForm] = useState({ name: '', email: '', password: '', confirmPassword: '' })
  const [showPassword, setShowPassword] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [checkEmail, setCheckEmail] = useState('')
  const [resending, setResending] = useState(false)

  const update = (event) => setForm((current) => ({ ...current, [event.target.name]: event.target.value }))
  const changeMode = (nextMode) => {
    setMode(nextMode)
    setError('')
    setNotice('')
    setCheckEmail('')
  }

  const resend = async () => {
    setResending(true)
    setError('')
    try {
      await resendVerification(checkEmail)
      setNotice('A fresh verification link is on its way.')
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setResending(false)
    }
  }

  const submit = async (event) => {
    event.preventDefault()
    setError('')
    setNotice('')
    if (mode === 'signup' && form.password !== form.confirmPassword) {
      setError('Passwords do not match.')
      return
    }
    setSubmitting(true)
    try {
      if (mode === 'signup') {
        await signup({ name: form.name, email: form.email, password: form.password })
        setCheckEmail(form.email)
      } else {
        await login({ email: form.email, password: form.password })
      }
    } catch (requestError) {
      if (requestError.code === 'email_not_verified') {
        setCheckEmail(form.email)
        setError(requestError.message)
      } else {
        setError(requestError.message)
      }
    } finally {
      setSubmitting(false)
    }
  }
```

Then, inside `auth-panel-inner`, after the intro paragraph, add the check-email panel before the tabs:

```jsx
          {checkEmail ? (
            <div className="auth-status" role="status">
              <MailCheck size={30} />
              <h3>Check your inbox</h3>
              <p>We sent a link to <strong>{checkEmail}</strong>. Confirm it to activate your account.</p>
              {notice ? <div className="form-notice">{notice}</div> : null}
              {error ? <div className="form-error" role="alert">{error}</div> : null}
              <button type="button" className="primary-button auth-submit" onClick={resend} disabled={resending}>
                {resending ? 'Sending…' : 'Resend verification email'}
              </button>
              <button type="button" className="back-button" onClick={() => changeMode('login')}>
                Back to log in
              </button>
            </div>
          ) : (
            <>
```

Close the fragment after the existing form/demo area:

```jsx
            </>
          )}
```

In the signup branch, add the confirmation field after the password field:

```jsx
            {mode === 'signup' ? <label><span>Confirm password</span><input name="confirmPassword" type={showPassword ? 'text' : 'password'} value={form.confirmPassword} onChange={update} autoComplete="new-password" minLength="8" required placeholder="Repeat your password" /></label> : null}
```

Add the forgot-password link after the form:

```jsx
          {mode === 'login' && !checkEmail ? <a className="auth-inline-link" href="/forgot-password">Forgot your password?</a> : null}
```

Remove the entire demo-login block:

```jsx
          {mode === 'login' ? <button type="button" className="demo-login" ...>...</button> : null}
```

- [ ] **Step 2: Add the routing shell**

In `frontend/src/App.jsx`, rename the default export and add imports:

```jsx
import { ForgotPassword } from './pages/ForgotPassword'
import { ResetPassword } from './pages/ResetPassword'
import { VerifyEmail } from './pages/VerifyEmail'

function AppShell() {
```

Change the final `export default function App() {` to `function AppShell() {` (or rename the existing declaration), and at the end of the file add:

```jsx
function normalizePath(pathname) {
  const trimmed = pathname.replace(/\/+$/, '')
  return trimmed || '/'
}

export default function Root() {
  const path = normalizePath(window.location.pathname)
  if (path === '/verify-email') return <VerifyEmail />
  if (path === '/forgot-password') return <ForgotPassword />
  if (path === '/reset-password') return <ResetPassword />
  return <AppShell />
}
```

- [ ] **Step 3: Build**

Run: `cd frontend && npm run build`
Expected: FAIL until Task 6 creates the three page modules.

- [ ] **Step 4: Commit**

```bash
git add frontend/src/pages/Auth.jsx frontend/src/App.jsx
git commit -m "feat(web): add check-email signup flow and auth routes"
```

---

### Task 6: Verification, forgot-password, and reset-password pages

**Files:**
- Create: `frontend/src/pages/VerifyEmail.jsx`
- Create: `frontend/src/pages/ForgotPassword.jsx`
- Create: `frontend/src/pages/ResetPassword.jsx`
- Modify: `frontend/src/styles.css`

**Interfaces:**
- Consumes: `useAuth().verifyEmail`, `forgotPassword`, `resetPassword` from Task 4.
- Consumes: `ApiError.code` from Task 4.

- [ ] **Step 1: Create the verify-email page**

Create `frontend/src/pages/VerifyEmail.jsx`:

```jsx
import { CheckCircle2, LoaderCircle, MailWarning } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useAuth } from '../context/AuthContext'

export function VerifyEmail() {
  const { verifyEmail } = useAuth()
  const [state, setState] = useState('loading')
  const [message, setMessage] = useState('Confirming your email…')

  useEffect(() => {
    const token = new URLSearchParams(window.location.search).get('token')
    if (!token) {
      setState('error')
      setMessage('This verification link is missing its token.')
      return
    }
    verifyEmail(token)
      .then(() => {
        setState('success')
        setMessage('Your email is confirmed. Opening your bookshelf…')
        window.setTimeout(() => window.location.assign('/'), 900)
      })
      .catch((error) => {
        setState('error')
        setMessage(error.message)
      })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  return (
    <main className="auth-page">
      <section className="auth-panel auth-panel-solo">
        <div className="auth-panel-inner auth-status">
          {state === 'loading' ? <LoaderCircle className="spin" size={34} /> : null}
          {state === 'success' ? <CheckCircle2 size={34} /> : null}
          {state === 'error' ? <MailWarning size={34} /> : null}
          <h2>{state === 'success' ? 'Email confirmed' : state === 'error' ? 'Link not valid' : 'One moment'}</h2>
          <p>{message}</p>
          {state === 'error' ? <a className="primary-button auth-submit" href="/">Back to log in</a> : null}
        </div>
      </section>
    </main>
  )
}
```

- [ ] **Step 2: Create the forgot-password page**

Create `frontend/src/pages/ForgotPassword.jsx`:

```jsx
import { ArrowLeft, MailCheck } from 'lucide-react'
import { useState } from 'react'
import { forgotPassword } from '../api/auth'

export function ForgotPassword() {
  const [email, setEmail] = useState('')
  const [sent, setSent] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')

  const submit = async (event) => {
    event.preventDefault()
    setError('')
    setSubmitting(true)
    try {
      await forgotPassword(email)
      setSent(true)
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <main className="auth-page">
      <section className="auth-panel auth-panel-solo">
        <div className="auth-panel-inner">
          <span className="auth-kicker">PASSWORD HELP</span>
          {sent ? (
            <div className="auth-status" role="status">
              <MailCheck size={32} />
              <h2>Check your inbox</h2>
              <p>If an account exists for <strong>{email}</strong>, a reset link is on its way. It expires in 30 minutes.</p>
              <a className="primary-button auth-submit" href="/">Back to log in</a>
            </div>
          ) : (
            <>
              <h2>Reset your password.</h2>
              <p>Enter the email you signed up with and we’ll send a secure link.</p>
              <form className="auth-form" onSubmit={submit}>
                <label><span>Email address</span><input type="email" value={email} onChange={(event) => setEmail(event.target.value)} autoComplete="email" required placeholder="you@example.com" /></label>
                {error ? <div className="form-error" role="alert">{error}</div> : null}
                <button className="primary-button auth-submit" disabled={submitting}>{submitting ? 'Sending…' : 'Send reset link'}</button>
              </form>
              <a className="auth-inline-link" href="/"><ArrowLeft size={14} /> Back to log in</a>
            </>
          )}
        </div>
      </section>
    </main>
  )
}
```

- [ ] **Step 3: Create the reset-password page**

Create `frontend/src/pages/ResetPassword.jsx`:

```jsx
import { CheckCircle2, Eye, EyeOff, KeyRound } from 'lucide-react'
import { useState } from 'react'
import { resetPassword } from '../api/auth'

export function ResetPassword() {
  const token = new URLSearchParams(window.location.search).get('token') || ''
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [state, setState] = useState(token ? 'form' : 'invalid')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const submit = async (event) => {
    event.preventDefault()
    setError('')
    if (password !== confirmPassword) {
      setError('Passwords do not match.')
      return
    }
    setSubmitting(true)
    try {
      await resetPassword(token, password)
      setState('success')
    } catch (requestError) {
      setError(requestError.message)
      if (requestError.code === 'invalid_token') setState('invalid')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <main className="auth-page">
      <section className="auth-panel auth-panel-solo">
        <div className="auth-panel-inner">
          <span className="auth-kicker">NEW PASSWORD</span>
          {state === 'success' ? (
            <div className="auth-status" role="status">
              <CheckCircle2 size={32} />
              <h2>Password updated</h2>
              <p>Your password was changed and other sessions were signed out.</p>
              <a className="primary-button auth-submit" href="/">Log in with your new password</a>
            </div>
          ) : state === 'invalid' ? (
            <div className="auth-status" role="alert">
              <KeyRound size={32} />
              <h2>This link has expired</h2>
              <p>Reset links work once and last 30 minutes. Request a fresh one.</p>
              <a className="primary-button auth-submit" href="/forgot-password">Request a new link</a>
            </div>
          ) : (
            <>
              <h2>Choose a new password.</h2>
              <p>Use at least 8 characters. This will sign out other devices.</p>
              <form className="auth-form" onSubmit={submit}>
                <label><span>New password</span><div className="password-field"><input type={showPassword ? 'text' : 'password'} value={password} onChange={(event) => setPassword(event.target.value)} autoComplete="new-password" minLength="8" required placeholder="At least 8 characters" /><button type="button" onClick={() => setShowPassword((visible) => !visible)} aria-label={showPassword ? 'Hide password' : 'Show password'}>{showPassword ? <EyeOff size={18} /> : <Eye size={18} />}</button></div></label>
                <label><span>Confirm new password</span><input type={showPassword ? 'text' : 'password'} value={confirmPassword} onChange={(event) => setConfirmPassword(event.target.value)} autoComplete="new-password" minLength="8" required placeholder="Repeat your password" /></label>
                {error ? <div className="form-error" role="alert">{error}</div> : null}
                <button className="primary-button auth-submit" disabled={submitting}>{submitting ? 'Updating…' : 'Set new password'}</button>
              </form>
            </>
          )}
        </div>
      </section>
    </main>
  )
}
```

- [ ] **Step 4: Add the styles**

Append to `frontend/src/styles.css`:

```css
.auth-panel-solo{min-height:100vh;grid-column:1/-1}
.auth-status{display:grid;justify-items:start;gap:12px}
.auth-status svg{color:var(--purple)}
.auth-status h2{margin:0}
.auth-status h3{font:700 24px 'Fraunces',serif;margin:0}
.auth-status p{margin:0;color:var(--muted);line-height:1.6}
.auth-status .primary-button{justify-self:stretch;text-align:center}
.form-notice{padding:10px 12px;border:1px solid #8dd7c0;border-radius:10px;background:#f0fbf6;color:#23674f;font-size:12px}
.auth-inline-link{display:inline-flex;align-items:center;gap:5px;margin-top:16px;color:var(--purple);font-size:12px;font-weight:700;text-decoration:none}
.auth-inline-link:hover{text-decoration:underline}
.spin{animation:spin 1s linear infinite}
```

- [ ] **Step 5: Build the frontend**

Run: `cd frontend && npm run build`
Expected: build succeeds.

- [ ] **Step 6: Commit**

```bash
git add frontend/src/pages/VerifyEmail.jsx frontend/src/pages/ForgotPassword.jsx frontend/src/pages/ResetPassword.jsx frontend/src/styles.css frontend/src/App.jsx frontend/src/pages/Auth.jsx
git commit -m "feat(web): add email verification and password reset screens"
```

---

### Task 7: Alembic migrations

**Files:**
- Modify: `backend/pyproject.toml`
- Create: `backend/alembic.ini`
- Create: `backend/migrations/env.py`
- Create: `backend/migrations/script.py.mako`
- Create: `backend/migrations/versions/0001_baseline.py`
- Create: `backend/migrations/versions/0002_auth_email.py`
- Create: `backend/scripts/migrate.sh`

**Interfaces:**
- Produces: `alembic upgrade head` creates or upgrades the schema.
- Produces: `backend/scripts/migrate.sh` stamps an existing pre-Alembic database before upgrading.

- [ ] **Step 1: Add Alembic**

Add to `backend/pyproject.toml` dependencies:

```toml
  "alembic>=1.14.0",
```

- [ ] **Step 2: Create `alembic.ini`**

Create `backend/alembic.ini`:

```ini
[alembic]
script_location = migrations
prepend_sys_path = .
version_path_separator = os

[loggers]
keys = root,sqlalchemy,alembic

[handlers]
keys = console

[formatters]
keys = generic

[logger_root]
level = WARN
handlers = console
qualname =

[logger_sqlalchemy]
level = WARN
handlers =
qualname = sqlalchemy.engine

[logger_alembic]
level = INFO
handlers =
qualname = alembic

[handler_console]
class = StreamHandler
args = (sys.stderr,)
level = NOTSET
formatter = generic

[formatter_generic]
format = %(levelname)-5.5s [%(name)s] %(message)s
datefmt = %H:%M:%S
```

- [ ] **Step 3: Create the Alembic environment**

Create `backend/migrations/env.py`:

```python
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.core.config import settings
from app.db.base import Base
from app.models import AuthToken, Story, User  # noqa: F401

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

config.set_main_option("sqlalchemy.url", settings.database_url.replace("%", "%%"))
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
```

Create `backend/migrations/script.py.mako`:

```mako
"""${message}

Revision ID: ${up_revision}
Revises: ${down_revision | comma,n}
Create Date: ${create_date}
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
${imports if imports else ""}

revision: str = ${repr(up_revision)}
down_revision: Union[str, None] = ${repr(down_revision)}
branch_labels: Union[str, Sequence[str], None] = ${repr(branch_labels)}
depends_on: Union[str, Sequence[str], None] = ${repr(depends_on)}


def upgrade() -> None:
    ${upgrades if upgrades else "pass"}


def downgrade() -> None:
    ${downgrades if downgrades else "pass"}
```

- [ ] **Step 4: Create the baseline migration**

Create `backend/migrations/versions/0001_baseline.py`:

```python
"""Baseline users and stories schema.

Revision ID: 0001_baseline
Revises:
Create Date: 2026-12-05
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001_baseline"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "stories",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("owner_id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("child", sa.String(length=100), nullable=False),
        sa.Column("theme", sa.String(length=50), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("cover", sa.String(length=30), nullable=False),
        sa.Column("answers", sa.JSON(), nullable=False),
        sa.Column("content", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_stories_owner_id", "stories", ["owner_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_stories_owner_id", table_name="stories")
    op.drop_table("stories")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
```

- [ ] **Step 5: Create the auth migration**

Create `backend/migrations/versions/0002_auth_email.py`:

```python
"""Add email verification and auth tokens.

Revision ID: 0002_auth_email
Revises: 0001_baseline
Create Date: 2026-12-05
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_auth_email"
down_revision: Union[str, None] = "0001_baseline"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("email_verified", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.add_column(
        "users",
        sa.Column("token_version", sa.Integer(), nullable=False, server_default=sa.text("0")),
    )
    op.execute("UPDATE users SET email_verified = true")

    op.create_table(
        "auth_tokens",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("purpose", sa.String(length=32), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_auth_tokens_user_id", "auth_tokens", ["user_id"], unique=False)
    op.create_index("ix_auth_tokens_purpose", "auth_tokens", ["purpose"], unique=False)
    op.create_index("ix_auth_tokens_token_hash", "auth_tokens", ["token_hash"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_auth_tokens_token_hash", table_name="auth_tokens")
    op.drop_index("ix_auth_tokens_purpose", table_name="auth_tokens")
    op.drop_index("ix_auth_tokens_user_id", table_name="auth_tokens")
    op.drop_table("auth_tokens")
    op.drop_column("users", "token_version")
    op.drop_column("users", "email_verified")
```

- [ ] **Step 6: Add the safe migration script**

Create `backend/scripts/migrate.sh`:

```sh
#!/bin/sh
set -eu

cd "$(dirname "$0")/.."

CURRENT="$(.venv/bin/alembic current 2>/dev/null || true)"
if [ -z "$CURRENT" ]; then
  HAS_TABLES="$(
    .venv/bin/python -c "from sqlalchemy import inspect; from app.db.session import engine; print('yes' if inspect(engine).has_table('users') else 'no')"
  )"
  if [ "$HAS_TABLES" = "yes" ]; then
    echo "Existing database found; stamping baseline revision."
    .venv/bin/alembic stamp 0001_baseline
  fi
fi

.venv/bin/alembic upgrade head
```

Make it executable: `chmod +x backend/scripts/migrate.sh`.

- [ ] **Step 7: Verify migrations on a fresh SQLite database**

Run from `backend/`:

```bash
DATABASE_URL=sqlite:////tmp/storymon-migrate-test.db .venv/bin/alembic upgrade head
DATABASE_URL=sqlite:////tmp/storymon-migrate-test.db .venv/bin/alembic current
rm -f /tmp/storymon-migrate-test.db
```

Expected: `current` prints `0002_auth_email (head)`.

- [ ] **Step 8: Run the full backend suite**

Run: `cd backend && .venv/bin/pytest -v`
Expected: all tests pass.

- [ ] **Step 9: Commit**

```bash
git add backend/pyproject.toml backend/alembic.ini backend/migrations backend/scripts/migrate.sh
git commit -m "feat(db): add Alembic migrations for auth"
```

---

### Task 8: Deploy backend, migrations, and frontend

**Files:**
- Modify: `scripts/deploy-backend.sh`
- Modify: `/opt/storymon/backend/.env` on the VPS
- Modify: `creds.txt` (gitignored)

**Interfaces:**
- Consumes: `backend/scripts/migrate.sh` from Task 7.
- Produces: production auth endpoints and screens.

- [ ] **Step 1: Update the deploy script**

In `scripts/deploy-backend.sh`, after the `docker compose up -d` block and before `systemctl daemon-reload`, add:

```sh
  su -s /bin/bash storymon -c ${APP_DIR}/backend/scripts/migrate.sh
```

- [ ] **Step 2: Add SMTP settings to the server**

Append to `/opt/storymon/backend/.env`. Read the app password from `creds.txt` (`SMTP_APP_PASSWORD`, stored with its spaces) and wrap it in single quotes:

```dotenv
FRONTEND_BASE_URL=https://storymon.tech
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=shantanuseth321@gmail.com
SMTP_PASSWORD='<SMTP_APP_PASSWORD from creds.txt>'
SMTP_FROM_EMAIL=shantanuseth321@gmail.com
SMTP_FROM_NAME=StoryMon
```

Then: `chown storymon:storymon /opt/storymon/backend/.env && chmod 600 /opt/storymon/backend/.env`.

Add `SMTP_USER`, `SMTP_FROM_EMAIL`, and `SMTP_APP_PASSWORD` under a new `SMTP` section in `creds.txt`.

- [ ] **Step 3: Deploy**

Run: `SERVER_HOST=200.97.178.9 ./scripts/deploy.sh`
Expected: migrations apply, API healthy, frontend builds, Nginx reloads.

- [ ] **Step 4: Verify health and routes**

```bash
curl -fsS https://storymon.tech/api/v1/health
curl -s -o /dev/null -w '%{http_code}\n' https://storymon.tech/
curl -s -o /dev/null -w '%{http_code}\n' https://storymon.tech/forgot-password
curl -s -o /dev/null -w '%{http_code}\n' https://storymon.tech/reset-password?token=bad
```

Expected: health `ok`, all pages `200` (SPA fallback).

- [ ] **Step 5: Confirm the admin account still works**

The admin account was created before `email_verified` existed; the migration backfills it to `true`. Log in with the credentials in `creds.txt` or confirm via:

```bash
curl -s -o /dev/null -w '%{http_code}\n' -X POST https://storymon.tech/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"admin@storymon.tech","password":"<password from creds.txt>"}'
```

Expected: `200`.

- [ ] **Step 6: Commit**

```bash
git add scripts/deploy-backend.sh
git commit -m "chore(deploy): run auth migrations during backend deploy"
```

---

### Task 9: Production E2E verification

**Files:** none

- [ ] **Step 1: Verification email E2E**

Sign up with a real test mailbox (Gmail plus-addressing works):

```bash
curl -s -X POST https://storymon.tech/api/v1/auth/signup \
  -H 'Content-Type: application/json' \
  -d '{"name":"StoryMon Test","email":"shantanuseth321+storymontest@gmail.com","password":"test-password-123"}'
```

Expected: `{"status":"check_email"}` and an email arrives. Open the link; it should land on `/verify-email`, confirm, and open the app logged in.

- [ ] **Step 2: Blocked login E2E**

Before clicking the link, log in with that account. Expected: `403` with `email_not_verified`, and the UI offers resend.

- [ ] **Step 3: Reset E2E**

Use “Forgot your password?” with the test account. Open the email link, set a new password, and confirm:
- The success screen appears.
- The old session is signed out (open the app in another tab and refresh).
- The new password logs in; the old password does not.

- [ ] **Step 4: Token reuse E2E**

Open the same reset link again. Expected: “This link has expired” screen.

- [ ] **Step 5: Record the result**

If all pass, mark the feature complete. If any fail, return to the failing task, add a regression test, and fix before redeploying.

---

## Self-Review Notes

- Spec coverage: verification gate, Gmail SMTP, resend, forgot/reset, session revocation, existing-user backfill, migrations, tests, deployment, E2E are all mapped to tasks.
- No placeholder code steps; every file change includes the code to write.
- Type consistency: `AccessToken(subject, version)` is used by `deps.py`; `issue_token`/`consume_token` signatures match route calls; frontend `resetPassword(token, newPassword)` sends `new_password`.
- Deliberate choices: error `code` travels inside `detail` to preserve FastAPI’s error shape; the frontend client unwraps it into `ApiError.code`.
