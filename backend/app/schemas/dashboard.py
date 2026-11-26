"""Dashboard and trend schemas."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field

from app.schemas.common import CountItem, Money
from app.schemas.dataset import AnalysisRunOut, DatasetInfo


class DashboardFilters(BaseModel):
    date_from: date | None = None
    date_to: date | None = None
    sector: str | None = None
    county: str | None = None
    flag_status: str | None = None


class DashboardKpis(BaseModel):
    total_businesses: int = 0
    total_transactions: int = 0
    total_value: Money = Field(default=0)
    flagged_transactions: int = 0
    flagged_businesses: int = 0
    flag_rate: float = Field(
        default=0.0, description="Flagged transactions as a percentage of all transactions."
    )
    open_review_items: int = 0
    records_with_dq_issues: int = 0


class DashboardSummary(BaseModel):
    dataset: DatasetInfo | None = None
    last_analysis: AnalysisRunOut | None = None
    generated_at: datetime
    filters: DashboardFilters
    kpis: DashboardKpis
    flags_by_rule: list[CountItem]
    flags_by_severity: list[CountItem]
    review_status: list[CountItem]
    sectors: list[CountItem]
    flags_by_sector: list[CountItem]
    channels: list[CountItem]


class TrendPoint(BaseModel):
    period: str = Field(description="Bucket label, e.g. 2026-03.")
    transaction_count: int
    transaction_value: Money
    flagged_transactions: int


class DashboardTrends(BaseModel):
    granularity: str
    points: list[TrendPoint]
