"""R01 — recorded vs declared amount mismatch (transaction scope)."""

from __future__ import annotations

from app.core.constants import RULE_DESCRIPTIONS, RULE_TITLES
from app.core.enums import FlagScope, RuleCode, Severity
from app.rules.config import RuleThresholds
from app.rules.types import RuleMatch, TxnRecord
from app.utils.money import format_money, percent

RULE_CODE = RuleCode.R01.value


def evaluate_r01(txns: list[TxnRecord], thresholds: RuleThresholds) -> list[RuleMatch]:
    """Flag transactions whose recorded and declared amounts differ enough to review.

    A transaction is flagged only when **both** hold:

    * ``|amount - declared| > r01_absolute_threshold`` (avoids huge relative gaps on
      negligible amounts), and
    * ``|amount - declared| > r01_relative_threshold * amount`` (avoids tiny absolute gaps
      on huge amounts).

    Records without a declared amount, or with a non-positive recorded amount, are skipped
    (they are handled by data-quality checks DQ01/DQ02 instead).
    """
    matches: list[RuleMatch] = []

    for txn in sorted(txns, key=lambda t: t.id):
        declared = txn.declared_amount
        amount = txn.amount
        if declared is None or amount <= 0:
            continue

        difference = abs(amount - declared)
        if difference <= thresholds.r01_absolute_threshold:
            continue
        if difference <= thresholds.r01_relative_threshold * amount:
            continue

        relative = difference / amount
        if relative >= thresholds.r01_high_relative:
            severity = Severity.HIGH
        elif relative >= thresholds.r01_medium_relative:
            severity = Severity.MEDIUM
        else:
            severity = Severity.LOW

        relative_pct = percent(difference, amount)
        explanation = (
            f"Recorded amount {format_money(amount)} KES and declared amount "
            f"{format_money(declared)} KES differ by {format_money(difference)} KES "
            f"({relative_pct}% of the recorded amount). This exceeds the configured "
            f"absolute threshold of {format_money(thresholds.r01_absolute_threshold)} KES "
            f"and relative threshold of "
            f"{percent(thresholds.r01_relative_threshold, 1)}%."
        )
        matches.append(
            RuleMatch(
                rule_code=RULE_CODE,
                rule_version=thresholds.version,
                severity=severity,
                description=RULE_DESCRIPTIONS[RULE_CODE],
                explanation=explanation,
                matched_values={
                    "amount": format_money(amount),
                    "declared_amount": format_money(declared),
                    "difference": format_money(difference),
                    "relative_difference_percent": relative_pct,
                    "absolute_threshold": format_money(thresholds.r01_absolute_threshold),
                    "relative_threshold_percent": percent(thresholds.r01_relative_threshold, 1),
                },
                scope=FlagScope.TRANSACTION,
                transaction_id=txn.id,
                record_ref=txn.transaction_ref,
                title=RULE_TITLES[RULE_CODE],
            )
        )
    return matches
