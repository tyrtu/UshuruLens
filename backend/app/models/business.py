"""Synthetic business entities (no real identifiers)."""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import Date, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import BusinessStatus, Sector, SizeCategory
from app.db.base import Base, TimestampMixin
from app.db.types import enum_col

if TYPE_CHECKING:
    from app.models.dataset import DatasetBatch
    from app.models.transaction import Transaction


class Business(Base, TimestampMixin):
    __tablename__ = "businesses"

    id: Mapped[int] = mapped_column(primary_key=True)
    business_ref: Mapped[str] = mapped_column(String(20), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    sector: Mapped[Sector] = mapped_column(enum_col(Sector, name="sector"), nullable=False)
    county: Mapped[str] = mapped_column(String(60), nullable=False)
    size_category: Mapped[SizeCategory] = mapped_column(
        enum_col(SizeCategory, name="size_category"), nullable=False
    )
    registered_on: Mapped[date] = mapped_column(Date, nullable=False)
    registration_age_months: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[BusinessStatus] = mapped_column(
        enum_col(BusinessStatus, name="business_status"),
        nullable=False,
        default=BusinessStatus.ACTIVE,
    )
    dataset_batch_id: Mapped[int] = mapped_column(
        ForeignKey("dataset_batches.id", ondelete="CASCADE"), nullable=False, index=True
    )

    dataset_batch: Mapped[DatasetBatch] = relationship(back_populates="businesses")
    transactions: Mapped[list[Transaction]] = relationship(back_populates="business")

    __table_args__ = (Index("ix_businesses_sector_status", "sector", "status"),)
