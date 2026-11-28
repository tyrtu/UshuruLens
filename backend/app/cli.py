"""Command-line entrypoint for operating the UshuruLens backend.

Run with ``python -m app.cli <command>``. Intended for local/demo operation and for
bootstrapping a freshly migrated database. It never exposes data over the network.

Examples::

    python -m app.cli init-db                 # create tables + demo accounts
    python -m app.cli bootstrap               # the above, plus a first dataset if none exists
    python -m app.cli seed --transactions 5000
    python -m app.cli analyze
    python -m app.cli reset --yes
    python -m app.cli info
"""

from __future__ import annotations

import argparse
import sys

from sqlalchemy import func, select

from app.core.config import settings
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models.dataset import DatasetBatch
from app.services import analysis_service, seed_service
from app.services.generator import GeneratorConfig


def _cmd_init_db(_: argparse.Namespace) -> int:
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        created = seed_service.ensure_demo_users(db)
        db.commit()
    print(f"Schema ready. Demo accounts created: {len(created)}.")
    print("Sign in with the configured demo credentials (see .env.example).")
    return 0


def _cmd_bootstrap(_: argparse.Namespace) -> int:
    """Prepare a database for immediate use, without overwriting existing data.

    Creates the schema and demo accounts, and seeds plus analyses a synthetic dataset only when
    the database has no active dataset. Safe to run on every container start.
    """
    Base.metadata.create_all(engine)
    config = GeneratorConfig(
        seed=settings.default_seed,
        business_count=settings.default_business_count,
        transaction_count=settings.default_transaction_count,
        window_months=settings.dataset_window_months,
    )
    with SessionLocal() as db:
        created = seed_service.ensure_demo_users(db)
        db.commit()
        if seed_service.get_active_batch(db) is not None:
            print(f"Schema ready. Demo accounts created: {len(created)}. Dataset already present.")
            return 0
        batch = seed_service.create_dataset(db, config=config)
        run = analysis_service.run_analysis(db, batch=batch)
        print(
            f"Seeded dataset {batch.label}: {batch.counts.get('businesses')} businesses, "
            f"{batch.counts.get('transactions')} transactions."
        )
        print(
            f"Analysis run {run.id}: {run.flags_created} flags created, "
            f"{run.dq_findings_created} data-quality findings."
        )
    return 0


def _cmd_seed(args: argparse.Namespace) -> int:
    config = GeneratorConfig(
        seed=args.seed,
        business_count=args.businesses,
        transaction_count=args.transactions,
        window_months=args.months,
    )
    with SessionLocal() as db:
        seed_service.ensure_demo_users(db)
        db.commit()
        batch = seed_service.create_dataset(db, config=config)
        print(
            f"Seeded dataset {batch.label}: {batch.counts.get('businesses')} businesses, "
            f"{batch.counts.get('transactions')} transactions."
        )
        if args.analyze:
            run = analysis_service.run_analysis(db, batch=batch)
            print(
                f"Analysis run {run.id}: {run.flags_created} flags created, "
                f"{run.dq_findings_created} data-quality findings."
            )
    return 0


def _cmd_analyze(_: argparse.Namespace) -> int:
    with SessionLocal() as db:
        batch = seed_service.get_active_batch(db)
        if batch is None:
            print("No active dataset. Run `python -m app.cli seed` first.", file=sys.stderr)
            return 1
        run = analysis_service.run_analysis(db, batch=batch)
        print(
            f"Analysis run {run.id}: {run.flags_created} created, {run.flags_updated} updated, "
            f"{run.dq_findings_created} data-quality findings."
        )
    return 0


def _cmd_reset(args: argparse.Namespace) -> int:
    if not args.yes:
        print("Refusing to reset without --yes (this deletes all synthetic data).", file=sys.stderr)
        return 1
    if not settings.allow_demo_reset:
        print("Demo reset is disabled (USHURULENS_ALLOW_DEMO_RESET=false).", file=sys.stderr)
        return 1
    with SessionLocal() as db:
        result = seed_service.reset_data(db)
        print(
            f"Removed {result['transactions_removed']} transactions, "
            f"{result['flags_removed']} flags. Users and audit log retained."
        )
    return 0


def _cmd_info(_: argparse.Namespace) -> int:
    with SessionLocal() as db:
        total_batches = db.execute(select(func.count()).select_from(DatasetBatch)).scalar_one()
        active = seed_service.get_active_batch(db)
        print(f"Database: {settings.database_url}")
        print(f"Dataset batches: {total_batches}")
        if active is None:
            print("Active batch: none")
        else:
            print(f"Active batch: {active.label} (seed={active.seed})")
            print(f"  counts: {active.counts}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="app.cli", description="UshuruLens backend CLI.")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init-db", help="Create tables and demo accounts.").set_defaults(
        func=_cmd_init_db
    )

    sub.add_parser(
        "bootstrap",
        help="Create tables and demo accounts, then seed a dataset if none exists.",
    ).set_defaults(func=_cmd_bootstrap)

    seed = sub.add_parser("seed", help="Generate and persist a synthetic dataset.")
    seed.add_argument("--seed", type=int, default=settings.default_seed)
    seed.add_argument("--businesses", type=int, default=settings.default_business_count)
    seed.add_argument("--transactions", type=int, default=settings.default_transaction_count)
    seed.add_argument("--months", type=int, default=settings.dataset_window_months)
    seed.add_argument("--no-analyze", dest="analyze", action="store_false", default=True)
    seed.set_defaults(func=_cmd_seed)

    sub.add_parser("analyze", help="Run analytics on the active dataset.").set_defaults(
        func=_cmd_analyze
    )

    reset = sub.add_parser("reset", help="Delete all synthetic data (keeps users + audit log).")
    reset.add_argument("--yes", action="store_true", help="Confirm the destructive operation.")
    reset.set_defaults(func=_cmd_reset)

    sub.add_parser("info", help="Show the active dataset and row counts.").set_defaults(
        func=_cmd_info
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
