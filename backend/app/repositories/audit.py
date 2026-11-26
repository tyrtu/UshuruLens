"""Audit-log queries (append-only; read-only in the API)."""

from __future__ import annotations

from sqlalchemy import Select, or_, select
from sqlalchemy.orm import Session

from app.models.audit import AuditLog
from app.repositories.filters import AUDIT_SORT_FIELDS, AuditFilter
from app.repositories.transactions import day_end, day_start
from app.utils.pagination import Page, paginate


def build_query(filters: AuditFilter) -> Select:
    stmt = select(AuditLog)
    if filters.action:
        stmt = stmt.where(AuditLog.action == filters.action)
    if filters.actor_username:
        stmt = stmt.where(AuditLog.actor_username == filters.actor_username)
    if filters.target_type:
        stmt = stmt.where(AuditLog.target_type == filters.target_type)
    if filters.search:
        needle = f"%{filters.search.strip()}%"
        stmt = stmt.where(
            or_(
                AuditLog.action.ilike(needle),
                AuditLog.actor_username.ilike(needle),
                AuditLog.target_id.ilike(needle),
            )
        )
    if filters.date_from is not None:
        stmt = stmt.where(AuditLog.created_at >= day_start(filters.date_from))
    if filters.date_to is not None:
        stmt = stmt.where(AuditLog.created_at < day_end(filters.date_to))

    field = filters.sort if filters.sort in AUDIT_SORT_FIELDS else "created_at"
    column = {
        "created_at": AuditLog.created_at,
        "action": AuditLog.action,
        "actor_username": AuditLog.actor_username,
        "id": AuditLog.id,
    }[field]
    ordered = column.asc() if filters.order == "asc" else column.desc()
    return stmt.order_by(ordered, AuditLog.id.asc())


def list_page(db: Session, filters: AuditFilter, *, page: int, page_size: int) -> Page:
    return paginate(db, build_query(filters), page, page_size)


def distinct_actions(db: Session) -> list[str]:
    return sorted(str(row[0]) for row in db.execute(select(AuditLog.action).distinct()).all())
