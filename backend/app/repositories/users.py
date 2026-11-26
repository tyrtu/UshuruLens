"""User account queries (admin-only account management)."""

from __future__ import annotations

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from app.core.enums import UserRole
from app.models.user import User
from app.repositories.filters import USER_SORT_FIELDS, UserFilter
from app.utils.pagination import Page, paginate


def build_query(filters: UserFilter) -> Select:
    stmt = select(User)
    if filters.role:
        stmt = stmt.where(User.role == filters.role)
    if filters.is_active is not None:
        stmt = stmt.where(User.is_active.is_(filters.is_active))
    if filters.search:
        needle = f"%{filters.search.strip()}%"
        stmt = stmt.where(
            or_(
                User.username.ilike(needle),
                User.full_name.ilike(needle),
                User.email.ilike(needle),
            )
        )

    field = filters.sort if filters.sort in USER_SORT_FIELDS else "username"
    column = {
        "username": User.username,
        "full_name": User.full_name,
        "role": User.role,
        "created_at": User.created_at,
        "last_login_at": User.last_login_at,
        "id": User.id,
    }[field]
    ordered = column.asc() if filters.order == "asc" else column.desc()
    return stmt.order_by(ordered, User.id.asc())


def list_page(db: Session, filters: UserFilter, *, page: int, page_size: int) -> Page:
    return paginate(db, build_query(filters), page, page_size)


def get_by_id(db: Session, user_id: int) -> User | None:
    return db.get(User, user_id)


def get_by_username(db: Session, username: str) -> User | None:
    return db.execute(select(User).where(User.username == username)).scalar_one_or_none()


def email_in_use(db: Session, email: str) -> bool:
    """Return whether any account already uses ``email`` (case-insensitive)."""
    stmt = select(User.id).where(func.lower(User.email) == email.lower())
    return db.execute(stmt).first() is not None


def count_active_admins(db: Session, *, exclude_id: int | None = None) -> int:
    """Count active administrators, optionally excluding one account.

    Used to guard against deactivating or demoting the last active admin.
    """
    stmt = (
        select(func.count())
        .select_from(User)
        .where(User.role == UserRole.ADMIN, User.is_active.is_(True))
    )
    if exclude_id is not None:
        stmt = stmt.where(User.id != exclude_id)
    return int(db.execute(stmt).scalar_one() or 0)
