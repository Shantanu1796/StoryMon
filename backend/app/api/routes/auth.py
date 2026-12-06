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
from app.services.family_invites import (
    InvalidInvite,
    accept_invite,
    require_invite,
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
    invite = None
    if payload.invite_token:
        try:
            invite = require_invite(db, payload.invite_token)
        except InvalidInvite as error:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"code": "invalid_invite", "message": str(error)},
            ) from error
        if invite.email != email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "code": "invalid_invite",
                    "message": "This invitation belongs to a different email address.",
                },
            )
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(
            name=payload.name.strip(),
            email=email,
            password_hash=hash_password(payload.password),
            email_verified=False,
        )
        db.add(user)
        db.flush()
        if invite is not None:
            accept_invite(db, invite, user)
        token = issue_token(db, user, PURPOSE_VERIFY)
        background_tasks.add_task(send_verification_email, email_sender, user.email, user.name, token)
    elif not user.email_verified:
        if invite is not None:
            accept_invite(db, invite, user)
        token = issue_token(db, user, PURPOSE_VERIFY)
        background_tasks.add_task(send_verification_email, email_sender, user.email, user.name, token)
    else:
        if invite is not None:
            accept_invite(db, invite, user)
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
