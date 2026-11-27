"""Rule engine orchestration — runs every rule and aggregates the results."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime

from app.rules.config import RuleThresholds
from app.rules.r01_amount_mismatch import evaluate_r01
from app.rules.r02_unusual_amount import evaluate_r02
from app.rules.r03_activity_change import evaluate_r03
from app.rules.r04_duplicate_reference import evaluate_r04
from app.rules.types import BusinessRecord, RuleMatch, TxnRecord


@dataclass(slots=True)
class RuleEngineResult:
    matches: list[RuleMatch] = field(default_factory=list)
    per_rule_counts: dict[str, int] = field(default_factory=dict)


def run_rules(
    txns: list[TxnRecord],
    businesses: list[BusinessRecord] | dict[int, BusinessRecord],
    thresholds: RuleThresholds | None = None,
    reference_date: datetime | None = None,
) -> RuleEngineResult:
    """Run all analytical rules over the given records.

    ``reference_date`` is the "as-of" date R03 compares its recent/baseline windows against.
    Callers should pass the dataset window end so the value is stable. When omitted it falls
    back to the latest transaction date (UTC), or now for an empty dataset, so results are
    still deterministic for a given dataset.
    """
    thresholds = thresholds or RuleThresholds()
    business_map = {b.id: b for b in businesses} if isinstance(businesses, list) else businesses

    if reference_date is None:
        reference_date = max(
            (txn.occurred_at for txn in txns if txn.occurred_at is not None), default=None
        )
    if reference_date is None:
        reference_date = datetime.now(UTC)
    if reference_date.tzinfo is None:
        reference_date = reference_date.replace(tzinfo=UTC)

    matches: list[RuleMatch] = []
    matches.extend(evaluate_r01(txns, thresholds))
    matches.extend(evaluate_r02(txns, thresholds))
    matches.extend(evaluate_r03(txns, business_map, thresholds, reference_date))
    matches.extend(evaluate_r04(txns, thresholds))

    per_rule: dict[str, int] = {}
    for match in matches:
        per_rule[match.rule_code] = per_rule.get(match.rule_code, 0) + 1

    return RuleEngineResult(matches=matches, per_rule_counts=per_rule)
