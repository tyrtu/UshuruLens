"""Analysis run metadata — one execution of the rule engine + data-quality checks."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import AnalysisRunStatus
from app.db.base import Base, TimestampMixin
from app.db.types import enum_col

if TYPE_CHECKING:
    from app.models.dataset import DatasetBatch


class AnalysisRun(Base, TimestampMixin):
    __tablename__ = "analysis_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    status: Mapped[AnalysisRunStatus] = mapped_column(
        enum_col(AnalysisRunStatus, name="analysis_run_status"),
        nullable=False,
        default=AnalysisRunStatus.RUNNING,
    )
    rule_version: Mapped[str] = mapped_column(String(20), nullable=False)
    # Exact threshold configuration used for this run (documented, non-sensitive).
    config: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    dataset_batch_id: Mapped[int] = mapped_column(
        ForeignKey("dataset_batches.id", ondelete="CASCADE"), nullable=False, index=True
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    records_scanned: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    flags_created: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    flags_updated: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    dq_findings_created: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True)

    dataset_batch: Mapped[DatasetBatch] = relationship()
