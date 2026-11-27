"""Synthetic transactions (no real monetary or taxpayer data)."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.db.types import MoneyType

if TYPE_CHECKING:
    from app.models.business import Business
    from app.models.dataset import DatasetBatch
    from app.models.flag import Flag


class Transaction(Base, TimestampMixin):
    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    transaction_ref: Mapped[str] = mapped_column(
        String(24), unique=True, index=True, nullable=False
    )
    # Synthetic source-system reference: non-unique on purpose (duplicate scenarios).
    external_ref: Mapped[str | None] = mapped_column(String(24), index=True, nullable=True)
    business_id: Mapped[int] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Nullable on purpose: a source record can arrive without a date, which is kept as NULL
    # (never fabricated) and reported by data-quality check DQ03.
    occurred_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    amount: Mapped[Decimal] = mapped_column(MoneyType, nullable=False)
    declared_amount: Mapped[Decimal | None] = mapped_column(MoneyType, nullable=True)
    # Free-text categoricals: validated at the data-quality layer (DQ06) so invalid
    # source values can exist and be reported, instead of being silently rejected.
    sector: Mapped[str | None] = mapped_column(String(60), nullable=True)
    payment_channel: Mapped[str | None] = mapped_column(String(40), nullable=True)
    status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    dataset_batch_id: Mapped[int] = mapped_column(
        ForeignKey("dataset_batches.id", ondelete="CASCADE"), nullable=False, index=True
    )

    business: Mapped[Business] = relationship(back_populates="transactions")
    dataset_batch: Mapped[DatasetBatch] = relationship(back_populates="transactions")
    flags: Mapped[list[Flag]] = relationship(back_populates="transaction")

    __table_args__ = (
        Index("ix_transactions_business_occurred", "business_id", "occurred_at"),
        Index("ix_transactions_batch_occurred", "dataset_batch_id", "occurred_at"),
        Index("ix_transactions_amount", "amount"),
    )
