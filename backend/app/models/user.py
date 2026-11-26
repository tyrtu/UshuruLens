"""User accounts (demo authentication)."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import UserRole
from app.db.base import Base, TimestampMixin
from app.db.types import enum_col

if TYPE_CHECKING:
    from app.models.flag import Flag
    from app.models.review import ReviewEvent


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(60), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    role: Mapped[UserRole] = mapped_column(
        enum_col(UserRole, name="user_role"), nullable=False, default=UserRole.ANALYST
    )
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    review_events: Mapped[list[ReviewEvent]] = relationship(
        back_populates="actor", foreign_keys="ReviewEvent.actor_user_id"
    )
    assigned_flags: Mapped[list[Flag]] = relationship(
        back_populates="assigned_to", foreign_keys="Flag.assigned_to_user_id"
    )
