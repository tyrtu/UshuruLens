"""Rule engine — pure, deterministic, unit-testable.

Rules take plain record objects (no database or web dependency) and return
:class:`RuleMatch` values. See ``docs/architecture/analysis-pipeline.md``.
"""

from app.rules.config import RULE_VERSION, RuleThresholds
from app.rules.engine import RuleEngineResult, run_rules
from app.rules.types import BusinessRecord, RuleMatch, TxnRecord

__all__ = [
    "RULE_VERSION",
    "BusinessRecord",
    "RuleEngineResult",
    "RuleMatch",
    "RuleThresholds",
    "TxnRecord",
    "run_rules",
]
