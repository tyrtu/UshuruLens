"""Flags and their rule matches — indicators for human review, not evidence."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import FlagScope, ReviewOutcome, ReviewStatus, Severity
from app.db.base import Base, TimestampMixin
from app.db.types import enum_col

if TYPE_CHECKING:
    from app.models.business import Business
    from app.models.review import ReviewEvent
    from app.models.transaction import Transaction
    from app.models.user import User


class Flag(Base, TimestampMixin):
    __tablename__ = "flags"

    id: Mapped[int] = mapped_column(primary_key=True)
    public_id: Mapped[str] = mapped_column(String(20), unique=True, index=True, nullable=False)
    # Stable identity for idempotent re-analysis: "<scope>:<record_ref>:v<rule_version>".
    # One flag aggregates every rule that matched the same record.
    dedupe_key: Mapped[str] = mapped_column(String(160), unique=True, nullable=False)

    scope: Mapped[FlagScope] = mapped_column(enum_col(FlagScope, name="flag_scope"), nullable=False)
    transaction_id: Mapped[int | None] = mapped_column(
        ForeignKey("transactions.id", ondelete="CASCADE"), nullable=True, index=True
    )
    business_id: Mapped[int | None] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), nullable=True, index=True
    )
    analysis_run_id: Mapped[int] = mapped_column(
        ForeignKey("analysis_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )

    primary_rule_code: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    rule_version: Mapped[str] = mapped_column(String(20), nullable=False)
    severity: Mapped[Severity] = mapped_column(
        enum_col(Severity, name="severity"), nullable=False, index=True
    )
    status: Mapped[ReviewStatus] = mapped_column(
        enum_col(ReviewStatus, name="review_status"),
        nullable=False,
        default=ReviewStatus.OPEN,
        index=True,
    )
    outcome: Mapped[ReviewOutcome | None] = mapped_column(
        enum_col(ReviewOutcome, name="review_outcome"), nullable=True
    )
    # False when a later analysis run no longer matches this record (history preserved).
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)

    title: Mapped[str] = mapped_column(String(200), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    matched_values: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    assigned_to_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    transaction: Mapped[Transaction | None] = relationship(back_populates="flags")
    business: Mapped[Business | None] = relationship()
    assigned_to: Mapped[User | None] = relationship(
        back_populates="assigned_flags", foreign_keys=[assigned_to_user_id]
    )
    resolved_by: Mapped[User | None] = relationship(foreign_keys=[resolved_by_user_id])
    rule_matches: Mapped[list[FlagRuleMatch]] = relationship(
        back_populates="flag", cascade="all, delete-orphan", passive_deletes=True
    )
    review_events: Mapped[list[ReviewEvent]] = relationship(
        back_populates="flag",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ReviewEvent.created_at",
    )

    __table_args__ = (
        CheckConstraint(
            "transaction_id IS NOT NULL OR business_id IS NOT NULL",
            name="flag_has_target",
        ),
        Index("ix_flags_status_created", "status", "created_at"),
        Index("ix_flags_rule_current", "primary_rule_code", "is_current"),
    )


class FlagRuleMatch(Base, TimestampMixin):
    """A single rule's contribution to a flag (a flag may have several)."""

    __tablename__ = "flag_rule_matches"

    id: Mapped[int] = mapped_column(primary_key=True)
    flag_id: Mapped[int] = mapped_column(
        ForeignKey("flags.id", ondelete="CASCADE"), nullable=False, index=True
    )
    rule_code: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    rule_version: Mapped[str] = mapped_column(String(20), nullable=False)
    severity: Mapped[Severity] = mapped_column(enum_col(Severity, name="severity"), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    matched_values: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    flag: Mapped[Flag] = relationship(back_populates="rule_matches")

    __table_args__ = (UniqueConstraint("flag_id", "rule_code", name="uq_flag_rule"),)
