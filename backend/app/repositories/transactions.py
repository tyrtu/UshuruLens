"""Transaction queries (filtering, sorting, searching, pagination)."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import Select, exists, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.models.business import Business
from app.models.flag import Flag
from app.models.transaction import Transaction
from app.repositories.filters import TRANSACTION_SORT_FIELDS, TransactionFilter, sector_condition
from app.utils.pagination import Page, paginate


def day_start(value: date) -> datetime:
    return datetime.combine(value, time.min, tzinfo=UTC)


def day_end(value: date) -> datetime:
    return datetime.combine(value + timedelta(days=1), time.min, tzinfo=UTC)


def _flag_condition(*conditions):
    return exists(
        select(Flag.id).where(
            Flag.transaction_id == Transaction.id,
            Flag.is_current.is_(True),
            *conditions,
        )
    )


def build_query(filters: TransactionFilter, *, batch_id: int | None = None) -> Select:
    """Build the filtered transaction query (business joined for search/sort)."""
    stmt = select(Transaction).join(Business, Transaction.business_id == Business.id)

    if batch_id is not None:
        stmt = stmt.where(Transaction.dataset_batch_id == batch_id)

    if filters.search:
        needle = f"%{filters.search.strip()}%"
        stmt = stmt.where(
            or_(
                Transaction.transaction_ref.ilike(needle),
                Transaction.external_ref.ilike(needle),
                Business.name.ilike(needle),
                Business.business_ref.ilike(needle),
            )
        )
    if filters.sector:
        stmt = stmt.where(sector_condition(Transaction.sector, filters.sector))
    if filters.county:
        stmt = stmt.where(Business.county == filters.county)
    if filters.payment_channel:
        stmt = stmt.where(Transaction.payment_channel == filters.payment_channel)
    if filters.status:
        stmt = stmt.where(Transaction.status == filters.status)
    if filters.business_id is not None:
        stmt = stmt.where(Transaction.business_id == filters.business_id)
    if filters.date_from is not None:
        stmt = stmt.where(Transaction.occurred_at >= day_start(filters.date_from))
    if filters.date_to is not None:
        stmt = stmt.where(Transaction.occurred_at < day_end(filters.date_to))
    if filters.amount_min is not None:
        stmt = stmt.where(Transaction.amount >= filters.amount_min)
    if filters.amount_max is not None:
        stmt = stmt.where(Transaction.amount <= filters.amount_max)

    if filters.flagged is True:
        stmt = stmt.where(_flag_condition())
    elif filters.flagged is False:
        stmt = stmt.where(~_flag_condition())

    if filters.flag_status:
        stmt = stmt.where(_flag_condition(Flag.status == filters.flag_status))
    if filters.rule_code:
        stmt = stmt.where(_flag_condition(Flag.primary_rule_code == filters.rule_code))
    if filters.severity:
        stmt = stmt.where(_flag_condition(Flag.severity == filters.severity))

    return _apply_sort(stmt, filters)


def _apply_sort(stmt: Select, filters: TransactionFilter) -> Select:
    field = filters.sort if filters.sort in TRANSACTION_SORT_FIELDS else "occurred_at"
    column = {
        "occurred_at": Transaction.occurred_at,
        "amount": Transaction.amount,
        "declared_amount": Transaction.declared_amount,
        "transaction_ref": Transaction.transaction_ref,
        "business_name": Business.name,
        "id": Transaction.id,
    }[field]
    ordered = column.asc() if filters.order == "asc" else column.desc()
    # Stable secondary order so pagination never shuffles equal keys.
    return stmt.order_by(ordered, Transaction.id.asc())


def list_page(
    db: Session,
    filters: TransactionFilter,
    *,
    batch_id: int | None,
    page: int,
    page_size: int,
) -> Page:
    stmt = build_query(filters, batch_id=batch_id)
    # Eager-load the business so list rows never trigger a lazy load per row.
    return paginate(db, stmt, page, page_size, options=(joinedload(Transaction.business),))


def iter_all(db: Session, filters: TransactionFilter, *, batch_id: int | None, limit: int):
    """Stream rows for export, capped by ``limit`` (bounded, no unbounded scans)."""
    stmt = build_query(filters, batch_id=batch_id).limit(limit)
    return db.execute(stmt.options(joinedload(Transaction.business))).scalars().all()


def get_by_id(db: Session, transaction_id: int) -> Transaction | None:
    return (
        db.execute(
            select(Transaction)
            .options(joinedload(Transaction.business))
            .where(Transaction.id == transaction_id)
        )
        .scalars()
        .first()
    )


def get_by_ref(db: Session, transaction_ref: str) -> Transaction | None:
    return (
        db.execute(
            select(Transaction)
            .options(joinedload(Transaction.business))
            .where(Transaction.transaction_ref == transaction_ref)
        )
        .scalars()
        .first()
    )


def flags_for_transactions(db: Session, transaction_ids: list[int]) -> dict[int, list[Flag]]:
    """Fetch current flags for a set of transactions (avoids N+1).

    Ids are looked up in chunks so the ``IN (...)`` clause stays within the placeholder
    limit of every supported engine (exports can pass many ids).
    """
    if not transaction_ids:
        return {}
    grouped: dict[int, list[Flag]] = {}
    chunk_size = 500
    for start in range(0, len(transaction_ids), chunk_size):
        chunk = transaction_ids[start : start + chunk_size]
        rows = (
            db.execute(
                select(Flag).where(Flag.transaction_id.in_(chunk), Flag.is_current.is_(True))
            )
            .scalars()
            .all()
        )
        for flag in rows:
            grouped.setdefault(flag.transaction_id, []).append(flag)
    return grouped


def aggregate_value(db: Session, *, batch_id: int | None) -> tuple[int, object]:
    """Return (count, total amount) for the batch (used by dashboards/exports)."""
    stmt = select(func.count(), func.coalesce(func.sum(Transaction.amount), 0)).select_from(
        Transaction
    )
    if batch_id is not None:
        stmt = stmt.where(Transaction.dataset_batch_id == batch_id)
    row = db.execute(stmt).one()
    return int(row[0]), row[1]
