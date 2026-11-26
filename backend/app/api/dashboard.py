"""Dashboard summary and trend endpoints."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_active_batch
from app.core.constants import RULE_TITLES
from app.core.deps import require_any_role
from app.db.session import get_db
from app.models.dataset import DatasetBatch
from app.models.user import User
from app.repositories import dashboard as dashboard_repo
from app.repositories import data_quality as dq_repo
from app.repositories.dashboard import DashboardScope
from app.schemas import (
    AnalysisRunOut,
    CountItem,
    DashboardFilters,
    DashboardKpis,
    DashboardSummary,
    DashboardTrends,
    DatasetInfo,
    TrendPoint,
)
from app.services import analysis_service
from app.utils.money import percent

router = APIRouter(prefix="/dashboard", tags=["dashboard"])

_SEVERITY_LABELS = {"low": "Low", "medium": "Medium", "high": "High"}


def _count_items(
    rows: list[tuple[str, int]], labels: dict[str, str] | None = None
) -> list[CountItem]:
    return [
        CountItem(key=key, label=(labels or {}).get(key, key), count=count) for key, count in rows
    ]


def _scope(
    batch: DatasetBatch | None, filters: DashboardFilters
) -> tuple[int | None, DashboardScope]:
    batch_id = batch.id if batch is not None else None
    scope = DashboardScope(
        date_from=filters.date_from,
        date_to=filters.date_to,
        sector=filters.sector,
        county=filters.county,
        flag_status=filters.flag_status,
    )
    return batch_id, scope


@router.get("/summary", response_model=DashboardSummary, summary="Headline KPIs and breakdowns")
def summary(
    filters: Annotated[DashboardFilters, Depends()],
    db: Session = Depends(get_db),
    _: User = Depends(require_any_role),
    batch: DatasetBatch | None = Depends(get_active_batch),
) -> DashboardSummary:
    batch_id, scope = _scope(batch, filters)
    data = dashboard_repo.collect(db, batch_id=batch_id, scope=scope)

    kpis = DashboardKpis(
        total_businesses=data.total_businesses,
        total_transactions=data.total_transactions,
        total_value=data.total_value or Decimal("0"),
        flagged_transactions=data.flagged_transactions,
        flagged_businesses=data.flagged_businesses,
        flag_rate=percent(data.flagged_transactions, data.total_transactions),
        open_review_items=data.open_review_items,
        records_with_dq_issues=dq_repo.affected_records(db, batch_id=batch_id),
    )

    sectors = [
        CountItem(key=label, label=label, count=count, value=value or Decimal("0"))
        for label, count, value in data.sectors
    ]
    channels = [
        CountItem(key=label, label=label, count=count, value=value or Decimal("0"))
        for label, count, value in data.channels
    ]
    run = analysis_service.latest_run(db, batch)

    return DashboardSummary(
        dataset=DatasetInfo.model_validate(batch) if batch is not None else None,
        last_analysis=AnalysisRunOut.model_validate(run) if run is not None else None,
        generated_at=datetime.now(UTC),
        filters=filters,
        kpis=kpis,
        flags_by_rule=_count_items(data.flags_by_rule, RULE_TITLES),
        flags_by_severity=_count_items(data.flags_by_severity, _SEVERITY_LABELS),
        review_status=_count_items(data.review_status),
        sectors=sectors,
        flags_by_sector=_count_items(data.flags_by_sector),
        channels=channels,
    )


@router.get("/trends", response_model=DashboardTrends, summary="Transaction and flag trends")
def trends(
    filters: Annotated[DashboardFilters, Depends()],
    granularity: str = Query("month", pattern="^(day|week|month)$"),
    db: Session = Depends(get_db),
    _: User = Depends(require_any_role),
    batch: DatasetBatch | None = Depends(get_active_batch),
) -> DashboardTrends:
    batch_id, scope = _scope(batch, filters)
    resolved_granularity, points = dashboard_repo.trends(
        db, batch_id=batch_id, scope=scope, granularity=granularity
    )
    return DashboardTrends(
        granularity=resolved_granularity,
        points=[
            TrendPoint(
                period=period,
                transaction_count=count,
                transaction_value=value or Decimal("0"),
                flagged_transactions=flagged,
            )
            for period, count, value, flagged in points
        ],
    )
