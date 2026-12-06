# StoryMon Auth: Email Verification & Password Reset

- **Date:** 2026-12-05
- **Status:** Approved design (pending written-spec review)
- **Scope:** Backend auth, transactional email, and frontend auth screens

## Problem

Signup currently logs a user in immediately. There is no email verification, no password reset, and no way to invalidate sessions after a credential change. The public site needs a production-ready account flow.

## Goals

1. Require users to verify their email address before they can log in.
2. Send branded transactional email through Gmail SMTP from `shantanuseth321@gmail.com`.
3. Provide forgot-password and reset-password flows with expiring, single-use tokens.
4. Revoke all existing sessions when a password is reset.
5. Move schema changes to Alembic migrations instead of startup `create_all`.

## Non-goals

- CAPTCHA or rate limiting on public auth endpoints (explicitly deferred).
- Migrating to a transactional email provider or authenticating `storymon.tech` for mail.
- Social/OAuth login, MFA, email-change flow.
- A frontend test framework (backend tests plus manual E2E only).

## Decisions

| Decision | Choice |
| --- | --- |
| Implementation approach | Extend the existing FastAPI/React code (Approach A) |
| Verification requirement | Required before login |
| Email transport | Gmail SMTP with a Google App Password |
| Session revocation on reset | Yes, via a JWT token version |
| Abuse protection | None for now |

## Architecture

### Backend components

- `app/models/auth_token.py` — persistence for verification and reset tokens.
- `app/services/email.py` — `EmailSender` interface, `GmailSMTPSender`, and message templates.
- `app/services/auth_tokens.py` — issue, hash, validate, consume, and revoke tokens.
- `app/api/routes/auth.py` — extended signup/login plus new verification and reset endpoints.
- `app/core/config.py` — SMTP and frontend base URL settings.
- `backend/migrations/` — Alembic environment and revisions.

### Frontend components

- `src/pages/Auth.jsx` — login/signup with “check your inbox”, forgot-password link, unverified-email handling.
- `src/pages/VerifyEmail.jsx` — consumes a token on load and auto-logs in.
- `src/pages/ForgotPassword.jsx` — requests a reset link.
- `src/pages/ResetPassword.jsx` — sets a new password from a token.
- `src/api/auth.js` and `src/api/client.js` — new auth calls and a structured error that preserves `code`.
- Lightweight path routing in `src/App.jsx` for `/verify-email`, `/forgot-password`, and `/reset-password`.

## Data Model

### `users` additions

| Column | Type | Notes |
| --- | --- | --- |
| `email_verified` | boolean, not null, default `false` | Existing rows backfilled to `true` |
| `token_version` | integer, not null, default `0` | Included in JWTs; incremented on reset |

### `auth_tokens`

| Column | Type | Notes |
| --- | --- | --- |
| `id` | string(36) PK | UUID |
| `user_id` | string(36) FK → `users.id` | `ON DELETE CASCADE` |
| `purpose` | string(32) | `verify_email` or `reset_password` |
| `token_hash` | string(64) | SHA-256 hex, unique, indexed |
| `expires_at` | timestamptz | 24h verify, 30m reset |
| `used_at` | timestamptz, nullable | Set when consumed |
| `created_at` | timestamptz | Server default |

### Token lifecycle

- Generate with `secrets.token_urlsafe(32)`.
- Email the raw token; store only `sha256(token).hexdigest()`.
- Issuing a token deletes or invalidates prior unused tokens of the same purpose for that user.
- Consuming checks `used_at IS NULL` and `expires_at > now`, then sets `used_at`.
- Expired, used, or unknown tokens return a generic invalid-token error.

## JWT Changes

- `create_access_token` includes `ver` = current `users.token_version`.
- `get_current_user` compares the `ver` claim with the stored value and rejects stale tokens with `401`.
- Access-token lifetime stays at `ACCESS_TOKEN_EXPIRE_MINUTES` (1440 minutes).

## API Contracts

All responses use the existing `{ "detail": ... }` error shape, extended with an optional machine-readable `code`.

### `POST /api/v1/auth/signup`

Request: `{ "name": string, "email": EmailStr, "password": string (8..128) }`

Behavior:
- New email: create an unverified user, issue a verification token, email the link.
- Existing unverified email: reissue a verification token and email it.
- Existing verified email: email an “account already exists” message.
- Always return `202` with `{ "status": "check_email" }` to avoid account enumeration.

### `POST /api/v1/auth/login`

Request: `{ "email": EmailStr, "password": string }`

Responses:
- `200` `AuthResponse` when credentials are valid and the email is verified.
- `401 { "detail": "Email or password is incorrect" }` for bad credentials.
- `403 { "detail": "...", "code": "email_not_verified" }` when the password is correct but the email is unverified.

### `POST /api/v1/auth/verify-email`

Request: `{ "token": string }`

Responses:
- `200` `AuthResponse` — marks the user verified and auto-logs in.
- `400 { "code": "invalid_token" }` for expired, used, or unknown tokens.

### `POST /api/v1/auth/resend-verification`

Request: `{ "email": EmailStr }`

Behavior: reissues and sends a verification link if an unverified account exists. Always `202 { "status": "check_email" }`.

### `POST /api/v1/auth/forgot-password`

Request: `{ "email": EmailStr }`

