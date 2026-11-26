"""Data-quality check schemas."""

from __future__ import annotations

from pydantic import BaseModel

from app.schemas.common import EnumStr, ORMModel


class DQCheckDefinition(BaseModel):
    code: str
    name: str
    description: str
    severity: EnumStr
    remediation_hint: str


class DQFindingOut(ORMModel):
    id: int
    check_code: str
    check_name: str
    severity: EnumStr
    record_ref: str
    message: str
    remediation_hint: str
    transaction_id: int | None = None
    business_id: int | None = None


class DQCheckSummary(BaseModel):
    code: str
    name: str
    severity: EnumStr
    description: str
    remediation_hint: str
    finding_count: int
    affected_records: int


class DQSummary(BaseModel):
    records_checked: int
    records_with_issues: int
    total_findings: int
    checks: list[DQCheckSummary]
    definitions: list[DQCheckDefinition]
