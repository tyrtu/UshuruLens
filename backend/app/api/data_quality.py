"""Data-quality summary and findings endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.common import paginated
from app.api.deps import get_active_batch
from app.core.constants import DQ_CHECK_ORDER, DQ_CHECKS
from app.core.deps import require_any_role
from app.db.session import get_db
from app.models.dataset import DatasetBatch
from app.models.user import User
from app.repositories import data_quality as dq_repo
from app.repositories import transactions as txn_repo
from app.repositories.filters import DataQualityFilter
from app.schemas import (
    DQCheckDefinition,
    DQCheckSummary,
    DQFindingOut,
    DQSummary,
    Paginated,
)
from app.utils.pagination import normalise

router = APIRouter(prefix="/data-quality", tags=["data-quality"])


def _definitions() -> list[DQCheckDefinition]:
    return [
        DQCheckDefinition(
            code=code,
            name=DQ_CHECKS[code]["name"],
            description=DQ_CHECKS[code]["description"],
            severity=DQ_CHECKS[code]["severity"],
            remediation_hint=DQ_CHECKS[code]["remediation_hint"],
        )
        for code in DQ_CHECK_ORDER
    ]


@router.get("/summary", response_model=DQSummary, summary="Data-quality summary by check")
def summary(
    db: Session = Depends(get_db),
    _: User = Depends(require_any_role),
    batch: DatasetBatch | None = Depends(get_active_batch),
) -> DQSummary:
    batch_id = batch.id if batch is not None else None
    counts = dq_repo.count_by_check(db, batch_id=batch_id)
    affected = dq_repo.affected_records_by_check(db, batch_id=batch_id)
    records_checked, _total_value = txn_repo.aggregate_value(db, batch_id=batch_id)

    checks = [
        DQCheckSummary(
            code=code,
            name=DQ_CHECKS[code]["name"],
            severity=DQ_CHECKS[code]["severity"],
            description=DQ_CHECKS[code]["description"],
            remediation_hint=DQ_CHECKS[code]["remediation_hint"],
            finding_count=counts.get(code, 0),
            affected_records=affected.get(code, 0),
        )
        for code in DQ_CHECK_ORDER
    ]

    return DQSummary(
        records_checked=records_checked,
        records_with_issues=dq_repo.affected_records(db, batch_id=batch_id),
        total_findings=dq_repo.total_findings(db, batch_id=batch_id),
        checks=checks,
        definitions=_definitions(),
    )


@router.get(
    "/findings", response_model=Paginated[DQFindingOut], summary="List data-quality findings"
)
def findings(
    filters: Annotated[DataQualityFilter, Depends()],
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(require_any_role),
    batch: DatasetBatch | None = Depends(get_active_batch),
) -> Paginated[DQFindingOut]:
    page, page_size = normalise(page, page_size)
    result = dq_repo.list_page(
        db,
        filters,
        batch_id=batch.id if batch is not None else None,
        page=page,
        page_size=page_size,
    )
    return paginated(result, [DQFindingOut.model_validate(f) for f in result.items])
