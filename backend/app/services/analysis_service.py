"""Analysis orchestration: run the rules and data-quality checks, persist the results.

Design goals
------------
* **Deterministic** — the same dataset, rule version and thresholds always produce the same
  flags.
* **Idempotent** — re-running never duplicates flags. A flag is identified by a stable
  ``dedupe_key``; re-running updates it in place and **preserves human review state**
  (status, outcome, assignment, history).
* **Auditable** — each run writes one ``analysis_runs`` row plus an audit entry, all in the
  same transaction.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from hashlib import sha1
from typing import Any

from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session

from app.core.enums import FlagScope, ReviewStatus, Severity
from app.core.logging import get_logger
from app.data_quality.checks import DQFinding, run_checks
from app.models.analysis import AnalysisRun
from app.models.business import Business
from app.models.data_quality import DataQualityFinding
from app.models.dataset import DatasetBatch
from app.models.flag import Flag, FlagRuleMatch
from app.models.transaction import Transaction
from app.models.user import User
from app.rules.config import RULE_VERSION, RuleThresholds
from app.rules.engine import run_rules
from app.rules.types import BusinessRecord, RuleMatch, TxnRecord
from app.services.audit_service import AuditAction, record_audit

logger = get_logger(__name__)


@dataclass(slots=True)
class _FlagGroup:
    """All rule matches for one target record, aggregated into a single flag."""

    scope: FlagScope
    record_ref: str
    transaction_id: int | None = None
    business_id: int | None = None
    matches: list[RuleMatch] = field(default_factory=list)

    def primary(self) -> RuleMatch:
        """The most severe match (ties broken by rule code for determinism)."""
        return sorted(self.matches, key=lambda m: (-m.severity.rank, m.rule_code))[0]

    @property
    def severity(self) -> Severity:
        return max((m.severity for m in self.matches), key=lambda s: s.rank)

    @property
    def rule_codes(self) -> list[str]:
        return sorted({m.rule_code for m in self.matches})

    def dedupe_key(self, rule_version: str) -> str:
        return f"{self.scope.value}:{self.record_ref}:v{rule_version}"

    def explanation(self) -> str:
        primary = self.primary()
        text = primary.explanation
        others = [m for m in self.matches if m.rule_code != primary.rule_code]
        if others:
            extra = "; ".join(
                f"{m.rule_code} — {m.title}" for m in sorted(others, key=lambda m: m.rule_code)
            )
            text = f"{text} Also matched: {extra}."
        return text


def public_flag_id(dedupe_key: str) -> str:
    """Stable, collision-resistant display id derived from the flag's dedupe key."""
    return "FLG-" + sha1(dedupe_key.encode("utf-8")).hexdigest()[:12].upper()


def load_records(
    db: Session, batch: DatasetBatch
) -> tuple[list[TxnRecord], dict[int, BusinessRecord]]:
    """Load a dataset batch as plain rule-engine records (no ORM leakage)."""
    business_rows = (
        db.execute(
            select(Business).where(Business.dataset_batch_id == batch.id).order_by(Business.id)
        )
        .scalars()
        .all()
    )

    businesses: dict[int, BusinessRecord] = {
        b.id: BusinessRecord(
            id=b.id,
            business_ref=b.business_ref,
            name=b.name,
            sector=(
                None
                if b.sector is None
                else str(b.sector.value if hasattr(b.sector, "value") else b.sector)
            ),
            size_category=str(
                b.size_category.value if hasattr(b.size_category, "value") else b.size_category
            ),
            registered_on=b.registered_on,
        )
        for b in business_rows
    }

    transactions = (
        db.execute(
            select(Transaction)
            .where(Transaction.dataset_batch_id == batch.id)
            .order_by(Transaction.id)
        )
        .scalars()
        .all()
    )

    txns = [
        TxnRecord(
            id=t.id,
            transaction_ref=t.transaction_ref,
            external_ref=t.external_ref,
            business_id=t.business_id,
            occurred_at=_as_utc(t.occurred_at),
            amount=t.amount if isinstance(t.amount, Decimal) else Decimal(str(t.amount)),
            declared_amount=t.declared_amount,
            sector=t.sector,
            payment_channel=t.payment_channel,
            status=t.status,
        )
        for t in transactions
    ]
    return txns, businesses


def _as_utc(value: datetime | None) -> datetime | None:
    """SQLite returns naive datetimes; treat stored values as UTC consistently.

    A missing date is preserved as ``None`` (never fabricated) and reported by DQ03.
    """
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value


def _window_from_batch(batch: DatasetBatch) -> tuple[datetime, datetime]:
    counts = batch.counts or {}
    start = counts.get("window_start_ts")
    end = counts.get("window_end_ts")
    if isinstance(start, str) and isinstance(end, str):
        return datetime.fromisoformat(start), datetime.fromisoformat(end)
    # Fallback for legacy batches that only stored dates.
    start_date = str(counts.get("window_start", "1970-01-01"))
    end_date = str(counts.get("window_end", "2100-01-01"))
    return (
        datetime.fromisoformat(f"{start_date}T00:00:00+00:00"),
        datetime.fromisoformat(f"{end_date}T23:59:00+00:00"),
    )


