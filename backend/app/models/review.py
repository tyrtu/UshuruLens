"""Review events — append-only history of the review workflow."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import ReviewEventType
from app.db.base import Base, TimestampMixin
from app.db.types import enum_col

if TYPE_CHECKING:
    from app.models.flag import Flag
    from app.models.user import User


class ReviewEvent(Base, TimestampMixin):
    __tablename__ = "review_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    flag_id: Mapped[int] = mapped_column(
        ForeignKey("flags.id", ondelete="CASCADE"), nullable=False, index=True
    )
    actor_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    event_type: Mapped[ReviewEventType] = mapped_column(
        enum_col(ReviewEventType, name="review_event_type"), nullable=False
    )
    from_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    to_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    outcome: Mapped[str | None] = mapped_column(String(40), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Extra structured context (e.g. previous outcome on reopen). Never holds secrets.
    event_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    flag: Mapped[Flag] = relationship(back_populates="review_events")
    actor: Mapped[User] = relationship(back_populates="review_events", foreign_keys=[actor_user_id])

    __table_args__ = (Index("ix_review_events_flag_created", "flag_id", "created_at"),)
