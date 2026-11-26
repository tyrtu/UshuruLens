"""Rule engine configuration — thresholds live here, never scattered across modules."""

from __future__ import annotations

from decimal import Decimal

from pydantic import BaseModel, Field

# Bump when rule logic or default thresholds change materially.
RULE_VERSION = "1.0.0"


class RuleThresholds(BaseModel):
    """Configurable thresholds for the analytical rules.

    These are **demonstration defaults for synthetic data**, not tax law or official
    compliance rules.
    """

    version: str = RULE_VERSION

    # R01 — recorded vs declared mismatch
    r01_absolute_threshold: Decimal = Field(default=Decimal("10000"))
    r01_relative_threshold: Decimal = Field(default=Decimal("0.20"))
    r01_medium_relative: Decimal = Field(default=Decimal("0.30"))
    r01_high_relative: Decimal = Field(default=Decimal("0.50"))

    # R02 — unusual amount for the business
    r02_min_history: int = Field(default=10, ge=3)
    r02_z_threshold: float = Field(default=5.0, gt=0)
    r02_constant_multiplier: float = Field(default=2.0, gt=1)

    # R03 — sudden activity change
    r03_recent_days: int = Field(default=30, ge=1)
    r03_baseline_days: int = Field(default=90, ge=1)
    r03_min_baseline_count: int = Field(default=8, ge=1)
    r03_increase_ratio: float = Field(default=2.5, gt=1)
    r03_decrease_ratio: float = Field(default=0.4, gt=0, lt=1)
    r03_extreme_multiplier: float = Field(default=1.5, gt=1)

    # R04 — repeated source reference
    r04_repeat_medium: int = Field(default=2, ge=2)
    r04_repeat_high: int = Field(default=4, ge=2)

    def as_snapshot(self) -> dict[str, object]:
        """JSON-safe snapshot stored on ``analysis_runs.config``."""
        return self.model_dump(mode="json")


DEFAULT_THRESHOLDS = RuleThresholds()