def _group_matches(
    matches: list[RuleMatch],
    rule_version: str,
    txn_business: dict[int, int] | None = None,
) -> dict[str, _FlagGroup]:
    """Aggregate rule matches into one flag per target record.

    Transaction-scope rules report the transaction only, so the owning business is resolved
    here: every flag carries a ``business_id`` so sector/ownership filters, dashboard
    aggregations and exports behave identically for both flag scopes.
    """
    txn_business = txn_business or {}
    groups: dict[str, _FlagGroup] = {}
    for match in matches:
        if match.scope is FlagScope.BUSINESS:
            group = groups.setdefault(
                f"business:{match.record_ref}",
                _FlagGroup(
                    scope=FlagScope.BUSINESS,
                    record_ref=match.record_ref,
                    business_id=match.business_id,
                ),
            )
        else:
            business_id = match.business_id
            if business_id is None and match.transaction_id is not None:
                business_id = txn_business.get(match.transaction_id)
            group = groups.setdefault(
                f"transaction:{match.record_ref}",
                _FlagGroup(
                    scope=FlagScope.TRANSACTION,
                    record_ref=match.record_ref,
                    transaction_id=match.transaction_id,
                    business_id=business_id,
                ),
            )
        group.matches.append(match)
    return groups


def _batch_run_ids(db: Session, batch: DatasetBatch) -> list[int]:
    return list(
        db.execute(select(AnalysisRun.id).where(AnalysisRun.dataset_batch_id == batch.id))
        .scalars()
        .all()
    )


def _persist_dq_findings(
    db: Session,
    *,
    batch: DatasetBatch,
    run: AnalysisRun,
    findings: list[DQFinding],
) -> int:
    """Replace the batch's DQ findings with the current run's findings (derived data)."""
    existing_runs = _batch_run_ids(db, batch)
    if existing_runs:
        db.execute(
            delete(DataQualityFinding).where(DataQualityFinding.analysis_run_id.in_(existing_runs))
        )

    if not findings:
        return 0

    rows = [
        {
            "dedupe_key": finding.dedupe_key,
            "check_code": finding.check_code,
            "check_name": finding.check_name,
            "severity": finding.severity.value,
            "transaction_id": finding.transaction_id,
            "business_id": finding.business_id,
            "record_ref": finding.record_ref,
            "message": finding.message,
            "remediation_hint": finding.remediation_hint,
            "analysis_run_id": run.id,
        }
        for finding in findings
    ]
    db.execute(insert(DataQualityFinding), rows)
    return len(rows)


