"""Business schemas."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.schemas.common import EnumStr, Money, ORMModel


class BusinessOut(ORMModel):
    id: int
    business_ref: str
    name: str
    sector: EnumStr | None = None
    county: str
    size_category: EnumStr
    registered_on: date
    registration_age_months: int
    status: EnumStr


class BusinessBrief(ORMModel):
    """Compact business reference embedded in transaction/flag responses."""

    id: int
    business_ref: str
    name: str
    sector: EnumStr | None = None
    county: str
    size_category: EnumStr
    status: EnumStr


class BusinessListItem(BaseModel):
    """A directory row: the business plus rolled-up activity aggregates."""

    id: int
    business_ref: str
    name: str
    sector: EnumStr | None = None
    county: str
    size_category: EnumStr
    status: EnumStr
    registered_on: date
    registration_age_months: int
    simulated_identifier: str = Field(
        description=(
            "Deterministic synthetic identifier derived from the reference, e.g. SIM-KE-00125."
        )
    )
    transaction_count: int = 0
    total_value: Money = Decimal("0.00")
    indicator_count: int = 0


class BusinessStats(BaseModel):
    """Aggregated activity for one business (shown on the profile page)."""

    transaction_count: int = 0
    total_value: Money = Decimal("0.00")
    average_transaction: Money = Decimal("0.00")
    indicator_count: int = 0
    flagged_transaction_count: int = 0
    open_indicator_count: int = 0
    resolved_indicator_count: int = 0
    data_quality_issue_count: int = 0
    first_transaction_at: datetime | None = None
    last_transaction_at: datetime | None = None


class BusinessActivityPoint(BaseModel):
    """One month of activity for a business (the profile's activity trend)."""

    period: str = Field(description="Calendar month in YYYY-MM form.")
    transaction_count: int = 0
    total_value: Money = Decimal("0.00")
