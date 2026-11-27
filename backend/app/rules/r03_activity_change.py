"""R03 — sudden change in business activity (business scope).

Compares a business's transaction count in a recent window against its preceding baseline
window, relative to a fixed reference date (the latest transaction date in the dataset) so
the result is deterministic.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta

from app.core.constants import RULE_DESCRIPTIONS, RULE_TITLES
from app.core.enums import FlagScope, RuleCode, Severity
from app.rules.config import RuleThresholds
from app.rules.types import BusinessRecord, RuleMatch, TxnRecord

RULE_CODE = RuleCode.R03.value


def evaluate_r03(
    txns: list[TxnRecord],
    businesses: dict[int, BusinessRecord],
    thresholds: RuleThresholds,
    reference_date: datetime,
) -> list[RuleMatch]:
    """Flag businesses whose recent transaction volume changes sharply.

    Windows: recent = ``(reference − r03_recent_days, reference]``; baseline =
    ``(reference − recent − baseline_days, reference − recent]``. A business must have at
    least ``r03_min_baseline_count`` baseline transactions to be evaluated. The expected
    recent count scales the baseline rate to the recent window length. Businesses with no
    baseline are skipped (documented edge case).
    """
    matches: list[RuleMatch] = []
    recent_start = reference_date - timedelta(days=thresholds.r03_recent_days)
    baseline_start = recent_start - timedelta(days=thresholds.r03_baseline_days)

    grouped: dict[int, list[datetime]] = defaultdict(list)
    for txn in txns:
        # Transactions with a missing date cannot be placed in a window; they are reported
        # by data-quality check DQ03 instead and skipped here.
        if txn.occurred_at is not None:
            grouped[txn.business_id].append(txn.occurred_at)

    for business_id in sorted(grouped):
        times = grouped[business_id]
        recent_count = sum(1 for t in times if t > recent_start)
        baseline_count = sum(1 for t in times if baseline_start < t <= recent_start)

        if baseline_count < thresholds.r03_min_baseline_count:
            continue

        expected = baseline_count / thresholds.r03_baseline_days * thresholds.r03_recent_days
        if expected <= 0:
            continue

        ratio = recent_count / expected
        if ratio > thresholds.r03_increase_ratio:
            direction = "increase"
            severity = (
                Severity.HIGH
                if ratio >= thresholds.r03_increase_ratio * thresholds.r03_extreme_multiplier
                else Severity.MEDIUM
            )
        elif ratio < thresholds.r03_decrease_ratio:
            direction = "decrease"
            severity = Severity.MEDIUM
        else:
            continue

        business = businesses.get(business_id)
        if business is None:
            continue

        explanation = (
            f"{recent_count} transactions in the last {thresholds.r03_recent_days} days "
            f"versus {baseline_count} in the preceding {thresholds.r03_baseline_days} days "
            f"(expected about {expected:.1f} based on the baseline rate). This is "
            f"{'an' if direction == 'increase' else 'a'} {direction} of {ratio:.1f}× the "
            f"expected level."
        )
        matches.append(
            RuleMatch(
                rule_code=RULE_CODE,
                rule_version=thresholds.version,
                severity=severity,
                description=RULE_DESCRIPTIONS[RULE_CODE],
                explanation=explanation,
                matched_values={
                    "recent_count": recent_count,
                    "baseline_count": baseline_count,
                    "expected_recent_count": round(expected, 2),
                    "ratio": round(ratio, 2),
                    "direction": direction,
                    "recent_days": thresholds.r03_recent_days,
                    "baseline_days": thresholds.r03_baseline_days,
                },
                scope=FlagScope.BUSINESS,
                business_id=business_id,
                record_ref=business.business_ref,
                title=RULE_TITLES[RULE_CODE],
            )
        )
    return matches
