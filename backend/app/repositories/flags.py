"""Flag queries (filtering, sorting, search, pagination) used by lists and exports."""

from __future__ import annotations

from sqlalchemy import Select, and_, case, func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.enums import Severity
from app.models.business import Business
from app.models.flag import Flag, FlagRuleMatch
from app.models.review import ReviewEvent
from app.models.transaction import Transaction
from app.models.user import User
from app.repositories.filters import FLAG_SORT_FIELDS, FlagFilter, sector_condition
from app.repositories.transactions import day_end, day_start
from app.utils.pagination import Page, paginate

# Business-scope flags have no single transaction date; fall back to when the flag was raised.
_RECORD_DATE = func.coalesce(Transaction.occurred_at, Flag.created_at)
_SEVERITY_RANK = case(
    (Flag.severity == Severity.HIGH, 3),
    (Flag.severity == Severity.MEDIUM, 2),
    else_=1,
)


def build_query(filters: FlagFilter, *, batch_id: int | None = None) -> Select:
    stmt = (
        select(Flag)
        .outerjoin(Transaction, Flag.transaction_id == Transaction.id)
        .outerjoin(Business, Flag.business_id == Business.id)
    )

    if batch_id is not None:
        # Transaction-scope flags belong to the batch of their transaction; business-scope
        # flags have no transaction, so they are scoped by their owning business instead.
        stmt = stmt.where(
            or_(
                Transaction.dataset_batch_id == batch_id,
                and_(
                    Flag.transaction_id.is_(None),
                    Business.dataset_batch_id == batch_id,
                ),
            )
        )

    if filters.only_current:
        stmt = stmt.where(Flag.is_current.is_(True))
    if filters.search:
        needle = f"%{filters.search.strip()}%"
        stmt = stmt.where(
            or_(
                Flag.public_id.ilike(needle),
                Flag.title.ilike(needle),
                Transaction.transaction_ref.ilike(needle),
                Business.business_ref.ilike(needle),
                Business.name.ilike(needle),
            )
        )
    if filters.severity:
        stmt = stmt.where(Flag.severity == filters.severity)
    if filters.status:
        stmt = stmt.where(Flag.status == filters.status)
    if filters.statuses:
        stmt = stmt.where(Flag.status.in_(filters.statuses))
    if filters.outcome:
        stmt = stmt.where(Flag.outcome == filters.outcome)
    if filters.rule_code:
        stmt = stmt.where(Flag.primary_rule_code == filters.rule_code)
    if filters.scope:
        stmt = stmt.where(Flag.scope == filters.scope)
    if filters.sector:
        stmt = stmt.where(sector_condition(Business.sector, filters.sector))
    if filters.county:
        stmt = stmt.where(Business.county == filters.county)
    if filters.business_id is not None:
        stmt = stmt.where(Flag.business_id == filters.business_id)
    if filters.transaction_id is not None:
        stmt = stmt.where(Flag.transaction_id == filters.transaction_id)
    if filters.assigned_to:
        stmt = stmt.join(User, Flag.assigned_to_user_id == User.id).where(
            User.username == filters.assigned_to
        )
    if filters.unassigned is True:
        stmt = stmt.where(Flag.assigned_to_user_id.is_(None))
    elif filters.unassigned is False:
        stmt = stmt.where(Flag.assigned_to_user_id.is_not(None))
    if filters.date_from is not None:
        stmt = stmt.where(day_start(filters.date_from) <= _RECORD_DATE)
    if filters.date_to is not None:
        stmt = stmt.where(day_end(filters.date_to) > _RECORD_DATE)

    return _apply_sort(stmt, filters)


def _apply_sort(stmt: Select, filters: FlagFilter) -> Select:
    field = filters.sort if filters.sort in FLAG_SORT_FIELDS else "created_at"
    column = {
        "created_at": Flag.created_at,
        "severity": _SEVERITY_RANK,
        "occurred_at": _RECORD_DATE,
        "amount": func.coalesce(Transaction.amount, 0),
        "public_id": Flag.public_id,
        "id": Flag.id,
    }[field]
    ordered = column.asc() if filters.order == "asc" else column.desc()
    return stmt.order_by(ordered, Flag.id.asc())


def list_page(
    db: Session, filters: FlagFilter, *, batch_id: int | None, page: int, page_size: int
) -> Page:
    return paginate(
        db,
        build_query(filters, batch_id=batch_id),
        page,
        page_size,
        options=(
            joinedload(Flag.transaction),
            joinedload(Flag.business),
            joinedload(Flag.assigned_to),
            joinedload(Flag.resolved_by),
        ),
    )


def iter_all(db: Session, filters: FlagFilter, *, batch_id: int | None, limit: int):
    stmt = (
        build_query(filters, batch_id=batch_id)
        .limit(limit)
        .options(
            joinedload(Flag.transaction),
            joinedload(Flag.business),
            joinedload(Flag.assigned_to),
            joinedload(Flag.resolved_by),
        )
    )
    return db.execute(stmt).unique().scalars().all()


def get_by_public_id(db: Session, public_id: str) -> Flag | None:
    return (
        db.execute(
            select(Flag)
            .options(
                joinedload(Flag.transaction).joinedload(Transaction.business),
                joinedload(Flag.business),
                joinedload(Flag.assigned_to),
                joinedload(Flag.resolved_by),
                selectinload(Flag.rule_matches),
                selectinload(Flag.review_events).joinedload(ReviewEvent.actor),
            )
            .where(Flag.public_id == public_id)
        )
        .unique()
        .scalars()
        .first()
    )


def rule_matches_for(db: Session, flag_id: int) -> list[FlagRuleMatch]:
    return list(
        db.execute(
            select(FlagRuleMatch)
            .where(FlagRuleMatch.flag_id == flag_id)
            .order_by(FlagRuleMatch.rule_code)
        )
        .scalars()
        .all()
    )


def count_by_status(db: Session, *, batch_id: int | None) -> dict[str, int]:
    stmt = select(Flag.status, func.count()).select_from(Flag)
    if batch_id is not None:
        stmt = stmt.join(Transaction, Flag.transaction_id == Transaction.id, isouter=True)
        stmt = stmt.where(
            or_(Transaction.dataset_batch_id == batch_id, Flag.transaction_id.is_(None))
        )
    stmt = stmt.where(Flag.is_current.is_(True)).group_by(Flag.status)
    return {
        str(row[0].value if hasattr(row[0], "value") else row[0]): int(row[1])
        for row in db.execute(stmt)
    }


def count_by_rule(db: Session, *, batch_id: int | None) -> dict[str, int]:
    stmt = select(Flag.primary_rule_code, func.count()).select_from(Flag)
    if batch_id is not None:
        stmt = stmt.join(Transaction, Flag.transaction_id == Transaction.id, isouter=True)
        stmt = stmt.where(
            or_(Transaction.dataset_batch_id == batch_id, Flag.transaction_id.is_(None))
        )
    stmt = stmt.where(Flag.is_current.is_(True)).group_by(Flag.primary_rule_code)
    return {str(row[0]): int(row[1]) for row in db.execute(stmt)}
