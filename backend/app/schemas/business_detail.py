"""Composite schema for the business profile.

Split into its own module because it composes the business, transaction and flag schemas,
and those modules already depend on :mod:`app.schemas.business` (importing them from there
would create a cycle).
"""

from __future__ import annotations

from pydantic import BaseModel

from app.schemas.business import BusinessActivityPoint, BusinessListItem, BusinessStats
from app.schemas.flag import FlagListItem
from app.schemas.transaction import DataQualityBrief, TransactionOut


class BusinessDetail(BaseModel):
    """A business profile: identity, aggregates, history, indicators and quality findings."""

    business: BusinessListItem
    stats: BusinessStats
    activity: list[BusinessActivityPoint] = []
    recent_transactions: list[TransactionOut] = []
    indicators: list[FlagListItem] = []
    data_quality: list[DataQualityBrief] = []
    provenance: str
