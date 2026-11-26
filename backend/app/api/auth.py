"""Authentication endpoints (demo JWT)."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_client_ip, get_current_user
from app.core.errors import rate_limited, unauthenticated
from app.core.security import (
    create_access_token,
    hash_password,
    login_rate_limiter,
    verify_password,
)
from app.db.session import get_db
from app.models.user import User
from app.schemas import LoginRequest, TokenResponse, UserOut
from app.services.audit_service import AuditAction, record_audit

router = APIRouter(prefix="/auth", tags=["auth"])

# A throwaway hash so a login for a non-existent user still performs a password
# verification, keeping the response time similar to a wrong-password attempt.
_DUMMY_HASH = hash_password("ushurulens-dummy-password")


@router.post("/login", response_model=TokenResponse, summary="Sign in and receive a token")
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    ip = get_client_ip(request)
    limiter_key = f"{ip or 'unknown'}:{payload.username.strip().lower()}"

    if not login_rate_limiter.check(limiter_key):
        record_audit(
            db,
            action=AuditAction.LOGIN_RATE_LIMITED,
            actor_username=payload.username,
            ip_address=ip,
        )
        db.commit()
        raise rate_limited("Too many sign-in attempts. Please wait and try again.")

    user = db.execute(select(User).where(User.username == payload.username)).scalar_one_or_none()

    password_ok = verify_password(payload.password, user.password_hash if user else _DUMMY_HASH)
    if user is None or not user.is_active or not password_ok:
        record_audit(
            db,
            action=AuditAction.LOGIN_FAILED,
            actor=user if user is not None else None,
            actor_username=payload.username,
            ip_address=ip,
        )
        db.commit()
        # Generic message: never disclose whether the username exists.
        raise unauthenticated("Invalid username or password.")

    login_rate_limiter.reset(limiter_key)
    user.last_login_at = datetime.now(UTC)
    token, expires_in = create_access_token(
        subject=str(user.id),
        extra={"username": user.username, "role": str(user.role)},
    )
    record_audit(db, action=AuditAction.LOGIN_SUCCEEDED, actor=user, ip_address=ip)
    db.commit()

    return TokenResponse(
        access_token=token, expires_in=expires_in, user=UserOut.model_validate(user)
    )


@router.get("/me", response_model=UserOut, summary="Current authenticated user")
def me(user: User = Depends(get_current_user)) -> UserOut:
    return UserOut.model_validate(user)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Record a logout event (tokens are stateless; the client discards it)",
)
def logout(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    record_audit(db, action=AuditAction.LOGOUT, actor=user, ip_address=get_client_ip(request))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
