"""Dataset seeding, reset and demo-account bootstrap.

Generation itself is pure and lives in :mod:`app.services.generator`; this module persists a
generated dataset and provides the demo reset utility required by the specification.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import delete, func, insert, select, update
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.config import settings as default_settings
from app.core.logging import get_logger
from app.core.security import hash_password
from app.models.analysis import AnalysisRun
from app.models.audit import AuditLog
from app.models.business import Business
from app.models.data_quality import DataQualityFinding
from app.models.dataset import DatasetBatch
from app.models.flag import Flag, FlagRuleMatch
from app.models.monthly_return import MonthlyReturn
from app.models.review import ReviewEvent
from app.models.transaction import Transaction
from app.models.user import User
from app.services.audit_service import AuditAction, record_audit
from app.services.generator import GeneratedDataset, GeneratorConfig, generate_dataset

logger = get_logger(__name__)


def ensure_demo_users(db: Session, settings: Settings | None = None) -> list[User]:
    """Create the clearly-labelled demo accounts when they do not exist.

    Passwords are Argon2id-hashed; credentials come from configuration and are documented as
    demo-only.
    """
    settings = settings or default_settings
    created: list[User] = []

    wanted = [
        (
            settings.demo_admin_username,
            "Demo Administrator",
            settings.demo_admin_password,
            "admin",
        ),
        (
            settings.demo_analyst_username,
            "Demo Analyst",
            settings.demo_analyst_password,
            "analyst",
        ),
    ]

    for username, full_name, password, role in wanted:
        existing = db.execute(select(User).where(User.username == username)).scalar_one_or_none()
        if existing is not None:
            continue
        db.add(
            User(
                username=username,
                full_name=full_name,
                email=f"{username}@example.invalid",
                role=role,  # type: ignore[arg-type]
                password_hash=hash_password(password),
                is_active=True,
            )
        )
        created.append(
            User(username=username, full_name=full_name, role=role)  # type: ignore[arg-type]
        )

    if created:
        db.flush()
        logger.info("Created demo accounts: %s", ", ".join(u.username for u in created))
    return created


def _batch_label(config: GeneratorConfig, now: datetime) -> str:
    return f"seed-{config.seed}-{now:%Y%m%dT%H%M%SZ}"


def create_dataset(
    db: Session,
    *,
    config: GeneratorConfig | None = None,
    actor: User | None = None,
    ip_address: str | None = None,
    activate: bool = True,
    generated: GeneratedDataset | None = None,
    label: str | None = None,
    audit_action: str = AuditAction.DATASET_CREATED,
    extra_metadata: dict[str, object] | None = None,
) -> DatasetBatch:
    """Generate (or accept) a dataset, persist it and mark it active.

    Deterministic for a given seed: regenerating with the same configuration produces the
    same businesses and transactions. Callers that import external rows pass a pre-built
    ``generated`` dataset plus an explicit ``label`` and ``audit_action``.
    """
    config = config or GeneratorConfig()
    dataset = generated or generate_dataset(config)
    now = datetime.now(UTC)

    if activate:
        db.execute(update(DatasetBatch).values(is_active=False))

    batch = DatasetBatch(
        label=label or _batch_label(config, now),
        seed=config.seed,
        is_active=activate,
        counts=dataset.counts,
    )
    db.add(batch)
    db.flush()  # assign batch.id

    business_rows = [
        {
            "business_ref": b.business_ref,
            "name": b.name,
            "sector": b.sector,
            "county": b.county,
            "size_category": b.size_category,
            "registered_on": b.registered_on,
            "registration_age_months": b.registration_age_months,
            "status": b.status,
            "dataset_batch_id": batch.id,
        }
        for b in dataset.businesses
    ]
    db.execute(insert(Business), business_rows)

    id_by_ref = dict(
        db.execute(
            select(Business.business_ref, Business.id).where(Business.dataset_batch_id == batch.id)
        ).all()
    )

    transaction_rows = [
        {
            "transaction_ref": t.transaction_ref,
            "external_ref": t.external_ref,
            "business_id": id_by_ref[t.business_ref],
            "occurred_at": t.occurred_at,
            "amount": t.amount,
            "declared_amount": t.declared_amount,
            "sector": t.sector,
            "payment_channel": t.payment_channel,
            "status": t.status,
            "dataset_batch_id": batch.id,
        }
        for t in dataset.transactions
    ]
    db.execute(insert(Transaction), transaction_rows)

    if dataset.returns:
        return_rows = [
            {
                "return_ref": r.return_ref,
                "business_id": id_by_ref[r.business_ref],
                "period": r.period,
                "reported_turnover": r.reported_turnover,
                "computed_transaction_total": r.computed_transaction_total,
                "illustrative_tax_due": r.illustrative_tax_due,
                "payment_amount": r.payment_amount,
                "filing_status": r.filing_status,
                "filing_date": r.filing_date,
                "dataset_batch_id": batch.id,
            }
            for r in dataset.returns
        ]
        db.execute(insert(MonthlyReturn), return_rows)

    record_audit(
        db,
        action=audit_action,
        actor=actor,
        target_type="dataset_batch",
        target_id=batch.label,
        metadata={**dataset.counts, **(extra_metadata or {})},
        ip_address=ip_address,
    )
    db.commit()
    logger.info(
        "Seeded dataset %s: %s businesses, %s transactions",
        batch.label,
        len(business_rows),
        len(transaction_rows),
    )
    return batch


def get_active_batch(db: Session) -> DatasetBatch | None:
    """Return the most recently activated dataset batch, if any."""
    return (
        db.execute(
            select(DatasetBatch)
            .where(DatasetBatch.is_active.is_(True))
            .order_by(DatasetBatch.created_at.desc(), DatasetBatch.id.desc())
        )
        .scalars()
        .first()
    )


def get_latest_batch(db: Session) -> DatasetBatch | None:
    """Return the newest dataset batch regardless of active flag."""
    return (
        db.execute(
            select(DatasetBatch).order_by(DatasetBatch.created_at.desc(), DatasetBatch.id.desc())
        )
        .scalars()
        .first()
    )


def list_batches(db: Session, *, limit: int = 20) -> list[DatasetBatch]:
    """Return recent dataset batches, newest first."""
    return list(
        db.execute(
            select(DatasetBatch)
            .order_by(DatasetBatch.created_at.desc(), DatasetBatch.id.desc())
            .limit(limit)
        )
        .scalars()
        .all()
    )


def activate_batch(
    db: Session,
    batch: DatasetBatch,
    *,
    actor: User | None = None,
    ip_address: str | None = None,
) -> DatasetBatch:
    """Make ``batch`` the single active dataset."""
    db.execute(update(DatasetBatch).values(is_active=False))
    batch.is_active = True
    record_audit(
        db,
        action=AuditAction.DATASET_ACTIVATED,
        actor=actor,
        target_type="dataset_batch",
        target_id=batch.label,
        ip_address=ip_address,
    )
    db.commit()
    return batch


def reset_data(
    db: Session,
    *,
    actor: User | None = None,
    ip_address: str | None = None,
) -> dict[str, int]:
    """Delete all synthetic data and derived analytics, keeping users and the audit log.

    Deletion order respects foreign keys so it is portable across SQLite and PostgreSQL.
    """
    before = {
        "transactions": db.execute(select(func.count()).select_from(Transaction)).scalar_one(),
        "flags": db.execute(select(func.count()).select_from(Flag)).scalar_one(),
    }

    # Derived analytics first, then the data itself.
    db.execute(delete(ReviewEvent))
    db.execute(delete(FlagRuleMatch))
    db.execute(delete(Flag))
    db.execute(delete(DataQualityFinding))
    db.execute(delete(AnalysisRun))
    db.execute(delete(MonthlyReturn))
    db.execute(delete(Transaction))
    db.execute(delete(Business))
    db.execute(delete(DatasetBatch))

    record_audit(
        db,
        action=AuditAction.DATASET_RESET,
        actor=actor,
        target_type="dataset",
        metadata={"transactions_removed": int(before["transactions"])},
        ip_address=ip_address,
    )
    db.commit()
    logger.info("Reset synthetic data: removed %s transactions", before["transactions"])
    return {
        "transactions_removed": int(before["transactions"]),
        "flags_removed": int(before["flags"]),
    }


def bootstrap(db: Session, *, seed_if_empty: bool = True) -> DatasetBatch | None:
    """Ensure demo accounts exist and, optionally, that a dataset is present.

    Intended for first-run convenience (used by ``python -m app.cli``).
    """
    ensure_demo_users(db)
    db.commit()

    batch = get_active_batch(db)
    if batch is not None or not seed_if_empty:
        return batch

    config = GeneratorConfig(
        seed=default_settings.default_seed,
        business_count=default_settings.default_business_count,
        transaction_count=default_settings.default_transaction_count,
        window_months=default_settings.dataset_window_months,
    )
    return create_dataset(db, config=config)


def clear_audit_log(db: Session) -> int:
    """Remove all audit rows (test/utility helper only — not exposed via the API)."""
    removed = db.execute(select(func.count()).select_from(AuditLog)).scalar_one()
    db.execute(delete(AuditLog))
    db.commit()
    return int(removed)
