"""Business directory queries (search, filter, sort, pagination) and profile aggregates."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import Select, case, func, or_, select
from sqlalchemy.orm import Session

from app.core.enums import ReviewStatus, Severity
from app.models.business import Business
from app.models.flag import Flag
from app.models.transaction import Transaction
from app.repositories.filters import BUSINESS_SORT_FIELDS, BusinessFilter, sector_condition
from app.utils.pagination import Page, paginate

# Review statuses that count as "still open" for the profile's open-indicator KPI.
_OPEN_STATUSES = (ReviewStatus.OPEN.value, ReviewStatus.IN_REVIEW.value)
# Severity is stored as text, so order by an explicit rank rather than alphabetically.
_SEVERITY_RANK = case(
    (Flag.severity == Severity.HIGH, 3),
    (Flag.severity == Severity.MEDIUM, 2),
    else_=1,
)


def build_query(filters: BusinessFilter, *, batch_id: int | None = None) -> Select:
    stmt = select(Business)

    if batch_id is not None:
        stmt = stmt.where(Business.dataset_batch_id == batch_id)

    if filters.search:
        needle = f"%{filters.search.strip()}%"
        stmt = stmt.where(
            or_(
                Business.name.ilike(needle),
                Business.business_ref.ilike(needle),
                Business.county.ilike(needle),
            )
        )
    if filters.sector:
        stmt = stmt.where(sector_condition(Business.sector, filters.sector))
    if filters.county:
        stmt = stmt.where(Business.county == filters.county)
    if filters.size_category:
        stmt = stmt.where(Business.size_category == filters.size_category)
    if filters.status:
        stmt = stmt.where(Business.status == filters.status)

    return _apply_sort(stmt, filters)


def _apply_sort(stmt: Select, filters: BusinessFilter) -> Select:
    field = filters.sort if filters.sort in BUSINESS_SORT_FIELDS else "name"
    column = {
        "name": Business.name,
        "business_ref": Business.business_ref,
        "county": Business.county,
        "sector": Business.sector,
        "registered_on": Business.registered_on,
        "id": Business.id,
    }[field]
    ordered = column.asc() if filters.order == "asc" else column.desc()
    # Stable secondary order so pagination never shuffles equal keys.
    return stmt.order_by(ordered, Business.id.asc())


def list_page(
    db: Session,
    filters: BusinessFilter,
    *,
    batch_id: int | None,
    page: int,
    page_size: int,
) -> Page:
    return paginate(db, build_query(filters, batch_id=batch_id), page, page_size)


def get_by_id(db: Session, business_id: int) -> Business | None:
    return db.get(Business, business_id)


def indicators_for_business(db: Session, business_id: int, *, limit: int = 20) -> list[Flag]:
    """Current indicators raised against a business (transaction- and business-scope)."""
    return list(
        db.execute(
            select(Flag)
            .where(Flag.business_id == business_id, Flag.is_current.is_(True))
            .order_by(_SEVERITY_RANK.desc(), Flag.created_at.desc())
            .limit(limit)
        )
        .scalars()
        .all()
    )


def recent_transactions(db: Session, business_id: int, *, limit: int = 10) -> list[Transaction]:
    return list(
        db.execute(
            select(Transaction)
            .where(Transaction.business_id == business_id)
            .order_by(Transaction.occurred_at.desc(), Transaction.id.desc())
            .limit(limit)
        )
        .scalars()
        .all()
    )


def aggregates_for(db: Session, business_ids: list[int]) -> dict[int, dict[str, object]]:
    """Roll up transaction counts/value and indicator counts for a set of businesses.

    Done in two grouped queries for the whole page instead of per-row lookups, so a
    paginated directory never triggers an N+1.
    """
    if not business_ids:
        return {}

    result: dict[int, dict[str, object]] = {
        business_id: {
            "transaction_count": 0,
            "total_value": Decimal("0.00"),
            "indicator_count": 0,
        }
        for business_id in business_ids
    }

    txn_rows = db.execute(
        select(
            Transaction.business_id,
            func.count(Transaction.id),
            func.coalesce(func.sum(Transaction.amount), 0),
        )
        .where(Transaction.business_id.in_(business_ids))
        .group_by(Transaction.business_id)
    ).all()
    for business_id, count, total in txn_rows:
        entry = result[business_id]
        entry["transaction_count"] = int(count)
        entry["total_value"] = Decimal(total or 0)

    flag_rows = db.execute(
        select(Flag.business_id, func.count(Flag.id))
        .where(Flag.business_id.in_(business_ids), Flag.is_current.is_(True))
        .group_by(Flag.business_id)
    ).all()
    for business_id, count in flag_rows:
        result[business_id]["indicator_count"] = int(count)

    return result


def stats_for_business(db: Session, business_id: int) -> dict[str, object]:
    """Profile-level aggregates for a single business."""
    txn_row = db.execute(
        select(
            func.count(Transaction.id),
            func.coalesce(func.sum(Transaction.amount), 0),
            func.min(Transaction.occurred_at),
            func.max(Transaction.occurred_at),
        ).where(Transaction.business_id == business_id)
    ).one()

    transaction_count = int(txn_row[0] or 0)
    total_value = Decimal(txn_row[1] or 0)
    # Derive the average from the (KES-converted) total rather than func.avg: on SQLite money is
    # stored as integer cents and AVG() bypasses the MoneyType conversion, so it would return
    # cents (≈100× the real value). total_value is already converted, so the ratio is correct.
    average_transaction = (
        (total_value / transaction_count).quantize(Decimal("0.01"))
        if transaction_count
        else Decimal("0.00")
    )

    indicator_count = int(
        db.execute(
            select(func.count(Flag.id)).where(
                Flag.business_id == business_id, Flag.is_current.is_(True)
            )
        ).scalar_one()
        or 0
    )
    open_count = int(
        db.execute(
            select(func.count(Flag.id)).where(
                Flag.business_id == business_id,
                Flag.is_current.is_(True),
                Flag.status.in_(_OPEN_STATUSES),
            )
        ).scalar_one()
        or 0
    )
    flagged_txn_count = int(
        db.execute(
            select(func.count(func.distinct(Flag.transaction_id))).where(
                Flag.business_id == business_id,
                Flag.is_current.is_(True),
                Flag.transaction_id.is_not(None),
            )
        ).scalar_one()
        or 0
    )

    return {
        "transaction_count": transaction_count,
        "total_value": total_value,
        "average_transaction": average_transaction,
        "first_transaction_at": txn_row[2],
        "last_transaction_at": txn_row[3],
        "indicator_count": indicator_count,
        "open_indicator_count": open_count,
        "resolved_indicator_count": indicator_count - open_count,
        "flagged_transaction_count": flagged_txn_count,
    }


def activity_by_month(db: Session, business_id: int) -> list[tuple[str, int, object]]:
    """Monthly transaction count and value for a business, oldest first."""
    dialect = db.get_bind().dialect.name
    period = (
        func.strftime("%Y-%m", Transaction.occurred_at)
        if dialect == "sqlite"
        else func.to_char(Transaction.occurred_at, "YYYY-MM")
    )
    rows = db.execute(
        select(
            period.label("period"),
            func.count(Transaction.id),
            func.coalesce(func.sum(Transaction.amount), 0),
        )
        .where(Transaction.business_id == business_id)
        .group_by(period)
        .order_by(period)
    ).all()
    return [(str(row[0]), int(row[1]), row[2] or 0) for row in rows if row[0] is not None]


def simulated_identifier(business_ref: str) -> str:
    """Deterministic synthetic identifier derived from the business reference."""
    digits = "".join(ch for ch in business_ref if ch.isdigit())
    if not digits:
        return f"SIM-KE-{business_ref}"
    return f"SIM-KE-{digits.zfill(5)}"


def as_utc(value: datetime | None) -> datetime | None:
    """Treat naive datetimes (SQLite) as UTC so responses are timezone-consistent."""
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=UTC)