Behavior: sends a reset link if the account exists. Always `202 { "status": "check_email" }`.

### `POST /api/v1/auth/reset-password`

Request: `{ "token": string, "new_password": string (8..128) }`

Behavior:
- Consume the reset token, update the password hash, set `email_verified = true`, increment `token_version`, and invalidate the token.
- `200 { "status": "password_reset" }`.
- `400 { "code": "invalid_token" }` for expired, used, or unknown tokens.

### `GET /api/v1/auth/me`

Unchanged response, now also rejects stale `ver` claims.

## Email

### Transport

- `smtp.gmail.com:587`, STARTTLS, 10-second timeout.
- From: `SMTP_FROM_EMAIL` (default `shantanuseth321@gmail.com`), display name `SMTP_FROM_NAME` (default `StoryMon`).
- Credentials: `SMTP_USER`, `SMTP_PASSWORD` (Google App Password; 2FA required on the Google account).
- Sending runs in a FastAPI background task; failures are logged without tokens or passwords.

### Configuration

```dotenv
FRONTEND_BASE_URL=https://storymon.tech
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=shantanuseth321@gmail.com
SMTP_PASSWORD=<google-app-password>
SMTP_FROM_EMAIL=shantanuseth321@gmail.com
SMTP_FROM_NAME=StoryMon
```

### Templates

Every email has an HTML and a plain-text variant with the StoryMon look.

1. **Verify email** — subject “Confirm your StoryMon email”; 24-hour link to `/verify-email?token=…`; “ignore if you didn’t sign up”.
2. **Reset password** — subject “Reset your StoryMon password”; 30-minute link to `/reset-password?token=…`; “ignore if you didn’t request this”.
3. **Account exists** — subject “You already have a StoryMon account”; links to login and password reset.

### Gmail limits

The free Gmail account allows roughly 500 recipients per day and may show Gmail branding. The sender module is isolated so a transactional provider can replace it without changing callers. `storymon.tech` mail is unrelated here because the From domain is `gmail.com`; its current `SPF -all` and `DMARC p=reject` remain untouched.

## Frontend UX

- **Signup:** submit → “Check your inbox” panel showing the address and a resend button. No session is created.
- **Login:** shows a “Forgot password?” link. A `403 email_not_verified` response shows a resend action.
- **Verify email:** reads the token from the query string, calls the API on load, shows progress/success/error, and on success stores the session and opens the app.
- **Forgot password:** email form; always shows the generic “If an account exists, we sent a link” message.
- **Reset password:** new password + confirmation; success message links to login; invalid/expired tokens offer a new-link action.
- **Demo login:** removed because `SEED_DEMO_USER=false` in production.
- New pages reuse the existing auth layout and form styles; only small additions are needed for the check-email and status states.

## Security

- Store token hashes only; no raw tokens in the database or logs.
- Enforce single use, expiry, and purpose.
- Generic responses for signup, resend, and forgot-password.
- Password reset marks the email verified and revokes old JWTs via `token_version`.
- Keep secrets in `/opt/storymon/backend/.env` with mode `600`; never commit them.
- Existing CORS origin stays `https://storymon.tech`; HTTPS is already enforced.

## Migrations

- Add Alembic (`alembic`) to backend dependencies and create `backend/alembic.ini` plus `backend/migrations/`.
- Revision 1: baseline `users` and `stories` schema.
- Revision 2: `email_verified`, `token_version`, `auth_tokens`, and the index/foreign key; backfill existing users to verified.
- Remove `Base.metadata.create_all` from the application lifespan.
- Existing server: `alembic stamp <revision-1>` then `alembic upgrade head`.
- Fresh server/database: `alembic upgrade head`.
- `scripts/deploy-backend.sh` runs the migration step before restarting the service.

## Testing

Backend tests run with pytest against a temporary database and a fake `EmailSender` that captures messages.

Coverage:
- Signup creates an unverified user, stores a hashed token, and sends one email.
- Login is blocked until verification.
- Verification consumes the token, marks the user verified, and returns a session.
- Resend invalidates the previous token.
- Forgot-password always returns 202 and sends only for existing accounts.
- Reset changes the password, marks the user verified, increments `token_version`, and invalidates the token.
- Old JWTs are rejected after reset.
- Expired, used, and unknown tokens return `invalid_token`.
- Signup/forgot/resend do not leak account existence.

Manual E2E on production after the Gmail App Password is installed:
- Real verification email to a test mailbox, click link, land logged in.
- Real reset email, set a new password, confirm the old session is logged out.
- Check the new screens on mobile and desktop widths.

## Deployment

1. Add the SMTP and `FRONTEND_BASE_URL` settings to `/opt/storymon/backend/.env`.
2. Deploy backend with `scripts/deploy-backend.sh` (installs deps, runs migrations, restarts).
3. Deploy frontend with `scripts/deploy-frontend.sh`.
4. Run backend tests locally/on the VPS.
5. Verify `https://storymon.tech/api/v1/health`, signup, verification, login, forgot, and reset.

## Open Items

- Google App Password for `shantanuseth321@gmail.com` (2FA enabled).
- A test recipient address for delivery verification.
- Optional future work: transactional provider with `storymon.tech` SPF/DKIM/DMARC, CAPTCHA/rate limiting, frontend tests.
