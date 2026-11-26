"""Shared FastAPI dependencies: database session, current user, RBAC, client IP."""

from __future__ import annotations

from collections.abc import Callable

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.enums import UserRole
from app.core.errors import forbidden, unauthenticated
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.user import User

bearer_scheme = HTTPBearer(
    auto_error=False,
    description="Demo JWT access token issued by /api/v1/auth/login.",
)


def get_client_ip(request: Request) -> str | None:
    """Best-effort client IP for audit logging (no proxy trust configured)."""
    if request.client:
        return request.client.host
    return None


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Resolve the authenticated user from the bearer token.

    The user (and role) is re-read from the database on every request, so role changes
    and deactivations take effect immediately.
    """
    if credentials is None or not credentials.credentials:
        raise unauthenticated()

    payload = decode_access_token(credentials.credentials)
    subject = payload.get("sub")
    if subject is None:
        raise unauthenticated("Invalid authentication token.")

    try:
        user_id = int(subject)
    except (TypeError, ValueError) as exc:
        raise unauthenticated("Invalid authentication token.") from exc

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise unauthenticated("Account is not available.")
    return user


def require_role(*roles: UserRole) -> Callable[[User], User]:
    allowed = set(roles)

    def _dependency(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed:
            raise forbidden()
        return user

    return _dependency


require_admin = require_role(UserRole.ADMIN)
require_any_role = require_role(UserRole.ADMIN, UserRole.ANALYST)
