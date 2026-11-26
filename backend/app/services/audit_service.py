"""Audit logging.

Every meaningful action appends one row to ``audit_logs`` **inside the same database
transaction** as the action itself, so the audit trail cannot drift from the data. Rows are
append-only: nothing in the application updates or deletes them.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.models.audit import AuditLog
from app.models.user import User


class AuditAction:
    """Canonical action names (used for filtering in the audit screen)."""

    LOGIN_SUCCEEDED = "auth.login_succeeded"
    LOGIN_FAILED = "auth.login_failed"
    LOGIN_RATE_LIMITED = "auth.login_rate_limited"
    LOGOUT = "auth.logout"

    USER_CREATED = "user.created"
    USER_ACTIVATED = "user.activated"
    USER_DEACTIVATED = "user.deactivated"
    USER_ROLE_CHANGED = "user.role_changed"

    DATASET_CREATED = "dataset.created"
    DATASET_IMPORTED = "dataset.imported"
    DATASET_RESET = "dataset.reset"
    DATASET_ACTIVATED = "dataset.activated"

    ANALYSIS_RUN = "analysis.run"

    FLAG_ASSIGNED = "flag.assigned"
    FLAG_UNASSIGNED = "flag.unassigned"
    REVIEW_STARTED = "review.started"
    REVIEW_NOTE_ADDED = "review.note_added"
    REVIEW_OUTCOME_RECORDED = "review.outcome_recorded"
    REVIEW_RESOLVED = "review.resolved"
    REVIEW_DISMISSED = "review.dismissed"
    REVIEW_REOPENED = "review.reopened"

    EXPORT_DOWNLOADED = "export.downloaded"


def record_audit(
    db: Session,
    *,
    action: str,
    actor: User | None = None,
    actor_username: str | None = None,
    target_type: str | None = None,
    target_id: str | int | None = None,
    metadata: dict[str, Any] | None = None,
    ip_address: str | None = None,
) -> AuditLog:
    """Append an audit row to the session (caller commits).

    The actor's username is snapshotted so history survives later account changes.
    ``metadata`` must never contain secrets (passwords, tokens).
    """
    entry = AuditLog(
        actor_user_id=actor.id if actor is not None else None,
        actor_username=actor.username if actor is not None else (actor_username or "system"),
        action=action,
        target_type=target_type,
        target_id=None if target_id is None else str(target_id),
        log_metadata=metadata or {},
        ip_address=ip_address,
    )
    db.add(entry)
    return entry
