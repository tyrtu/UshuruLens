"""Dashboard aggregation queries.

Filter semantics (also documented in ``docs/API.md``):

* transaction metrics honour ``date_from`` / ``date_to`` / ``sector`` / ``county``;
* flag metrics honour ``flag_status`` plus the same scope filters;
* date filters compare against the record date, falling back to the flag's creation time for
  business-scope flags (which describe a period rather than a single transaction).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from app.models.business import Business
from app.models.flag import Flag
from app.models.transaction import Transaction
from app.repositories.filters import sector_condition
from app.repositories.transactions import day_end, day_start


@dataclass(slots=True)
class DashboardScope:
    date_from: date | None = None
    date_to: date | None = None
    sector: str | None = None
    county: str | None = None
    flag_status: str | None = None


@dataclass(slots=True)
class DashboardData:
    total_businesses: int = 0
    total_transactions: int = 0
    total_value: object = 0
    flagged_transactions: int = 0
    flagged_businesses: int = 0
    open_review_items: int = 0
    flags_by_rule: list[tuple[str, int]] = field(default_factory=list)
    flags_by_severity: list[tuple[str, int]] = field(default_factory=list)
    review_status: list[tuple[str, int]] = field(default_factory=list)
    sectors: list[tuple[str, int, object]] = field(default_factory=list)
    flags_by_sector: list[tuple[str, int]] = field(default_factory=list)
    channels: list[tuple[str, int, object]] = field(default_factory=list)


# --------------------------------------------------------------------------- #
# Condition builders
# --------------------------------------------------------------------------- #
def _txn_conditions(scope: DashboardScope) -> list:
    conditions = []
    if scope.date_from is not None:
        conditions.append(Transaction.occurred_at >= day_start(scope.date_from))
    if scope.date_to is not None:
        conditions.append(Transaction.occurred_at < day_end(scope.date_to))
    if scope.sector:
        conditions.append(sector_condition(Transaction.sector, scope.sector))
    if scope.county:
        conditions.append(Business.county == scope.county)
    return conditions


def _flag_conditions(scope: DashboardScope) -> list:
    conditions = [Flag.is_current.is_(True)]
    if scope.flag_status:
        conditions.append(Flag.status == scope.flag_status)
    if scope.sector:
        conditions.append(sector_condition(Business.sector, scope.sector))
    if scope.county:
        conditions.append(Business.county == scope.county)
    if scope.date_from is not None or scope.date_to is not None:
        record_date = func.coalesce(Transaction.occurred_at, Flag.created_at)
        bounds = []
        if scope.date_from is not None:
            bounds.append(record_date >= day_start(scope.date_from))
        if scope.date_to is not None:
            bounds.append(record_date < day_end(scope.date_to))
        # Business-scope flags have no single record date; never drop them on a date filter.
        conditions.append(or_(Flag.transaction_id.is_(None), *bounds))
    return conditions


def _txn_select(batch_id: int | None, scope: DashboardScope, *columns) -> Select:
    stmt = (
        select(*columns)
        .select_from(Transaction)
        .join(Business, Transaction.business_id == Business.id)
    )
    if batch_id is not None:
        stmt = stmt.where(Transaction.dataset_batch_id == batch_id)
    return stmt.where(*_txn_conditions(scope))


def _flag_select(scope: DashboardScope, batch_id: int | None, *columns) -> Select:
    stmt = (
        select(*columns)
        .select_from(Flag)
        .outerjoin(Transaction, Flag.transaction_id == Transaction.id)
        .outerjoin(Business, Flag.business_id == Business.id)
        .where(*_flag_conditions(scope))
    )
    if batch_id is not None:
        # Every flag carries a business_id, so business ownership scopes both flag scopes.
        stmt = stmt.where(Business.dataset_batch_id == batch_id)
    return stmt


# --------------------------------------------------------------------------- #
# Aggregation
# --------------------------------------------------------------------------- #
def collect(db: Session, *, batch_id: int | None, scope: DashboardScope) -> DashboardData:
    data = DashboardData()

    biz_stmt = select(func.count()).select_from(Business)
    if batch_id is not None:
        biz_stmt = biz_stmt.where(Business.dataset_batch_id == batch_id)
    if scope.sector:
        biz_stmt = biz_stmt.where(
            Business.id.in_(_txn_select(batch_id, scope, Transaction.business_id).distinct())
        )
    if scope.county:
        biz_stmt = biz_stmt.where(Business.county == scope.county)
    data.total_businesses = int(db.execute(biz_stmt).scalar_one() or 0)

    total_txns, total_value = db.execute(
        _txn_select(
            batch_id,
            scope,
            func.count(Transaction.id),
            func.coalesce(func.sum(Transaction.amount), 0),
        )
    ).one()
    data.total_transactions = int(total_txns or 0)
    data.total_value = total_value or 0

    scoped_txn_ids = _txn_select(batch_id, scope, Transaction.id)
    data.flagged_transactions = int(
        db.execute(
            select(func.count(func.distinct(Flag.transaction_id)))
            .select_from(Flag)
            .where(Flag.is_current.is_(True), Flag.transaction_id.in_(scoped_txn_ids))
        ).scalar_one()
        or 0
    )

    data.flagged_businesses = int(
        db.execute(
            _flag_select(scope, batch_id, func.count(func.distinct(Flag.business_id)))
        ).scalar_one()
        or 0
    )
    data.open_review_items = int(
        db.execute(
            _flag_select(scope, batch_id, func.count()).where(Flag.status == "OPEN")
        ).scalar_one()
        or 0
    )

    # NOTE: SQLAlchemy does not infer GROUP BY, so every grouped aggregation states it.
    data.flags_by_rule = _grouped(
        db,
        _flag_select(scope, batch_id, Flag.primary_rule_code, func.count()).group_by(
            Flag.primary_rule_code
        ),
    )
    data.flags_by_severity = _grouped(
        db,
        _flag_select(scope, batch_id, Flag.severity, func.count()).group_by(Flag.severity),
    )
    data.review_status = _grouped(
        db, _flag_select(scope, batch_id, Flag.status, func.count()).group_by(Flag.status)
    )
    data.flags_by_sector = _labelled(
        db,
        _flag_select(scope, batch_id, Business.sector, func.count()).group_by(Business.sector),
    )

    data.sectors = [
        (label, count, value)
        for label, count, value in _labelled_with_value(
            db,
            _txn_select(
                batch_id,
                scope,
                Business.sector,
                func.count(Transaction.id),
                func.coalesce(func.sum(Transaction.amount), 0),
            ).group_by(Business.sector),
        )
    ]
    data.channels = _labelled_with_value(
        db,
        _txn_select(
            batch_id,
            scope,
            Transaction.payment_channel,
            func.count(Transaction.id),
            func.coalesce(func.sum(Transaction.amount), 0),
        ).group_by(Transaction.payment_channel),
    )
    return data


def _label(value) -> str:
    if value is None:
        return "Unspecified"
    return str(value.value if hasattr(value, "value") else value)


def _grouped(db: Session, stmt: Select) -> list[tuple[str, int]]:
    return [
        (_label(value), int(count))
        for value, count in db.execute(stmt.order_by(func.count().desc())).all()
    ]


def _labelled(db: Session, stmt: Select) -> list[tuple[str, int]]:
    return _grouped(db, stmt)


def _labelled_with_value(db: Session, stmt: Select) -> list[tuple[str, int, object]]:
    return [
        (_label(value), int(count), total or 0)
        for value, count, total in db.execute(stmt.order_by(func.count().desc())).all()
    ]


# --------------------------------------------------------------------------- #
# Trends
# --------------------------------------------------------------------------- #
def _period_expr(db: Session, granularity: str, column=None):
    column = column if column is not None else Transaction.occurred_at
    dialect = db.get_bind().dialect.name
    if granularity == "day":
        return (
            func.strftime("%Y-%m-%d", column)
            if dialect == "sqlite"
            else func.to_char(column, "YYYY-MM-DD")
        )
    if granularity == "week":
        return (
            func.strftime("%Y-W%W", column)
            if dialect == "sqlite"
            else func.to_char(column, 'IYYY-"W"IW')
        )
    return (
        func.strftime("%Y-%m", column) if dialect == "sqlite" else func.to_char(column, "YYYY-MM")
    )


def trends(
    db: Session,
    *,
    batch_id: int | None,
    scope: DashboardScope,
    granularity: str = "month",
) -> tuple[str, list[tuple[str, int, object, int]]]:
    """Return ``(granularity, [(period, txn_count, txn_value, flagged_count)])``."""
    if granularity not in {"day", "week", "month"}:
        granularity = "month"

    period = _period_expr(db, granularity)
    rows = db.execute(
        _txn_select(
            batch_id,
            scope,
            period.label("period"),
            func.count(Transaction.id),
            func.coalesce(func.sum(Transaction.amount), 0),
        )
        .group_by(period)
        .order_by(period)
    ).all()

    flag_period = _period_expr(
        db, granularity, column=func.coalesce(Transaction.occurred_at, Flag.created_at)
    )
    flag_rows = {
        _label(row[0]): int(row[1])
        for row in db.execute(
            _flag_select(scope, batch_id, flag_period, func.count(func.distinct(Flag.id)))
            .where(flag_period.is_not(None))
            .group_by(flag_period)
        ).all()
        if row[0] is not None
    }

    points = [
        (str(period_value), int(count), value or 0, flag_rows.get(str(period_value), 0))
        for period_value, count, value in rows
        if period_value is not None
    ]
    return granularity, points
