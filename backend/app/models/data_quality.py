"""Data-quality findings — deterministic checks reported separately from analytics flags."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import Severity
from app.db.base import Base, TimestampMixin
from app.db.types import enum_col

if TYPE_CHECKING:
    from app.models.business import Business
    from app.models.transaction import Transaction


class DataQualityFinding(Base, TimestampMixin):
    __tablename__ = "data_quality_findings"

    id: Mapped[int] = mapped_column(primary_key=True)
    # "<check_code>:<record_ref>" — unique for idempotent re-analysis.
    dedupe_key: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    check_code: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    check_name: Mapped[str] = mapped_column(String(120), nullable=False)
    severity: Mapped[Severity] = mapped_column(
        enum_col(Severity, name="severity"), nullable=False, index=True
    )
    transaction_id: Mapped[int | None] = mapped_column(
        ForeignKey("transactions.id", ondelete="CASCADE"), nullable=True, index=True
    )
    business_id: Mapped[int | None] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), nullable=True, index=True
    )
    record_ref: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    remediation_hint: Mapped[str] = mapped_column(Text, nullable=False)
    analysis_run_id: Mapped[int] = mapped_column(
        ForeignKey("analysis_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )

    transaction: Mapped[Transaction | None] = relationship()
    business: Mapped[Business | None] = relationship()

    __table_args__ = (Index("ix_dq_check_severity", "check_code", "severity"),)
