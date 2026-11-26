"""Dataset batch and analysis-run schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.common import EnumStr, ORMModel


class DatasetInfo(ORMModel):
    id: int
    label: str
    seed: int
    is_active: bool
    counts: dict[str, Any]
    created_at: datetime


class AnalysisRunOut(ORMModel):
    id: int
    status: EnumStr
    rule_version: str
    dataset_batch_id: int
    started_at: datetime | None = None
    finished_at: datetime | None = None
    records_scanned: int
    flags_created: int
    flags_updated: int
    dq_findings_created: int
    notes: str | None = None
    config: dict[str, Any]


class SeedRequest(BaseModel):
    """Admin-only demo seeding parameters (all values are synthetic)."""

    seed: int | None = Field(default=None, ge=0, le=2_147_483_647)
    business_count: int = Field(default=300, ge=10, le=1000)
    transaction_count: int = Field(default=10_000, ge=100, le=50_000)
    window_months: int = Field(default=9, ge=3, le=24)
    run_analysis: bool = True
    confirm: bool = Field(
        default=False,
        description="Must be true: seeding replaces the active demo dataset.",
    )


class SeedResponse(BaseModel):
    dataset: DatasetInfo
    analysis: AnalysisRunOut | None = None
    message: str


class ImportResponse(BaseModel):
    """Result of a CSV import: the new batch and (optionally) its analysis run."""

    dataset: DatasetInfo
    analysis: AnalysisRunOut | None = None
    message: str
    warnings: list[str] = Field(default_factory=list)


class ResetResponse(BaseModel):
    message: str
    removed: dict[str, int]


class ConfirmRequest(BaseModel):
    """Guard for destructive admin actions: ``confirm`` must be true."""

    confirm: bool = Field(default=False, description="Must be true to proceed.")
