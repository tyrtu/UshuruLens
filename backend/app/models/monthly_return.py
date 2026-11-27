"""Synthetic monthly returns (filings) referenced against a business.

A return is *declared* reference data: the turnover figure a business reported for a period,
alongside the turnover computed from its transactions and an illustrative tax figure. Nothing
here is a real filing — see ``docs/DATA.md``.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Date, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import FilingStatus
from app.db.base import Base, TimestampMixin
from app.db.types import MoneyType, enum_col

if TYPE_CHECKING:
    from app.models.business import Business
    from app.models.dataset import DatasetBatch


class MonthlyReturn(Base, TimestampMixin):
    __tablename__ = "monthly_returns"

    id: Mapped[int] = mapped_column(primary_key=True)
    return_ref: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    business_id: Mapped[int] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Synthetic accounting period, "YYYY-MM".
    period: Mapped[str] = mapped_column(String(7), nullable=False)
    reported_turnover: Mapped[Decimal] = mapped_column(MoneyType, nullable=False)
    computed_transaction_total: Mapped[Decimal | None] = mapped_column(MoneyType, nullable=True)
    illustrative_tax_due: Mapped[Decimal | None] = mapped_column(MoneyType, nullable=True)
    payment_amount: Mapped[Decimal | None] = mapped_column(MoneyType, nullable=True)
    filing_status: Mapped[FilingStatus | None] = mapped_column(
        enum_col(FilingStatus, name="filing_status"), nullable=True
    )
    filing_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    dataset_batch_id: Mapped[int] = mapped_column(
        ForeignKey("dataset_batches.id", ondelete="CASCADE"), nullable=False, index=True
    )

    business: Mapped[Business] = relationship(back_populates="returns")
    dataset_batch: Mapped[DatasetBatch] = relationship(back_populates="returns")

    __table_args__ = (
        Index("ix_monthly_returns_business_period", "business_id", "period"),
        Index("ix_monthly_returns_batch_period", "dataset_batch_id", "period"),
    )
