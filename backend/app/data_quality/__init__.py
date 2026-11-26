"""Data-quality checks (report only — never auto-correct)."""

from app.data_quality.checks import DQFinding, run_checks

__all__ = ["DQFinding", "run_checks"]
