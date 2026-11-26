"""R02 — unusual transaction amount for the same business (transaction scope).

Uses a robust median/MAD baseline computed **within a single business's own history**.
Businesses are never compared against each other or across sectors.
"""

from __future__ import annotations

import math
from collections import defaultdict
from decimal import Decimal

from app.core.constants import RULE_DESCRIPTIONS, RULE_TITLES
from app.core.enums import FlagScope, RuleCode, Severity
from app.rules.config import RuleThresholds
from app.rules.types import RuleMatch, TxnRecord
from app.utils.money import format_money

RULE_CODE = RuleCode.R02.value

# 0.6745 = 0.75 quantile of the standard normal; makes MAD comparable to a std deviation.
_MAD_SCALE = 0.6745
# IQR → sigma conversion factor for the MAD==0 fallback.
_IQR_TO_SIGMA = Decimal("1.349")


def _median(sorted_values: list[Decimal]) -> Decimal:
    n = len(sorted_values)
    if n == 0:
        return Decimal(0)
    mid = n // 2
    if n % 2 == 1:
        return sorted_values[mid]
    return (sorted_values[mid - 1] + sorted_values[mid]) / Decimal(2)


def _percentile(sorted_values: list[Decimal], p: float) -> Decimal:
    """Linear-interpolation percentile over already-sorted values."""
    if not sorted_values:
        return Decimal(0)
    if len(sorted_values) == 1:
        return sorted_values[0]
    position = (len(sorted_values) - 1) * (p / 100.0)
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return sorted_values[lower]
    fraction = Decimal(str(position - lower))
    return sorted_values[lower] + (sorted_values[upper] - sorted_values[lower]) * fraction


def evaluate_r02(txns: list[TxnRecord], thresholds: RuleThresholds) -> list[RuleMatch]:
    """Flag amounts far above a business's own typical amount.

    Baseline: the business's full dataset history (median + MAD). A business needs at least
    ``r02_min_history`` other transactions to qualify. Only unusually **high** amounts are
    flagged. When MAD is zero (near-constant history) an IQR-based sigma is used; if the
    history is perfectly constant, a documented constant-multiplier fallback applies.
    """
    matches: list[RuleMatch] = []
    grouped: dict[int, list[TxnRecord]] = defaultdict(list)
    for txn in txns:
        grouped[txn.business_id].append(txn)

    for business_id in sorted(grouped):
        group = grouped[business_id]
        if len(group) < thresholds.r02_min_history + 1:
            continue

        amounts = sorted(txn.amount for txn in group)
        median = _median(amounts)
        deviations = sorted(abs(a - median) for a in amounts)
        mad = _median(deviations)

        if mad > 0:
            sigma = mad
            method = "median/MAD"
        else:
            q1 = _percentile(amounts, 25)
            q3 = _percentile(amounts, 75)
            iqr = q3 - q1
            if iqr > 0:
                sigma = iqr / _IQR_TO_SIGMA
                method = "median/IQR (zero MAD fallback)"
            else:
                sigma = Decimal(0)
                method = "constant history fallback"

        for txn in sorted(group, key=lambda t: t.id):
            if txn.amount <= median:
                continue

            if sigma > 0:
                robust_z = _MAD_SCALE * float(txn.amount - median) / float(sigma)
                if robust_z <= thresholds.r02_z_threshold:
                    continue
                severity = (
                    Severity.HIGH
                    if robust_z >= thresholds.r02_z_threshold * 1.5
                    else Severity.MEDIUM
                )
                explanation = (
                    f"Amount {format_money(txn.amount)} KES is well above this business's "
                    f"typical amount (median {format_money(median)} KES, robust deviation "
                    f"score {robust_z:.2f} vs threshold {thresholds.r02_z_threshold}). "
                    f"Baseline: the business's own history using {method}."
                )
                matched = {
                    "amount": format_money(txn.amount),
                    "business_median": format_money(median),
                    "robust_z_score": round(robust_z, 2),
                    "z_threshold": thresholds.r02_z_threshold,
                    "baseline_method": method,
                    "history_size": len(group),
                }
            else:
                if median <= 0:
                    continue
                limit = median * Decimal(str(thresholds.r02_constant_multiplier))
                if txn.amount <= limit:
                    continue
                severity = Severity.MEDIUM
                explanation = (
                    f"Amount {format_money(txn.amount)} KES exceeds "
                    f"{thresholds.r02_constant_multiplier:g}× this business's typical amount "
                    f"(median {format_money(median)} KES). This business's history is "
                    f"effectively constant, so the deviation-multiplier fallback was used."
                )
                matched = {
                    "amount": format_money(txn.amount),
                    "business_median": format_money(median),
                    "constant_multiplier": thresholds.r02_constant_multiplier,
                    "baseline_method": method,
                    "history_size": len(group),
                }

            matches.append(
                RuleMatch(
                    rule_code=RULE_CODE,
                    rule_version=thresholds.version,
                    severity=severity,
                    description=RULE_DESCRIPTIONS[RULE_CODE],
                    explanation=explanation,
                    matched_values=matched,
                    scope=FlagScope.TRANSACTION,
                    transaction_id=txn.id,
                    record_ref=txn.transaction_ref,
                    title=RULE_TITLES[RULE_CODE],
                )
            )
    return matches
