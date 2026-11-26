"""Flag schemas (list rows, details and rule matches)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.business import BusinessBrief
from app.schemas.common import EnumStr, Money, ORMModel
from app.schemas.review import ReviewEventOut
from app.schemas.transaction import TransactionOut


class RuleMatchOut(ORMModel):
    rule_code: str
    rule_version: str
    severity: EnumStr
    description: str
    explanation: str
    matched_values: dict[str, Any]


class FlagListItem(BaseModel):
    id: int
    public_id: str
    scope: EnumStr
    severity: EnumStr
    status: EnumStr
    outcome: EnumStr | None = None
    primary_rule_code: str
    title: str
    record_ref: str = Field(description="Synthetic reference of the flagged record.")
    occurred_at: datetime | None = None
    amount: Money | None = None
    sector: str | None = None
    business_ref: str | None = None
    business_name: str | None = None
    assigned_to_username: str | None = None
    is_current: bool
    created_at: datetime


class FlagDetail(FlagListItem):
    explanation: str
    matched_values: dict[str, Any]
    rule_matches: list[RuleMatchOut] = []
    transaction: TransactionOut | None = None
    business: BusinessBrief | None = None
    review_events: list[ReviewEventOut] = []
    resolved_at: datetime | None = None
    resolved_by_username: str | None = None
    available_transitions: list[str] = []


class FlagSummary(BaseModel):
    id: int
    public_id: str
    severity: EnumStr
    status: EnumStr
    primary_rule_code: str
    title: str
    record_ref: str
    scope: EnumStr
