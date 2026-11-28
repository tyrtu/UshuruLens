"""Filter models shared by list endpoints and exports.

These are plain Pydantic models used as FastAPI query-parameter dependencies
(``Annotated[TransactionFilter, Depends()]``), so every filter is validated and documented
in the OpenAPI schema.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from app.core.constants import UNSPECIFIED_SECTOR

SortOrder = Literal["asc", "desc"]


def sector_condition(column, value: str | None):
    """Build a WHERE clause for a sector filter.

    The filter list offers an "Unspecified" option so records with a blank sector are
    discoverable; it maps to ``sector IS NULL`` rather than a literal sector value.
    """
    if value == UNSPECIFIED_SECTOR:
        return column.is_(None)
    return column == value


TRANSACTION_SORT_FIELDS = (
    "occurred_at",
    "amount",
    "declared_amount",
    "transaction_ref",
    "business_name",
    "id",
)
FLAG_SORT_FIELDS = ("created_at", "severity", "occurred_at", "amount", "public_id", "id")
DQ_SORT_FIELDS = ("check_code", "severity", "record_ref", "id")
AUDIT_SORT_FIELDS = ("created_at", "action", "actor_username", "id")
BUSINESS_SORT_FIELDS = (
    "name",
    "business_ref",
    "county",
    "sector",
    "registered_on",
    "id",
)
USER_SORT_FIELDS = ("username", "full_name", "role", "created_at", "last_login_at", "id")


class UserFilter(BaseModel):
    search: str | None = Field(
        default=None, max_length=100, description="Matches username, full name or email."
    )
    role: str | None = Field(default=None, max_length=20)
    is_active: bool | None = None
    sort: str = "username"
    order: SortOrder = "asc"


class BusinessFilter(BaseModel):
    search: str | None = Field(
        default=None, max_length=100, description="Matches business name or reference."
    )
    sector: str | None = Field(default=None, max_length=60)
    county: str | None = Field(default=None, max_length=60)
    size_category: str | None = Field(default=None, max_length=20)
    status: str | None = Field(default=None, max_length=20)
    sort: str = "name"
    order: SortOrder = "asc"


class TransactionFilter(BaseModel):
    search: str | None = Field(
        default=None, max_length=100, description="Matches ref, source ref or business name."
    )
    sector: str | None = Field(default=None, max_length=60)
    county: str | None = Field(default=None, max_length=60)
    payment_channel: str | None = Field(default=None, max_length=40)
    status: str | None = Field(default=None, max_length=30)
    business_id: int | None = None
    date_from: date | None = None
    date_to: date | None = None
    amount_min: Decimal | None = Field(default=None, ge=0)
    amount_max: Decimal | None = Field(default=None, ge=0)
    flagged: bool | None = Field(
        default=None, description="True = only flagged, False = only unflagged."
    )
    flag_status: str | None = None
    rule_code: str | None = Field(default=None, max_length=10)
    severity: str | None = Field(default=None, max_length=10)
    sort: str = "occurred_at"
    order: SortOrder = "desc"


class FlagFilter(BaseModel):
    search: str | None = Field(default=None, max_length=100)
    severity: str | None = Field(default=None, max_length=10)
    status: str | None = Field(default=None, max_length=20)
    statuses: list[str] | None = Field(
        default=None, description="Match any of these review statuses (e.g. the open queue)."
    )
    outcome: str | None = Field(default=None, max_length=40)
    rule_code: str | None = Field(default=None, max_length=10)
    scope: str | None = Field(default=None, max_length=20)
    sector: str | None = Field(default=None, max_length=60)
    county: str | None = Field(default=None, max_length=60)
    business_id: int | None = None
    transaction_id: int | None = None
    assigned_to: str | None = Field(default=None, max_length=60)
    unassigned: bool | None = None
    only_current: bool = True
    date_from: date | None = None
    date_to: date | None = None
    sort: str = "created_at"
    order: SortOrder = "desc"


class DataQualityFilter(BaseModel):
    check_code: str | None = Field(default=None, max_length=10)
    severity: str | None = Field(default=None, max_length=10)
    search: str | None = Field(default=None, max_length=100)
    transaction_id: int | None = None
    business_id: int | None = None
    sort: str = "check_code"
    order: SortOrder = "asc"


class AuditFilter(BaseModel):
    action: str | None = Field(default=None, max_length=60)
    actor_username: str | None = Field(default=None, max_length=60)
    target_type: str | None = Field(default=None, max_length=40)
    search: str | None = Field(default=None, max_length=100)
    date_from: date | None = None
    date_to: date | None = None
    sort: str = "created_at"
    order: SortOrder = "desc"
