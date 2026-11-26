"""User management (admin only): provision accounts, change roles, enable or disable them.

Guard rails protect the demo from locking itself out: an administrator cannot deactivate
their own account, and the last active administrator can neither be deactivated nor demoted.
Every change is recorded in the audit log.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.common import paginated
from app.core.deps import get_client_ip, require_admin
from app.core.enums import UserRole
from app.core.errors import conflict, not_found
from app.core.security import hash_password
from app.db.session import get_db
from app.models.user import User
from app.repositories import users as users_repo
from app.repositories.filters import UserFilter
from app.schemas import Paginated, RoleUpdateRequest, UserCreateRequest, UserListItem
from app.services.audit_service import AuditAction, record_audit
from app.utils.pagination import normalise

router = APIRouter(prefix="/users", tags=["users"])


def _get_user(db: Session, user_id: int) -> User:
    user = users_repo.get_by_id(db, user_id)
    if user is None:
        raise not_found("User not found.")
    return user


def _guard_last_admin(db: Session, target: User) -> None:
    """Refuse an action that would remove the last active administrator."""
    if target.role != UserRole.ADMIN or not target.is_active:
        return
    if users_repo.count_active_admins(db, exclude_id=target.id) == 0:
        raise conflict("This is the last active administrator; it cannot be disabled or demoted.")


@router.post(
    "",
    response_model=UserListItem,
    status_code=status.HTTP_201_CREATED,
    summary="Provision a new user account",
)
def create_user(
    payload: UserCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> UserListItem:
    username = payload.username.strip()
    email = payload.email.strip().lower() if payload.email else None

    if users_repo.get_by_username(db, username) is not None:
        raise conflict(f"Username '{username}' is already taken.")
    if email and users_repo.email_in_use(db, email):
        raise conflict(f"Email '{email}' is already in use.")

    user = User(
        username=username,
        full_name=payload.full_name.strip(),
        email=email,
        role=payload.role,
        password_hash=hash_password(payload.password),
        is_active=True,
    )
    db.add(user)
    db.flush()
    record_audit(
        db,
        action=AuditAction.USER_CREATED,
        actor=admin,
        target_type="user",
        target_id=user.username,
        metadata={"role": payload.role.value},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(user)
    return UserListItem.model_validate(user)


@router.get("", response_model=Paginated[UserListItem], summary="List user accounts")
def list_users(
    filters: Annotated[UserFilter, Depends()],
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> Paginated[UserListItem]:
    page, page_size = normalise(page, page_size)
    result = users_repo.list_page(db, filters, page=page, page_size=page_size)
    return paginated(result, [UserListItem.model_validate(u) for u in result.items])


@router.post("/{user_id}/activate", response_model=UserListItem, summary="Re-enable an account")
def activate_user(
    user_id: int,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> UserListItem:
    user = _get_user(db, user_id)
    if not user.is_active:
        user.is_active = True
        record_audit(
            db,
            action=AuditAction.USER_ACTIVATED,
            actor=admin,
            target_type="user",
            target_id=user.username,
            ip_address=get_client_ip(request),
        )
        db.commit()
    return UserListItem.model_validate(user)


@router.post("/{user_id}/deactivate", response_model=UserListItem, summary="Disable an account")
def deactivate_user(
    user_id: int,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> UserListItem:
    user = _get_user(db, user_id)
    if user.id == admin.id:
        raise conflict("You cannot deactivate your own account.")
    _guard_last_admin(db, user)
    if user.is_active:
        user.is_active = False
        record_audit(
            db,
            action=AuditAction.USER_DEACTIVATED,
            actor=admin,
            target_type="user",
            target_id=user.username,
            ip_address=get_client_ip(request),
        )
        db.commit()
    return UserListItem.model_validate(user)


@router.patch("/{user_id}/role", response_model=UserListItem, summary="Change an account's role")
def update_role(
    user_id: int,
    payload: RoleUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> UserListItem:
    user = _get_user(db, user_id)
    if payload.role != user.role:
        if payload.role != UserRole.ADMIN:
            _guard_last_admin(db, user)
        previous = user.role.value
        user.role = payload.role
        record_audit(
            db,
            action=AuditAction.USER_ROLE_CHANGED,
            actor=admin,
            target_type="user",
            target_id=user.username,
            metadata={"from": previous, "to": payload.role.value},
            ip_address=get_client_ip(request),
        )
        db.commit()
    return UserListItem.model_validate(user)