def run_analysis(
    db: Session,
    *,
    batch: DatasetBatch,
    thresholds: RuleThresholds | None = None,
    actor: User | None = None,
    ip_address: str | None = None,
) -> AnalysisRun:
    """Run the rule engine and data-quality checks over a dataset batch, then persist.

    Re-running is safe: existing flags are updated in place and any flag that no longer
    matches is marked ``is_current = False`` rather than deleted, so review history is kept.
    """
    thresholds = thresholds or RuleThresholds()
    now = datetime.now(UTC)
    window_start, window_end = _window_from_batch(batch)

    run = AnalysisRun(
        status="running",
        rule_version=thresholds.version,
        config={**thresholds.as_snapshot(), "reference_date": window_end.isoformat()},
        dataset_batch_id=batch.id,
        started_at=now,
    )
    db.add(run)
    db.flush()

    try:
        txns, businesses = load_records(db, batch)
        result = run_rules(txns, businesses, thresholds, reference_date=window_end)
        findings = run_checks(
            txns,
            businesses,
            window_start=window_start,
            window_end=window_end,
            now=now,
        )
        groups = _group_matches(
            result.matches, thresholds.version, {t.id: t.business_id for t in txns}
        )

        existing_flags = (
            db.execute(
                select(Flag).where(
                    Flag.analysis_run_id.in_(_batch_run_ids(db, batch) or [-1]),
                    Flag.is_current.is_(True),
                )
            )
            .scalars()
            .all()
        )
        existing_by_key = {f.dedupe_key: f for f in existing_flags}

        created = 0
        updated = 0
        touched: set[str] = set()

        for _key, group in sorted(groups.items()):
            primary = group.primary()
            dedupe_key = group.dedupe_key(thresholds.version)
            touching = existing_by_key.get(dedupe_key)

            if touching is None:
                flag = Flag(
                    public_id=public_flag_id(dedupe_key),
                    dedupe_key=dedupe_key,
                    scope=group.scope,
                    transaction_id=group.transaction_id,
                    business_id=group.business_id,
                    analysis_run_id=run.id,
                    primary_rule_code=primary.rule_code,
                    rule_version=thresholds.version,
                    severity=group.severity,
                    status=ReviewStatus.OPEN,
                    is_current=True,
                    title=primary.title,
                    explanation=group.explanation(),
                    matched_values={
                        "rule_codes": group.rule_codes,
                        "primary_rule": primary.rule_code,
                        "match_count": len(group.matches),
                    },
                )
                db.add(flag)
                created += 1
            else:
                flag = touching
                # Preserve status/outcome/assignment/resolution; refresh the analytics.
                flag.analysis_run_id = run.id
                if group.business_id is not None:
                    # Repairs transaction-scope flags written before business ownership was
                    # recorded on the flag (older analysis runs).
                    flag.business_id = group.business_id
                flag.primary_rule_code = primary.rule_code
                flag.rule_version = thresholds.version
                flag.severity = group.severity
                flag.title = primary.title
                flag.explanation = group.explanation()
                flag.matched_values = {
                    "rule_codes": group.rule_codes,
                    "primary_rule": primary.rule_code,
                    "match_count": len(group.matches),
                }
                flag.is_current = True
                updated += 1
            touched.add(dedupe_key)

        # Any previously-current flag that no longer matches is superseded (kept for history).
        superseded = 0
        for key, flag in existing_by_key.items():
            if key not in touched:
                flag.is_current = False
                superseded += 1

        db.flush()  # assign ids to new flags

        # Reconcile per-rule match rows (delete then insert avoids unique-constraint clashes).
        current_flags = {
            f.dedupe_key: f
            for f in db.execute(
                select(Flag).where(Flag.analysis_run_id == run.id, Flag.is_current.is_(True))
            )
            .scalars()
            .all()
        }
        if current_flags:
            db.execute(
                delete(FlagRuleMatch).where(
                    FlagRuleMatch.flag_id.in_([f.id for f in current_flags.values()])
                )
            )
            match_rows = []
            for _key, group in sorted(groups.items()):
                flag = current_flags.get(group.dedupe_key(thresholds.version))
                if flag is None:
                    continue
                for match in group.matches:
                    match_rows.append(
                        {
                            "flag_id": flag.id,
                            "rule_code": match.rule_code,
                            "rule_version": match.rule_version,
                            "severity": match.severity.value,
                            "description": match.description,
                            "explanation": match.explanation,
                            "matched_values": match.matched_values,
                        }
                    )
            if match_rows:
                db.execute(insert(FlagRuleMatch), match_rows)

        dq_created = _persist_dq_findings(db, batch=batch, run=run, findings=findings)

        run.status = "completed"
        run.finished_at = datetime.now(UTC)
        run.records_scanned = len(txns)
        run.flags_created = created
        run.flags_updated = updated
        run.dq_findings_created = dq_created
        run.notes = f"{len(findings)} data-quality findings; {superseded} flag(s) superseded."

        record_audit(
            db,
            action=AuditAction.ANALYSIS_RUN,
            actor=actor,
            target_type="dataset_batch",
            target_id=batch.label,
            metadata={
                "records_scanned": len(txns),
                "flags_created": created,
                "flags_updated": updated,
                "flags_superseded": superseded,
                "dq_findings": dq_created,
                "per_rule_counts": result.per_rule_counts,
                "rule_version": thresholds.version,
            },
            ip_address=ip_address,
        )
        db.commit()
        logger.info(
            "Analysis run %s on %s: %s created, %s updated, %s superseded, %s DQ findings",
            run.id,
            batch.label,
            created,
            updated,
            superseded,
            dq_created,
        )
        return run

    except Exception:
        db.rollback()
        logger.exception("Analysis run failed for batch %s", batch.label)
        raise


def latest_run(db: Session, batch: DatasetBatch | None = None) -> AnalysisRun | None:
    """Return the most recent completed analysis run."""
    stmt = select(AnalysisRun).where(AnalysisRun.status == "completed")
    if batch is not None:
        stmt = stmt.where(AnalysisRun.dataset_batch_id == batch.id)
    return (
        db.execute(stmt.order_by(AnalysisRun.finished_at.desc(), AnalysisRun.id.desc()))
        .scalars()
        .first()
    )


def list_runs(
    db: Session, batch: DatasetBatch | None = None, *, limit: int = 20
) -> list[AnalysisRun]:
    """Return recent analysis runs, newest first."""
    stmt = select(AnalysisRun)
    if batch is not None:
        stmt = stmt.where(AnalysisRun.dataset_batch_id == batch.id)
    return list(db.execute(stmt.order_by(AnalysisRun.id.desc()).limit(limit)).scalars().all())


def rule_metadata() -> list[dict[str, Any]]:
    """Static description of the active rules and thresholds (for the UI/API)."""
    from app.core.constants import RULE_DESCRIPTIONS, RULE_TITLES
    from app.core.enums import RuleCode

    thresholds = RuleThresholds()
    return [
        {
            "code": code.value,
            "title": RULE_TITLES[code.value],
            "description": RULE_DESCRIPTIONS[code.value],
            "rule_version": RULE_VERSION,
            "thresholds": thresholds.as_snapshot(),
        }
        for code in RuleCode
    ]
