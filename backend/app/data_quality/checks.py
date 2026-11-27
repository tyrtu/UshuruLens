"""Deterministic data-quality checks DQ01..DQ07.

Checks only **report** problems; they never modify records. They run over the same plain
record objects as the rule engine, so they are testable without a database.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

from app.core.constants import (
    ALLOWED_PAYMENT_CHANNELS,
    ALLOWED_TRANSACTION_STATUSES,
    DQ_CHECKS,
    REQUIRED_TRANSACTION_FIELDS,
    SECTOR_VALUES,
)
from app.core.enums import DataQualityCheckCode as DQ
from app.core.enums import Severity
from app.rules.types import BusinessRecord, TxnRecord
from app.utils.money import format_money

# DQ05 — "gross" inconsistency thresholds (distinct from the analytical R01 rule).
DQ05_MIN_ABSOLUTE = Decimal("50000")
DQ05_MIN_RELATIVE = Decimal("0.80")


@dataclass(slots=True)
class DQFinding:
    check_code: str
    check_name: str
    severity: Severity
    record_ref: str
    message: str
    remediation_hint: str
    transaction_id: int | None = None
    business_id: int | None = None

    @property
    def dedupe_key(self) -> str:
        return f"{self.check_code}:{self.record_ref}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "check_code": self.check_code,
            "check_name": self.check_name,
            "severity": self.severity.value,
            "record_ref": self.record_ref,
            "message": self.message,
            "remediation_hint": self.remediation_hint,
        }


def _make(check_code: str, record_ref: str, message: str, **kwargs: Any) -> DQFinding:
    meta = DQ_CHECKS[check_code]
    return DQFinding(
        check_code=check_code,
        check_name=meta["name"],
        severity=Severity(meta["severity"]),
        record_ref=record_ref,
        message=message,
        remediation_hint=meta["remediation_hint"],
        **kwargs,
    )


def run_checks(
    txns: list[TxnRecord],
    businesses: dict[int, BusinessRecord],
    *,
    window_start: datetime,
    window_end: datetime,
    now: datetime | None = None,
) -> list[DQFinding]:
    """Run every data-quality check and return the findings, ordered deterministically."""
    findings: list[DQFinding] = []
    now = now or datetime.now(UTC)
    future_limit = now + timedelta(days=1)

    ref_counts = Counter(txn.external_ref for txn in txns if txn.external_ref)

    for txn in sorted(txns, key=lambda t: t.id):
        ref = txn.transaction_ref

        # DQ01 — missing required values
        missing = [name for name in REQUIRED_TRANSACTION_FIELDS if not getattr(txn, name, None)]
        if missing:
            labels = ", ".join(f"'{name}'" for name in missing)
            noun = "field" if len(missing) == 1 else "fields"
            findings.append(
                _make(
                    DQ.DQ01.value,
                    ref,
                    f"Required {noun} {labels} {'is' if len(missing) == 1 else 'are'} missing "
                    f"on this record.",
                    transaction_id=txn.id,
                    business_id=txn.business_id,
                )
            )

        # DQ02 — non-positive amount
        if txn.amount <= 0:
            findings.append(
                _make(
                    DQ.DQ02.value,
                    ref,
                    f"Recorded amount is {format_money(txn.amount)} KES; expected a positive "
                    f"value.",
                    transaction_id=txn.id,
                    business_id=txn.business_id,
                )
            )

        # DQ03 — missing, invalid or out-of-range date
        occurred = txn.occurred_at
        if occurred is None:
            findings.append(
                _make(
                    DQ.DQ03.value,
                    ref,
                    "Transaction date is missing; the record cannot be placed in time.",
                    transaction_id=txn.id,
                    business_id=txn.business_id,
                )
            )
        else:
            if occurred.tzinfo is None:
                occurred = occurred.replace(tzinfo=UTC)
            if occurred < window_start:
                findings.append(
                    _make(
                        DQ.DQ03.value,
                        ref,
                        f"Transaction date {occurred.date().isoformat()} is before the dataset "
                        f"window start {window_start.date().isoformat()}.",
                        transaction_id=txn.id,
                        business_id=txn.business_id,
                    )
                )
            elif occurred > window_end or occurred > future_limit:
                findings.append(
                    _make(
                        DQ.DQ03.value,
                        ref,
                        f"Transaction date {occurred.date().isoformat()} is outside the dataset "
                        f"window end {window_end.date().isoformat()} or in the future.",
                        transaction_id=txn.id,
                        business_id=txn.business_id,
                    )
                )

        # DQ04 — duplicate source reference
        if txn.external_ref and ref_counts[txn.external_ref] > 1:
            findings.append(
                _make(
                    DQ.DQ04.value,
                    ref,
                    f"Source reference {txn.external_ref} appears on "
                    f"{ref_counts[txn.external_ref]} records.",
                    transaction_id=txn.id,
                    business_id=txn.business_id,
                )
            )

        # DQ05 — declared/recorded gross inconsistency
        if txn.declared_amount is not None and txn.amount > 0:
            difference = abs(txn.amount - txn.declared_amount)
            if difference >= DQ05_MIN_ABSOLUTE and difference >= DQ05_MIN_RELATIVE * txn.amount:
                findings.append(
                    _make(
                        DQ.DQ05.value,
                        ref,
                        f"Recorded {format_money(txn.amount)} KES vs declared "
                        f"{format_money(txn.declared_amount)} KES — a difference of "
                        f"{format_money(difference)} KES (≥80% and ≥50,000 KES).",
                        transaction_id=txn.id,
                        business_id=txn.business_id,
                    )
                )

        # DQ06 — invalid categorical value
        invalid: list[str] = []
        if txn.sector and txn.sector not in SECTOR_VALUES:
            invalid.append(f"sector='{txn.sector}'")
        if txn.payment_channel and txn.payment_channel not in ALLOWED_PAYMENT_CHANNELS:
            invalid.append(f"payment_channel='{txn.payment_channel}'")
        if txn.status and txn.status not in ALLOWED_TRANSACTION_STATUSES:
            invalid.append(f"status='{txn.status}'")
        if invalid:
            findings.append(
                _make(
                    DQ.DQ06.value,
                    ref,
                    f"Value outside the allowed set: {', '.join(invalid)}.",
                    transaction_id=txn.id,
                    business_id=txn.business_id,
                )
            )

        # DQ07 — invalid relationship (transaction before business registration)
        business = businesses.get(txn.business_id)
        before_registration = (
            business is not None
            and occurred is not None
            and occurred.date() < business.registered_on
        )
        if before_registration:
            findings.append(
                _make(
                    DQ.DQ07.value,
                    ref,
                    f"Transaction dated {occurred.date().isoformat()} precedes the "
                    f"business's registration date {business.registered_on.isoformat()}.",
                    transaction_id=txn.id,
                    business_id=txn.business_id,
                )
            )

    return findings
