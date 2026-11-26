"""Flag listing, detail and the human review workflow endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.common import paginated
from app.api.deps import get_active_batch
from app.api.serializers import flag_detail, flag_list_item
from app.core.deps import get_client_ip, require_any_role
from app.core.errors import not_found
from app.db.session import get_db
from app.models.dataset import DatasetBatch
from app.models.flag import Flag
from app.models.user import User
from app.repositories import flags as flags_repo
from app.repositories.filters import FlagFilter
from app.schemas import (
    AssignRequest,
    DismissRequest,
    FlagDetail,
    FlagListItem,
    OutcomeRequest,
    Paginated,
    ReopenRequest,
    ResolveRequest,
    StartReviewRequest,
)
from app.schemas.review import NoteRequest
from app.services import review_service
from app.utils.pagination import normalise

router = APIRouter(prefix="/flags", tags=["flags"])
queue_router = APIRouter(tags=["review"])


def _load_or_404(db: Session, public_id: str) -> Flag:
    flag = flags_repo.get_by_public_id(db, public_id)
    if flag is None:
        raise not_found("Flag not found.")
    return flag


def _reload(db: Session, public_id: str, user: User) -> FlagDetail:
    """Re-read the flag after a transition so the response shows the fresh history."""
    db.expire_all()
    return flag_detail(_load_or_404(db, public_id), user)


@router.get("", response_model=Paginated[FlagListItem], summary="List flags")
def list_flags(
    filters: Annotated[FlagFilter, Depends()],
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(require_any_role),
    batch: DatasetBatch | None = Depends(get_active_batch),
) -> Paginated[FlagListItem]:
    page, page_size = normalise(page, page_size)
    result = flags_repo.list_page(
        db,
        filters,
        batch_id=batch.id if batch is not None else None,
        page=page,
        page_size=page_size,
    )
    return paginated(result, [flag_list_item(f) for f in result.items])


@queue_router.get(
    "/review-queue",
    response_model=Paginated[FlagListItem],
    summary="Flags awaiting review (open or in review)",
)
def review_queue(
    filters: Annotated[FlagFilter, Depends()],
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(require_any_role),
    batch: DatasetBatch | None = Depends(get_active_batch),
) -> Paginated[FlagListItem]:
    page, page_size = normalise(page, page_size)
    if not filters.status and not filters.statuses:
        filters.statuses = ["OPEN", "IN_REVIEW"]
    filters.only_current = True
    result = flags_repo.list_page(
        db,
        filters,
        batch_id=batch.id if batch is not None else None,
        page=page,
        page_size=page_size,
    )
    return paginated(result, [flag_list_item(f) for f in result.items])


@router.get("/{public_id}", response_model=FlagDetail, summary="Flag detail with history")
def get_flag(
    public_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_any_role),
) -> FlagDetail:
    return flag_detail(_load_or_404(db, public_id), user)


@router.post(
    "/{public_id}/start-review",
    response_model=FlagDetail,
    summary="Start a review (OPEN → IN_REVIEW)",
)
def start_review(
    public_id: str,
    payload: StartReviewRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_any_role),
) -> FlagDetail:
    review_service.start_review(
        db,
        flag=_load_or_404(db, public_id),
        actor=user,
        note=payload.note,
        ip_address=get_client_ip(request),
    )
    return _reload(db, public_id, user)


@router.post("/{public_id}/notes", response_model=FlagDetail, summary="Add a review note")
def add_note(
    public_id: str,
    payload: NoteRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_any_role),
) -> FlagDetail:
    review_service.add_note(
        db,
        flag=_load_or_404(db, public_id),
        actor=user,
        note=payload.note,
        ip_address=get_client_ip(request),
    )
    return _reload(db, public_id, user)


@router.post("/{public_id}/outcome", response_model=FlagDetail, summary="Record a review outcome")
def record_outcome(
    public_id: str,
    payload: OutcomeRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_any_role),
) -> FlagDetail:
    review_service.record_outcome(
        db,
        flag=_load_or_404(db, public_id),
        actor=user,
        outcome=payload.outcome,
        note=payload.note,
        ip_address=get_client_ip(request),
    )
    return _reload(db, public_id, user)


@router.post("/{public_id}/resolve", response_model=FlagDetail, summary="Resolve a flag")
def resolve(
    public_id: str,
    payload: ResolveRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_any_role),
) -> FlagDetail:
    review_service.resolve(
        db,
        flag=_load_or_404(db, public_id),
        actor=user,
        outcome=payload.outcome,
        note=payload.note,
        ip_address=get_client_ip(request),
    )
    return _reload(db, public_id, user)


@router.post("/{public_id}/dismiss", response_model=FlagDetail, summary="Dismiss a flag")
def dismiss(
    public_id: str,
    payload: DismissRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_any_role),
) -> FlagDetail:
    review_service.dismiss(
        db,
        flag=_load_or_404(db, public_id),
        actor=user,
        note=payload.note,
        ip_address=get_client_ip(request),
    )
    return _reload(db, public_id, user)


@router.post("/{public_id}/reopen", response_model=FlagDetail, summary="Reopen a flag (admin only)")
def reopen(
    public_id: str,
    payload: ReopenRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_any_role),
) -> FlagDetail:
    review_service.reopen(
        db,
        flag=_load_or_404(db, public_id),
        actor=user,
        note=payload.note,
        ip_address=get_client_ip(request),
    )
    return _reload(db, public_id, user)


@router.post("/{public_id}/assign", response_model=FlagDetail, summary="Assign a flag")
def assign(
    public_id: str,
    payload: AssignRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_any_role),
) -> FlagDetail:
    review_service.assign(
        db,
        flag=_load_or_404(db, public_id),
        actor=user,
        username=payload.username,
        ip_address=get_client_ip(request),
    )
    return _reload(db, public_id, user)
