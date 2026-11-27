"""Rule engine input/output types."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from app.core.enums import FlagScope, Severity


@dataclass(frozen=True, slots=True)
class TxnRecord:
    """A plain transaction record consumed by rules and checks (no ORM dependency)."""

    id: int
    transaction_ref: str
    external_ref: str | None
    business_id: int
    occurred_at: datetime | None
    amount: Decimal
    declared_amount: Decimal | None
    sector: str | None
    payment_channel: str | None
    status: str | None


@dataclass(frozen=True, slots=True)
class BusinessRecord:
    """A plain business record."""

    id: int
    business_ref: str
    name: str
    sector: str | None
    size_category: str
    registered_on: date


@dataclass(slots=True)
class RuleMatch:
    """One rule's finding for one record."""

    rule_code: str
    rule_version: str
    severity: Severity
    description: str
    explanation: str
    matched_values: dict[str, Any] = field(default_factory=dict)
    scope: FlagScope = FlagScope.TRANSACTION
    transaction_id: int | None = None
    business_id: int | None = None
    record_ref: str = ""
    title: str = ""
