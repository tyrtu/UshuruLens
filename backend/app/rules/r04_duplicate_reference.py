"""R04 — repeated source reference (transaction scope).

Flags transactions that reuse the same synthetic ``external_ref`` more than once. This may
indicate a repeated submission; it is explicitly **not** an assertion of wrongdoing, and it
is reported separately from the data-integrity duplicate check (DQ04).
"""

from __future__ import annotations

from collections import Counter

from app.core.constants import RULE_DESCRIPTIONS, RULE_TITLES
from app.core.enums import FlagScope, RuleCode, Severity
from app.rules.config import RuleThresholds
from app.rules.types import RuleMatch, TxnRecord

RULE_CODE = RuleCode.R04.value


def evaluate_r04(txns: list[TxnRecord], thresholds: RuleThresholds) -> list[RuleMatch]:
    """Flag transactions whose source reference is repeated in the dataset."""
    matches: list[RuleMatch] = []
    counts = Counter(txn.external_ref for txn in txns if txn.external_ref)

    for txn in sorted(txns, key=lambda t: t.id):
        if not txn.external_ref:
            continue
        count = counts[txn.external_ref]
        if count < thresholds.r04_repeat_medium:
            continue

        severity = Severity.HIGH if count >= thresholds.r04_repeat_high else Severity.MEDIUM
        explanation = (
            f"The source reference {txn.external_ref} appears on {count} transactions in the "
            f"dataset. Repeated references may indicate a re-submitted record; this is an "
            f"indicator for review and not an assertion of wrongdoing."
        )
        matches.append(
            RuleMatch(
                rule_code=RULE_CODE,
                rule_version=thresholds.version,
                severity=severity,
                description=RULE_DESCRIPTIONS[RULE_CODE],
                explanation=explanation,
                matched_values={
                    "external_ref": txn.external_ref,
                    "occurrence_count": count,
                },
                scope=FlagScope.TRANSACTION,
                transaction_id=txn.id,
                record_ref=txn.transaction_ref,
                title=RULE_TITLES[RULE_CODE],
            )
        )
    return matches
