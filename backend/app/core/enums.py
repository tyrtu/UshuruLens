"""Domain enumerations — the single source of truth for categorical values.

These are used by the SQLAlchemy models, Pydantic schemas and the rule engine so that
allowed values cannot drift between layers.
"""

from __future__ import annotations

from enum import Enum


class StrEnum(str, Enum):
    """A ``str`` enum whose members compare equal to their values (JSON/DB friendly)."""

    def __str__(self) -> str:  # pragma: no cover - trivial
        return str(self.value)


class UserRole(StrEnum):
    ADMIN = "admin"
    ANALYST = "analyst"


class Sector(StrEnum):
    RETAIL = "Retail"
    HOSPITALITY = "Hospitality"
    TRANSPORT = "Transport"
    CONSTRUCTION = "Construction"
    PROFESSIONAL_SERVICES = "Professional Services"
    AGRICULTURE = "Agriculture"
    MANUFACTURING = "Manufacturing"
    WHOLESALE = "Wholesale"


class SizeCategory(StrEnum):
    MICRO = "micro"
    SMALL = "small"
    MEDIUM = "medium"


class BusinessStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"


class PaymentChannel(StrEnum):
    CASH = "Cash"
    CARD = "Card"
    MOBILE = "Mobile"
    BANK_TRANSFER = "Bank Transfer"
    OTHER = "Other"


class TransactionStatus(StrEnum):
    COMPLETED = "completed"
    PENDING = "pending"
    REVERSED = "reversed"


class Severity(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"

    @property
    def rank(self) -> int:
        return {"low": 1, "medium": 2, "high": 3}[self.value]


class FlagScope(StrEnum):
    TRANSACTION = "transaction"
    BUSINESS = "business"


class ReviewStatus(StrEnum):
    OPEN = "OPEN"
    IN_REVIEW = "IN_REVIEW"
    RESOLVED = "RESOLVED"
    DISMISSED = "DISMISSED"


class ReviewOutcome(StrEnum):
    NEEDS_MORE_INFORMATION = "NEEDS_MORE_INFORMATION"
    EXPLANATION_RECORDED = "EXPLANATION_RECORDED"
    DATA_ISSUE = "DATA_ISSUE"
    NO_ACTION = "NO_ACTION"


class ReviewEventType(StrEnum):
    START_REVIEW = "START_REVIEW"
    NOTE_ADDED = "NOTE_ADDED"
    OUTCOME_RECORDED = "OUTCOME_RECORDED"
    RESOLVED = "RESOLVED"
    DISMISSED = "DISMISSED"
    REOPENED = "REOPENED"
    ASSIGNED = "ASSIGNED"


class AnalysisRunStatus(StrEnum):
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class RuleCode(StrEnum):
    R01 = "R01"
    R02 = "R02"
    R03 = "R03"
    R04 = "R04"


class DataQualityCheckCode(StrEnum):
    DQ01 = "DQ01"
    DQ02 = "DQ02"
    DQ03 = "DQ03"
    DQ04 = "DQ04"
    DQ05 = "DQ05"
    DQ06 = "DQ06"
    DQ07 = "DQ07"
