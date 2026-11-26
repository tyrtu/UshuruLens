"""Audit-log read endpoint (admin only; the log itself is append-only)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.common import paginated
from app.core.deps import require_admin
from app.db.session import get_db
from app.models.user import User
from app.repositories import audit as audit_repo
from app.repositories.filters import AuditFilter
from app.schemas import AuditLogOut, Paginated
from app.utils.pagination import normalise

router = APIRouter(prefix="/audit-log", tags=["audit"])


@router.get("", response_model=Paginated[AuditLogOut], summary="List audit-log entries")
def list_audit(
    filters: Annotated[AuditFilter, Depends()],
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> Paginated[AuditLogOut]:
    page, page_size = normalise(page, page_size)
    result = audit_repo.list_page(db, filters, page=page, page_size=page_size)
    return paginated(result, [AuditLogOut.model_validate(e) for e in result.items])
