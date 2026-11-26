"""Reference/metadata schemas (rules, checks, filters and enumerations)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from app.schemas.common import EnumStr


class RuleOut(BaseModel):
    code: str
    title: str
    description: str
    rule_version: str
    thresholds: dict[str, Any]


class FilterOption(BaseModel):
    value: str
    label: str
    count: int | None = None


class FilterOptions(BaseModel):
    sectors: list[FilterOption]
    counties: list[FilterOption]
    channels: list[FilterOption]
    transaction_statuses: list[FilterOption]
    size_categories: list[FilterOption]
    business_statuses: list[FilterOption]
    severities: list[FilterOption]
    flag_statuses: list[FilterOption]
    outcomes: list[FilterOption]
    review_statuses: list[FilterOption]
    rule_codes: list[FilterOption]
    dq_codes: list[FilterOption]
    audit_actions: list[FilterOption]
    sort_fields: list[str]


class CurrentUser(BaseModel):
    id: int
    username: str
    full_name: str
    role: EnumStr
