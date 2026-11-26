"""ORM → response-schema serialisers shared by the transaction, flag and report routers.

Keeping the mapping in one place guarantees the JSON list endpoints and the CSV exports
describe a record the same way.
"""

from __future__ import annotations

from decimal import Decimal

from app.models.business import Business
from app.models.flag import Flag
from app.models.review import ReviewEvent
from app.models.transaction import Transaction
from app.models.user import User
from app.repositories import businesses as businesses_repo
from app.schemas import (
    BusinessBrief,
    BusinessListItem,
    FlagDetail,
    FlagListItem,
    ReviewEventOut,
    RuleMatchOut,
    TransactionFlagBrief,
    TransactionOut,
)


def business_brief(business: Business | None) -> BusinessBrief | None:
    return BusinessBrief.model_validate(business) if business is not None else None


def business_list_item(
    business: Business, aggregates: dict[str, object] | None = None
) -> BusinessListItem:
    """Map a business (plus its rolled-up aggregates) to a directory row."""
    aggregates = aggregates or {}
    return BusinessListItem(
        id=business.id,
        business_ref=business.business_ref,
        name=business.name,
        sector=business.sector,
        county=business.county,
        size_category=business.size_category,
        status=business.status,
        registered_on=business.registered_on,
        registration_age_months=business.registration_age_months,
        simulated_identifier=businesses_repo.simulated_identifier(business.business_ref),
        transaction_count=int(aggregates.get("transaction_count", 0) or 0),
        total_value=aggregates.get("total_value") or Decimal("0.00"),
        indicator_count=int(aggregates.get("indicator_count", 0) or 0),
    )


def flag_record_ref(flag: Flag) -> str:
    """The synthetic reference the flag points at (from the linked record)."""
    if flag.transaction is not None:
        return flag.transaction.transaction_ref
    if flag.business is not None:
        return flag.business.business_ref
    # Fallback: dedupe_key is "<scope>:<record_ref>:v<version>".
    parts = flag.dedupe_key.split(":")
    return parts[1] if len(parts) >= 2 else flag.public_id


def transaction_out(txn: Transaction, flags: list[Flag] | None = None) -> TransactionOut:
    return TransactionOut(
        id=txn.id,
        transaction_ref=txn.transaction_ref,
        external_ref=txn.external_ref,
        occurred_at=txn.occurred_at,
        amount=txn.amount,
        declared_amount=txn.declared_amount,
        sector=txn.sector,
        payment_channel=txn.payment_channel,
        status=txn.status,
        business=BusinessBrief.model_validate(txn.business),
        flags=[TransactionFlagBrief.model_validate(f) for f in (flags or [])],
    )


def review_event_out(event: ReviewEvent) -> ReviewEventOut:
    return ReviewEventOut(
        id=event.id,
        event_type=event.event_type,
        from_status=event.from_status,
        to_status=event.to_status,
        outcome=event.outcome,
        note=event.note,
        actor_username=event.actor.username if event.actor is not None else "system",
        actor_user_id=event.actor_user_id,
        created_at=event.created_at,
    )


def flag_list_item(flag: Flag) -> FlagListItem:
    business = flag.business
    txn = flag.transaction
    return FlagListItem(
        id=flag.id,
        public_id=flag.public_id,
        scope=flag.scope,
        severity=flag.severity,
        status=flag.status,
        outcome=flag.outcome,
        primary_rule_code=flag.primary_rule_code,
        title=flag.title,
        record_ref=flag_record_ref(flag),
        occurred_at=txn.occurred_at if txn is not None else None,
        amount=txn.amount if txn is not None else None,
        sector=business.sector if business is not None else None,
        business_ref=business.business_ref if business is not None else None,
        business_name=business.name if business is not None else None,
        assigned_to_username=(flag.assigned_to.username if flag.assigned_to is not None else None),
        is_current=flag.is_current,
        created_at=flag.created_at,
    )


def flag_detail(flag: Flag, user: User) -> FlagDetail:
    from app.services.review_service import available_transitions

    base = flag_list_item(flag)
    business = flag.business
    txn = flag.transaction
    return FlagDetail(
        **base.model_dump(),
        explanation=flag.explanation,
        matched_values=flag.matched_values,
        rule_matches=[RuleMatchOut.model_validate(m) for m in flag.rule_matches],
        transaction=transaction_out(txn) if txn is not None else None,
        business=business_brief(business),
        review_events=[review_event_out(e) for e in flag.review_events],
        resolved_at=flag.resolved_at,
        resolved_by_username=(flag.resolved_by.username if flag.resolved_by is not None else None),
        available_transitions=available_transitions(flag, user),
    )
