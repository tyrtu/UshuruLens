"""Dataset batch — one seeded synthetic dataset generation."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, Boolean, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.business import Business
    from app.models.monthly_return import MonthlyReturn
    from app.models.transaction import Transaction


class DatasetBatch(Base, TimestampMixin):
    __tablename__ = "dataset_batches"

    id: Mapped[int] = mapped_column(primary_key=True)
    label: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    seed: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    # Aggregated counts and the generation parameters used (documented, non-sensitive).
    counts: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    businesses: Mapped[list[Business]] = relationship(
        back_populates="dataset_batch", cascade="all, delete-orphan", passive_deletes=True
    )
    transactions: Mapped[list[Transaction]] = relationship(
        back_populates="dataset_batch", cascade="all, delete-orphan", passive_deletes=True
    )
    returns: Mapped[list[MonthlyReturn]] = relationship(
        back_populates="dataset_batch", cascade="all, delete-orphan", passive_deletes=True
    )

    __table_args__ = (Index("ix_dataset_batches_active_created", "is_active", "created_at"),)
