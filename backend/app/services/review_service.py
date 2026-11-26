"""Review workflow: validated status transitions with append-only history and audit trail.

The workflow is the guard rail around human review of a flag. Every transition:

* validates that it is legal for the flag's current status (and the actor's role),
* appends one ``review_events`` row recording what changed and why,
* writes one ``audit_logs`` row,
* commits the whole change atomically.

Statuses (see :class:`app.core.enums.ReviewStatus`)::

    OPEN ──start-review──▶ IN_REVIEW ──resolve──▶ RESOLVED
      │                        │  │                  │
      │                        │  └──dismiss──▶ DISMISSED ◀──dismiss──┘ (from OPEN too)
      │                        └──outcome──▶ (stays IN_REVIEW, records outcome)
      └──reopen (admin)──▶ IN_REVIEW ◀──reopen (admin)── (from RESOLVED / DISMISSED)
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import ReviewEventType, ReviewOutcome, ReviewStatus, UserRole
from app.core.errors import bad_request, conflict, forbidden
from app.models.flag import Flag
from app.models.review import ReviewEvent
from app.models.user import User
from app.services.audit_service import AuditAction, record_audit

# Statuses that mean "the review is finished".
CLOSED_STATUSES: frozenset[ReviewStatus] = frozenset(
    {ReviewStatus.RESOLVED, ReviewStatus.DISMISSED}
)
# Statuses where the case is still live and can receive notes / a new outcome.
LIVE_STATUSES: frozenset[ReviewStatus] = frozenset({ReviewStatus.OPEN, ReviewStatus.IN_REVIEW})


def available_transitions(flag: Flag, user: User) -> list[str]:
    """The transition names a given user may perform on this flag right now."""
    if flag.status == ReviewStatus.OPEN:
        return ["start-review", "notes", "dismiss", "assign"]
    if flag.status == ReviewStatus.IN_REVIEW:
        return ["notes", "outcome", "resolve", "dismiss", "assign"]
    # RESOLVED or DISMISSED
    return ["reopen"] if user.role == UserRole.ADMIN else []


def _log_event(
    db: Session,
    *,
    flag: Flag,
    event_type: ReviewEventType,
    actor: User,
    from_status: ReviewStatus | None,
    to_status: ReviewStatus | None,
    outcome: ReviewOutcome | None = None,
    note: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> ReviewEvent:
    event = ReviewEvent(
        flag_id=flag.id,
        actor_user_id=actor.id,
        event_type=event_type,
        from_status=from_status.value if from_status else None,
        to_status=to_status.value if to_status else None,
        outcome=outcome.value if outcome else None,
        note=note,
        event_metadata=metadata or {},
    )
    db.add(event)
    return event


def _audit(
    db: Session,
    *,
    action: str,
    actor: User,
    flag: Flag,
    metadata: dict[str, Any] | None = None,
    ip_address: str | None = None,
) -> None:
    record_audit(
        db,
        action=action,
        actor=actor,
        target_type="flag",
        target_id=flag.public_id,
        metadata=metadata,
        ip_address=ip_address,
    )


def start_review(
    db: Session,
    *,
    flag: Flag,
    actor: User,
    note: str | None = None,
    ip_address: str | None = None,
) -> Flag:
    if flag.status == ReviewStatus.IN_REVIEW:
        raise conflict("This flag is already in review.")
    if flag.status in CLOSED_STATUSES:
        raise conflict("Reopen this flag before starting a new review.")

    previous = flag.status
    flag.status = ReviewStatus.IN_REVIEW
    _log_event(
        db,
        flag=flag,
        event_type=ReviewEventType.START_REVIEW,
        actor=actor,
        from_status=previous,
        to_status=ReviewStatus.IN_REVIEW,
        note=note,
    )
    _audit(
        db,
        action=AuditAction.REVIEW_STARTED,
        actor=actor,
        flag=flag,
        metadata={"from_status": previous.value},
        ip_address=ip_address,
    )
    db.commit()
    return flag


def add_note(
    db: Session,
    *,
    flag: Flag,
    actor: User,
    note: str,
    ip_address: str | None = None,
) -> Flag:
    if flag.status not in LIVE_STATUSES:
        raise conflict("Notes can only be added to flags that are open or in review.")
    _log_event(
        db,
        flag=flag,
        event_type=ReviewEventType.NOTE_ADDED,
        actor=actor,
        from_status=flag.status,
        to_status=flag.status,
        note=note,
    )
    _audit(
        db,
        action=AuditAction.REVIEW_NOTE_ADDED,
        actor=actor,
        flag=flag,
        ip_address=ip_address,
    )
    db.commit()
    return flag


def record_outcome(
    db: Session,
    *,
    flag: Flag,
    actor: User,
    outcome: ReviewOutcome,
    note: str,
    ip_address: str | None = None,
) -> Flag:
    if flag.status != ReviewStatus.IN_REVIEW:
        raise conflict("Start a review before recording an outcome.")
    flag.outcome = outcome
    _log_event(
        db,
        flag=flag,
        event_type=ReviewEventType.OUTCOME_RECORDED,
        actor=actor,
        from_status=flag.status,
        to_status=flag.status,
        outcome=outcome,
        note=note,
    )
    _audit(
        db,
        action=AuditAction.REVIEW_OUTCOME_RECORDED,
        actor=actor,
        flag=flag,
        metadata={"outcome": outcome.value},
        ip_address=ip_address,
    )
    db.commit()
    return flag


def resolve(
    db: Session,
    *,
    flag: Flag,
    actor: User,
    outcome: ReviewOutcome,
    note: str,
    ip_address: str | None = None,
) -> Flag:
    if flag.status != ReviewStatus.IN_REVIEW:
        raise conflict("Start a review before resolving this flag.")

    previous = flag.status
    flag.status = ReviewStatus.RESOLVED
    flag.outcome = outcome
    flag.resolved_at = datetime.now(UTC)
    flag.resolved_by_user_id = actor.id
    _log_event(
        db,
        flag=flag,
        event_type=ReviewEventType.RESOLVED,
        actor=actor,
        from_status=previous,
        to_status=ReviewStatus.RESOLVED,
        outcome=outcome,
        note=note,
    )
    _audit(
        db,
        action=AuditAction.REVIEW_RESOLVED,
        actor=actor,
        flag=flag,
        metadata={"outcome": outcome.value},
        ip_address=ip_address,
    )
    db.commit()
    return flag


def dismiss(
    db: Session,
    *,
    flag: Flag,
    actor: User,
    note: str,
    ip_address: str | None = None,
) -> Flag:
    if flag.status not in LIVE_STATUSES:
        raise conflict("Only open or in-review flags can be dismissed.")

    previous = flag.status
    flag.status = ReviewStatus.DISMISSED
    flag.outcome = None
    flag.resolved_at = datetime.now(UTC)
    flag.resolved_by_user_id = actor.id
    _log_event(
        db,
        flag=flag,
        event_type=ReviewEventType.DISMISSED,
        actor=actor,
        from_status=previous,
        to_status=ReviewStatus.DISMISSED,
        note=note,
    )
    _audit(
        db,
        action=AuditAction.REVIEW_DISMISSED,
        actor=actor,
        flag=flag,
        metadata={"from_status": previous.value},
        ip_address=ip_address,
    )
    db.commit()
    return flag


def reopen(
    db: Session,
    *,
    flag: Flag,
    actor: User,
    note: str,
    ip_address: str | None = None,
) -> Flag:
    if actor.role != UserRole.ADMIN:
        raise forbidden("Only administrators can reopen a flag.")
    if flag.status not in CLOSED_STATUSES:
        raise conflict("Only resolved or dismissed flags can be reopened.")

    previous = flag.status
    previous_outcome = flag.outcome
    flag.status = ReviewStatus.IN_REVIEW
    flag.outcome = None
    flag.resolved_at = None
    flag.resolved_by_user_id = None
    _log_event(
        db,
        flag=flag,
        event_type=ReviewEventType.REOPENED,
        actor=actor,
        from_status=previous,
        to_status=ReviewStatus.IN_REVIEW,
        note=note,
        metadata={"previous_outcome": previous_outcome.value if previous_outcome else None},
    )
    _audit(
        db,
        action=AuditAction.REVIEW_REOPENED,
        actor=actor,
        flag=flag,
        metadata={"from_status": previous.value},
        ip_address=ip_address,
    )
    db.commit()
    return flag


def assign(
    db: Session,
    *,
    flag: Flag,
    actor: User,
    username: str,
    ip_address: str | None = None,
) -> Flag:
    target = db.execute(select(User).where(User.username == username)).scalar_one_or_none()
    if target is None or not target.is_active:
        raise bad_request("The selected user does not exist or is inactive.")

    previous_username = flag.assigned_to.username if flag.assigned_to else None
    flag.assigned_to_user_id = target.id
    _log_event(
        db,
        flag=flag,
        event_type=ReviewEventType.ASSIGNED,
        actor=actor,
        from_status=flag.status,
        to_status=flag.status,
        metadata={"assigned_to": target.username, "previous_assignee": previous_username},
    )
    _audit(
        db,
        action=AuditAction.FLAG_ASSIGNED,
        actor=actor,
        flag=flag,
        metadata={"assigned_to": target.username, "previous_assignee": previous_username},
        ip_address=ip_address,
    )
    db.commit()
    return flag
