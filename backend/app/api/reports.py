"""Authorized, filtered CSV exports.

Exports reuse the exact repositories that back the JSON list endpoints, so a download always
matches the filter the user was looking at. Every export is capped, formula-injection-safe
and recorded in the audit log.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.common import EXPORT_ROW_LIMIT, active_filter_summary, csv_response
from app.api.deps import get_active_batch
from app.core.deps import get_client_ip, require_any_role
from app.db.session import get_db
from app.models.dataset import DatasetBatch
from app.models.user import User
from app.repositories import data_quality as dq_repo
from app.repositories import flags as flags_repo
from app.repositories import transactions as txn_repo
from app.repositories.filters import (
    DataQualityFilter,
    FlagFilter,
    TransactionFilter,
)
from app.services.audit_service import AuditAction, record_audit

router = APIRouter(prefix="/reports", tags=["reports"])


def _money(value: Decimal | None) -> str:
    return "" if value is None else f"{Decimal(value):.2f}"


def _iso(value: datetime | date | None) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        moment = value if value.tzinfo else value.replace(tzinfo=UTC)
        return moment.astimezone(UTC).isoformat().replace("+00:00", "Z")
    return value.isoformat()


def _enum(value) -> str:
    return str(value.value if hasattr(value, "value") else value) if value is not None else ""


def _metadata(
    *, title: str, batch: DatasetBatch | None, filters: str, rows: int
) -> list[tuple[str, str]]:
    return [
        ("UshuruLens export", title),
        ("generated_at", _iso(datetime.now(UTC))),
        ("dataset", batch.label if batch is not None else "none"),
        ("synthetic_data", "true — no real taxpayer or monetary data"),
        ("filters", filters),
        ("row_count", str(rows)),
        ("row_limit", str(EXPORT_ROW_LIMIT)),
    ]


def _audit_export(
    db: Session, *, request: Request, user: User, kind: str, rows: int, filters: str
) -> None:
    record_audit(
        db,
        action=AuditAction.EXPORT_DOWNLOADED,
        actor=user,
        target_type="export",
        target_id=kind,
        metadata={"rows": rows, "filters": filters},
        ip_address=get_client_ip(request),
    )
    db.commit()


@router.get("/transactions.csv", summary="Export transactions (CSV)")
def export_transactions(
    filters: Annotated[TransactionFilter, Depends()],
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_any_role),
    batch: DatasetBatch | None = Depends(get_active_batch),
):
    batch_id = batch.id if batch is not None else None
    rows = txn_repo.iter_all(db, filters, batch_id=batch_id, limit=EXPORT_ROW_LIMIT)
    flags_by_txn = txn_repo.flags_for_transactions(db, [t.id for t in rows])

    headers = [
        "transaction_ref",
        "external_ref",
        "occurred_at",
        "amount",
        "declared_amount",
        "sector",
        "payment_channel",
        "status",
        "business_ref",
        "business_name",
        "county",
        "is_flagged",
        "flag_count",
        "primary_rule_code",
        "review_status",
    ]
    csv_rows = []
    for txn in rows:
        txn_flags = flags_by_txn.get(txn.id, [])
        primary = txn_flags[0] if txn_flags else None
        csv_rows.append(
            [
                txn.transaction_ref,
                txn.external_ref or "",
                _iso(txn.occurred_at),
                _money(txn.amount),
                _money(txn.declared_amount),
                txn.sector or "",
                txn.payment_channel or "",
                txn.status or "",
                txn.business.business_ref,
                txn.business.name,
                txn.business.county,
                "true" if txn_flags else "false",
                len(txn_flags),
                primary.primary_rule_code if primary is not None else "",
                _enum(primary.status) if primary is not None else "",
            ]
        )

    summary = active_filter_summary(filters.model_dump(exclude_defaults=True))
    _audit_export(
        db, request=request, user=user, kind="transactions", rows=len(csv_rows), filters=summary
    )
    return csv_response(
        filename="ushurulens-transactions.csv",
        headers=headers,
        rows=csv_rows,
        metadata=_metadata(title="Transactions", batch=batch, filters=summary, rows=len(csv_rows)),
    )


@router.get("/flags.csv", summary="Export flags (CSV)")
def export_flags(
    filters: Annotated[FlagFilter, Depends()],
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_any_role),
    batch: DatasetBatch | None = Depends(get_active_batch),
):
    batch_id = batch.id if batch is not None else None
    flags = flags_repo.iter_all(db, filters, batch_id=batch_id, limit=EXPORT_ROW_LIMIT)

    headers = [
        "public_id",
        "scope",
        "severity",
        "status",
        "outcome",
        "primary_rule_code",
        "rule_version",
        "title",
        "record_ref",
        "occurred_at",
        "amount",
        "business_ref",
        "business_name",
        "sector",
        "assigned_to",
        "is_current",
        "created_at",
    ]
    csv_rows = []
    for flag in flags:
        txn = flag.transaction
        business = flag.business
        record_ref = (
            txn.transaction_ref
            if txn is not None
            else (business.business_ref if business is not None else "")
        )
        csv_rows.append(
            [
                flag.public_id,
                _enum(flag.scope),
                _enum(flag.severity),
                _enum(flag.status),
                _enum(flag.outcome),
                flag.primary_rule_code,
                flag.rule_version,
                flag.title,
                record_ref,
                _iso(txn.occurred_at) if txn is not None else "",
                _money(txn.amount) if txn is not None else "",
                business.business_ref if business is not None else "",
                business.name if business is not None else "",
                _enum(business.sector) if business is not None else "",
                flag.assigned_to.username if flag.assigned_to is not None else "",
                "true" if flag.is_current else "false",
                _iso(flag.created_at),
            ]
        )

    summary = active_filter_summary(filters.model_dump(exclude_defaults=True))
    _audit_export(db, request=request, user=user, kind="flags", rows=len(csv_rows), filters=summary)
    return csv_response(
        filename="ushurulens-flags.csv",
        headers=headers,
        rows=csv_rows,
        metadata=_metadata(title="Flags", batch=batch, filters=summary, rows=len(csv_rows)),
    )


@router.get("/reviews.csv", summary="Export review status by flag (CSV)")
def export_reviews(
    filters: Annotated[FlagFilter, Depends()],
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_any_role),
    batch: DatasetBatch | None = Depends(get_active_batch),
):
    batch_id = batch.id if batch is not None else None
    flags = flags_repo.iter_all(db, filters, batch_id=batch_id, limit=EXPORT_ROW_LIMIT)

    headers = [
        "public_id",
        "primary_rule_code",
        "severity",
        "status",
        "outcome",
        "assigned_to",
        "resolved_by",
        "resolved_at",
        "review_event_count",
        "created_at",
    ]
    csv_rows = [
        [
            flag.public_id,
            flag.primary_rule_code,
            _enum(flag.severity),
            _enum(flag.status),
            _enum(flag.outcome),
            flag.assigned_to.username if flag.assigned_to is not None else "",
            flag.resolved_by.username if flag.resolved_by is not None else "",
            _iso(flag.resolved_at),
            len(flag.review_events),
            _iso(flag.created_at),
        ]
        for flag in flags
    ]

    summary = active_filter_summary(filters.model_dump(exclude_defaults=True))
    _audit_export(
        db, request=request, user=user, kind="reviews", rows=len(csv_rows), filters=summary
    )
    return csv_response(
        filename="ushurulens-reviews.csv",
        headers=headers,
        rows=csv_rows,
        metadata=_metadata(title="Reviews", batch=batch, filters=summary, rows=len(csv_rows)),
    )


@router.get("/data-quality.csv", summary="Export data-quality findings (CSV)")
def export_data_quality(
    filters: Annotated[DataQualityFilter, Depends()],
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_any_role),
    batch: DatasetBatch | None = Depends(get_active_batch),
):
    batch_id = batch.id if batch is not None else None
    findings = dq_repo.iter_all(db, filters, batch_id=batch_id, limit=EXPORT_ROW_LIMIT)

    headers = [
        "check_code",
        "check_name",
        "severity",
        "record_ref",
        "message",
        "remediation_hint",
        "transaction_id",
        "business_id",
    ]
    csv_rows = [
        [
            f.check_code,
            f.check_name,
            _enum(f.severity),
            f.record_ref,
            f.message,
            f.remediation_hint,
            f.transaction_id or "",
            f.business_id or "",
        ]
        for f in findings
    ]

    summary = active_filter_summary(filters.model_dump(exclude_defaults=True))
    _audit_export(
        db, request=request, user=user, kind="data-quality", rows=len(csv_rows), filters=summary
    )
    return csv_response(
        filename="ushurulens-data-quality.csv",
        headers=headers,
        rows=csv_rows,
        metadata=_metadata(title="Data quality", batch=batch, filters=summary, rows=len(csv_rows)),
    )
