"""Reference/metadata endpoints: rules, filter options, notices and current user."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.constants import (
    ALLOWED_PAYMENT_CHANNELS,
    ALLOWED_TRANSACTION_STATUSES,
    COUNTIES,
    DISCLAIMER,
    DQ_CHECK_ORDER,
    NON_AFFILIATION,
    SECTOR_VALUES,
)
from app.core.deps import get_current_user, require_any_role
from app.core.enums import (
    BusinessStatus,
    ReviewOutcome,
    ReviewStatus,
    RuleCode,
    Severity,
    SizeCategory,
)
from app.db.session import get_db
from app.models.user import User
from app.repositories import audit as audit_repo
from app.repositories.filters import (
    AUDIT_SORT_FIELDS,
    BUSINESS_SORT_FIELDS,
    DQ_SORT_FIELDS,
    FLAG_SORT_FIELDS,
    TRANSACTION_SORT_FIELDS,
    USER_SORT_FIELDS,
)
from app.schemas import (
    CurrentUser,
    FilterOption,
    FilterOptions,
    NoticeOut,
    RuleOut,
)
from app.services import analysis_service

router = APIRouter(prefix="/meta", tags=["meta"])


def _options(values: list[str]) -> list[FilterOption]:
    return [FilterOption(value=value, label=value) for value in values]


@router.get("/rules", response_model=list[RuleOut], summary="Active analytical rules")
def rules(_: User = Depends(require_any_role)) -> list[RuleOut]:
    return [RuleOut(**rule) for rule in analysis_service.rule_metadata()]


@router.get("/filters", response_model=FilterOptions, summary="Filter option lists")
def filters(
    db: Session = Depends(get_db),
    _: User = Depends(require_any_role),
) -> FilterOptions:
    sort_fields = sorted(
        set(TRANSACTION_SORT_FIELDS)
        | set(FLAG_SORT_FIELDS)
        | set(DQ_SORT_FIELDS)
        | set(AUDIT_SORT_FIELDS)
        | set(BUSINESS_SORT_FIELDS)
        | set(USER_SORT_FIELDS)
    )
    return FilterOptions(
        sectors=_options(SECTOR_VALUES),
        counties=_options(COUNTIES),
        channels=_options(ALLOWED_PAYMENT_CHANNELS),
        transaction_statuses=_options(ALLOWED_TRANSACTION_STATUSES),
        size_categories=_options([s.value for s in SizeCategory]),
        business_statuses=_options([s.value for s in BusinessStatus]),
        severities=_options([s.value for s in Severity]),
        flag_statuses=_options([s.value for s in ReviewStatus]),
        outcomes=_options([o.value for o in ReviewOutcome]),
        review_statuses=_options([s.value for s in ReviewStatus]),
        rule_codes=_options([r.value for r in RuleCode]),
        dq_codes=_options(DQ_CHECK_ORDER),
        audit_actions=_options(audit_repo.distinct_actions(db)),
        sort_fields=sort_fields,
    )


@router.get("/notice", response_model=NoticeOut, summary="Disclaimers and non-affiliation notice")
def notice() -> NoticeOut:
    return NoticeOut(disclaimer=DISCLAIMER, non_affiliation=NON_AFFILIATION)


@router.get("/current-user", response_model=CurrentUser, summary="Current authenticated user")
def current_user(user: User = Depends(get_current_user)) -> CurrentUser:
    return CurrentUser(id=user.id, username=user.username, full_name=user.full_name, role=user.role)
