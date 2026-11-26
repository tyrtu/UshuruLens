"""Data-quality finding queries and summaries."""

from __future__ import annotations

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from app.models.analysis import AnalysisRun
from app.models.data_quality import DataQualityFinding
from app.repositories.filters import DQ_SORT_FIELDS, DataQualityFilter
from app.utils.pagination import Page, paginate


def build_query(filters: DataQualityFilter, *, batch_id: int | None = None) -> Select:
    stmt = select(DataQualityFinding).join(
        AnalysisRun, DataQualityFinding.analysis_run_id == AnalysisRun.id
    )
    if batch_id is not None:
        stmt = stmt.where(AnalysisRun.dataset_batch_id == batch_id)

    if filters.check_code:
        stmt = stmt.where(DataQualityFinding.check_code == filters.check_code)
    if filters.severity:
        stmt = stmt.where(DataQualityFinding.severity == filters.severity)
    if filters.transaction_id is not None:
        stmt = stmt.where(DataQualityFinding.transaction_id == filters.transaction_id)
    if filters.business_id is not None:
        stmt = stmt.where(DataQualityFinding.business_id == filters.business_id)
    if filters.search:
        needle = f"%{filters.search.strip()}%"
        stmt = stmt.where(
            or_(
                DataQualityFinding.record_ref.ilike(needle),
                DataQualityFinding.message.ilike(needle),
            )
        )

    field = filters.sort if filters.sort in DQ_SORT_FIELDS else "check_code"
    column = {
        "check_code": DataQualityFinding.check_code,
        "severity": DataQualityFinding.severity,
        "record_ref": DataQualityFinding.record_ref,
        "id": DataQualityFinding.id,
    }[field]
    ordered = column.asc() if filters.order == "asc" else column.desc()
    return stmt.order_by(ordered, DataQualityFinding.id.asc())


def list_page(
    db: Session,
    filters: DataQualityFilter,
    *,
    batch_id: int | None,
    page: int,
    page_size: int,
) -> Page:
    return paginate(db, build_query(filters, batch_id=batch_id), page, page_size)


def iter_all(db: Session, filters: DataQualityFilter, *, batch_id: int | None, limit: int):
    return db.execute(build_query(filters, batch_id=batch_id).limit(limit)).scalars().all()


def count_by_check(db: Session, *, batch_id: int | None) -> dict[str, int]:
    stmt = (
        select(DataQualityFinding.check_code, func.count())
        .select_from(DataQualityFinding)
        .join(AnalysisRun, DataQualityFinding.analysis_run_id == AnalysisRun.id)
    )
    if batch_id is not None:
        stmt = stmt.where(AnalysisRun.dataset_batch_id == batch_id)
    stmt = stmt.group_by(DataQualityFinding.check_code)
    return {str(row[0]): int(row[1]) for row in db.execute(stmt)}


def affected_records(db: Session, *, batch_id: int | None) -> int:
    """Distinct records (by synthetic reference) with at least one DQ finding."""
    stmt = (
        select(func.count(func.distinct(DataQualityFinding.record_ref)))
        .select_from(DataQualityFinding)
        .join(AnalysisRun, DataQualityFinding.analysis_run_id == AnalysisRun.id)
    )
    if batch_id is not None:
        stmt = stmt.where(AnalysisRun.dataset_batch_id == batch_id)
    return int(db.execute(stmt).scalar_one() or 0)


def affected_records_by_check(db: Session, *, batch_id: int | None) -> dict[str, int]:
    """Distinct affected records per check code."""
    stmt = (
        select(
            DataQualityFinding.check_code,
            func.count(func.distinct(DataQualityFinding.record_ref)),
        )
        .select_from(DataQualityFinding)
        .join(AnalysisRun, DataQualityFinding.analysis_run_id == AnalysisRun.id)
    )
    if batch_id is not None:
        stmt = stmt.where(AnalysisRun.dataset_batch_id == batch_id)
    stmt = stmt.group_by(DataQualityFinding.check_code)
    return {str(row[0]): int(row[1]) for row in db.execute(stmt)}


def total_findings(db: Session, *, batch_id: int | None) -> int:
    stmt = (
        select(func.count())
        .select_from(DataQualityFinding)
        .join(AnalysisRun, DataQualityFinding.analysis_run_id == AnalysisRun.id)
    )
    if batch_id is not None:
        stmt = stmt.where(AnalysisRun.dataset_batch_id == batch_id)
    return int(db.execute(stmt).scalar_one() or 0)


def for_transaction(db: Session, transaction_id: int) -> list[DataQualityFinding]:
    return list(
        db.execute(
            select(DataQualityFinding)
            .where(DataQualityFinding.transaction_id == transaction_id)
            .order_by(DataQualityFinding.check_code)
        )
        .scalars()
        .all()
    )


def for_business(db: Session, business_id: int, *, limit: int = 20) -> list[DataQualityFinding]:
    """Findings raised against a business (directly or via one of its transactions)."""
    return list(
        db.execute(
            select(DataQualityFinding)
            .where(DataQualityFinding.business_id == business_id)
            .order_by(DataQualityFinding.check_code)
            .limit(limit)
        )
        .scalars()
        .all()
    )
