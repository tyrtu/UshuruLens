"""Transaction schemas (list rows and the detail view)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from app.schemas.business import BusinessBrief
from app.schemas.common import EnumStr, Money, OptMoney, ORMModel


class TransactionFlagBrief(ORMModel):
    """Compact flag reference shown inline on a transaction row."""

    id: int
    public_id: str
    severity: EnumStr
    status: EnumStr
    outcome: EnumStr | None = None
    primary_rule_code: str
    title: str
    is_current: bool


class TransactionOut(BaseModel):
    id: int
    transaction_ref: str
    external_ref: str | None = None
    occurred_at: datetime | None = None
    amount: Money
    declared_amount: OptMoney = None
    sector: str | None = None
    payment_channel: str | None = None
    status: str | None = None
    business: BusinessBrief
    flags: list[TransactionFlagBrief] = []


class FlagExplanation(BaseModel):
    """A single rule's explanation attached to a transaction detail view."""

    flag_public_id: str
    rule_code: str
    rule_version: str
    severity: EnumStr
    title: str
    description: str
    explanation: str
    matched_values: dict[str, object]
    review_status: EnumStr


class DataQualityBrief(BaseModel):
    id: int
    check_code: str
    check_name: str
    severity: EnumStr
    message: str
    remediation_hint: str


class TransactionDetail(BaseModel):
    transaction: TransactionOut
    dataset_label: str | None = None
    provenance: str
    rule_explanations: list[FlagExplanation] = []
    data_quality: list[DataQualityBrief] = []
