"""Deterministic synthetic dataset generation.

Pure generation (no database dependency) so it can be unit-tested for determinism, plus a
service function that persists the result. See ``docs/DATA.md`` and ADR-005.

All identifiers, names, distributions and anomalies are fabricated for this educational
prototype. No real taxpayer data is used.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

from app.core.constants import COUNTIES
from app.core.enums import BusinessStatus, PaymentChannel, Sector, SizeCategory, TransactionStatus
from app.utils.money import to_decimal

SECTOR_WEIGHTS: dict[str, float] = {
    Sector.RETAIL.value: 0.20,
    Sector.HOSPITALITY.value: 0.14,
    Sector.TRANSPORT.value: 0.12,
    Sector.CONSTRUCTION.value: 0.10,
    Sector.PROFESSIONAL_SERVICES.value: 0.12,
    Sector.AGRICULTURE.value: 0.10,
    Sector.MANUFACTURING.value: 0.10,
    Sector.WHOLESALE.value: 0.12,
}

# Invented log-normal means (natural log of KES) and a shared spread. Documented as fabricated.
SECTOR_LOG_MEAN: dict[str, float] = {
    Sector.RETAIL.value: 9.4,
    Sector.HOSPITALITY.value: 9.2,
    Sector.TRANSPORT.value: 9.6,
    Sector.CONSTRUCTION.value: 10.6,
    Sector.PROFESSIONAL_SERVICES.value: 10.2,
    Sector.AGRICULTURE.value: 9.8,
    Sector.MANUFACTURING.value: 10.4,
    Sector.WHOLESALE.value: 10.0,
}

SIZE_WEIGHTS: dict[str, float] = {
    SizeCategory.MICRO.value: 0.60,
    SizeCategory.SMALL.value: 0.30,
    SizeCategory.MEDIUM.value: 0.10,
}
SIZE_VOLUME_MULTIPLIER: dict[str, float] = {
    SizeCategory.MICRO.value: 1.0,
    SizeCategory.SMALL.value: 3.5,
    SizeCategory.MEDIUM.value: 12.0,
}

CHANNEL_WEIGHTS: dict[str, float] = {
    PaymentChannel.CASH.value: 0.35,
    PaymentChannel.MOBILE.value: 0.30,
    PaymentChannel.CARD.value: 0.18,
    PaymentChannel.BANK_TRANSFER.value: 0.14,
    PaymentChannel.OTHER.value: 0.03,
}

STATUS_WEIGHTS: dict[str, float] = {
    TransactionStatus.COMPLETED.value: 0.96,
    TransactionStatus.PENDING.value: 0.03,
    TransactionStatus.REVERSED.value: 0.01,
}

NAME_PREFIXES = [
    "Demo Business",
    "Sample Enterprise",
    "Demo Suppliers",
    "Synthetic Traders",
    "Sample Merchants",
]

MIN_AMOUNT = 30.0
MAX_AMOUNT = 5_000_000.0

# Log-normal spread used for a business's own transaction amounts. Kept moderate so a
# business's amounts are plausibly consistent (R02 then fires mainly on seeded anomalies
# rather than on ordinary variation).
AMOUNT_SIGMA = 0.70


@dataclass(slots=True)
class GeneratorConfig:
    """Configurable generation parameters (all defaults are demo values)."""

    seed: int = 42
    business_count: int = 300
    transaction_count: int = 10_000
    window_months: int = 9
    # Seeded anomaly rates (fractions of transactions).
    mismatch_rate: float = 0.030
    unusual_amount_rate: float = 0.015
    repeated_ref_rate: float = 0.008
    # Seeded data-quality defect rates.
    dq_missing_rate: float = 0.004
    dq_nonpositive_rate: float = 0.0015
    dq_bad_date_rate: float = 0.002
    dq_invalid_category_rate: float = 0.002
    dq_gross_mismatch_rate: float = 0.002
    # Business-level activity changes.
    burst_business_rate: float = 0.05
    drop_business_count: int = 4

    def to_metadata(self) -> dict[str, object]:
        return {
            "seed": self.seed,
            "business_count": self.business_count,
            "transaction_count": self.transaction_count,
            "window_months": self.window_months,
            "mismatch_rate": self.mismatch_rate,
            "unusual_amount_rate": self.unusual_amount_rate,
            "repeated_ref_rate": self.repeated_ref_rate,
        }


@dataclass(frozen=True, slots=True)
class BusinessSeed:
    business_ref: str
    name: str
    sector: str | None
    county: str
    size_category: str
    registered_on: date
    registration_age_months: int
    status: str


@dataclass(frozen=True, slots=True)
class TransactionSeed:
    transaction_ref: str
    external_ref: str | None
    business_ref: str
    occurred_at: datetime | None
    amount: Decimal
    declared_amount: Decimal | None
    sector: str | None
    payment_channel: str | None
    status: str | None


@dataclass(frozen=True, slots=True)
class ReturnSeed:
    """A declared monthly return (reference data; produced only by CSV import)."""

    return_ref: str
    business_ref: str
    period: str
    reported_turnover: Decimal
    computed_transaction_total: Decimal | None
    illustrative_tax_due: Decimal | None
    payment_amount: Decimal | None
    filing_status: str | None
    filing_date: date | None


@dataclass(slots=True)
class GeneratedDataset:
    config: GeneratorConfig
    window_start: datetime
    window_end: datetime
    businesses: list[BusinessSeed] = field(default_factory=list)
    transactions: list[TransactionSeed] = field(default_factory=list)
    returns: list[ReturnSeed] = field(default_factory=list)

    @property
    def counts(self) -> dict[str, object]:
        return {
            **self.config.to_metadata(),
            "businesses": len(self.businesses),
            "transactions": len(self.transactions),
            "returns": len(self.returns),
            "window_start": self.window_start.date().isoformat(),
            "window_end": self.window_end.date().isoformat(),
            # Full timestamps let the analysis stage derive its "as-of" reference date.
            "window_start_ts": self.window_start.isoformat(),
            "window_end_ts": self.window_end.isoformat(),
        }


def _weighted(rng: random.Random, weights: dict[str, float]) -> str:
    keys = list(weights)
    return rng.choices(keys, weights=[weights[k] for k in keys], k=1)[0]


def _months_between(start: date, end: date) -> int:
    months = (end.year - start.year) * 12 + (end.month - start.month)
    if end.day < start.day:
        months -= 1
    return max(months, 0)


def _round_amount(value: float) -> Decimal:
    clamped = min(max(value, MIN_AMOUNT), MAX_AMOUNT)
    return to_decimal(round(clamped, 2))


def generate_dataset(config: GeneratorConfig) -> GeneratedDataset:
    """Generate a deterministic synthetic dataset for the given configuration."""
    rng = random.Random(config.seed)

    window_end_date = date.today()
    window_start_date = window_end_date - timedelta(days=int(config.window_months * 30))
    window_start = datetime.combine(window_start_date, time(0, 0), tzinfo=UTC)
    window_end = datetime.combine(window_end_date, time(23, 59), tzinfo=UTC)
    total_days = max((window_end_date - window_start_date).days, 1)

    businesses: list[BusinessSeed] = []
    for index in range(1, config.business_count + 1):
        sector = _weighted(rng, SECTOR_WEIGHTS)
        size = _weighted(rng, SIZE_WEIGHTS)
        # ~2% of businesses register inside the window so early transactions predate
        # registration, exercising the DQ07 relationship check.
        if rng.random() < 0.02:
            registered_on = window_start_date + timedelta(days=rng.randint(60, 200))
        else:
            registered_on = window_start_date - timedelta(days=rng.randint(30, 2200))
        status = (
            BusinessStatus.INACTIVE.value if rng.random() < 0.08 else BusinessStatus.ACTIVE.value
        )
        businesses.append(
            BusinessSeed(
                business_ref=f"SB-{index:06d}",
                name=f"{rng.choice(NAME_PREFIXES)} {index}",
                sector=sector,
                county=rng.choice(COUNTIES),
                size_category=size,
                registered_on=registered_on,
                registration_age_months=_months_between(registered_on, window_end_date),
                status=status,
            )
        )

    # Transaction volume is weighted by business size so larger businesses dominate.
    weights = [SIZE_VOLUME_MULTIPLIER[b.size_category] for b in businesses]
    transactions: list[TransactionSeed] = []

    for i in range(1, config.transaction_count + 1):
        business = rng.choices(businesses, weights=weights, k=1)[0]
        log_mean = SECTOR_LOG_MEAN[business.sector]
        amount = _round_amount(
            rng.lognormvariate(log_mean, AMOUNT_SIGMA)
            * SIZE_VOLUME_MULTIPLIER[business.size_category]
        )
        declared_amount: Decimal | None = to_decimal(float(amount) * rng.uniform(0.95, 1.02))

        roll = rng.random()
        if roll < config.mismatch_rate:
            # Modestly-high amount with a far-lower declared value → R01, while staying
            # within this business's own typical spread so R02 is not inflated.
            amount = _round_amount(float(amount) * rng.uniform(1.8, 4.0))
            declared_amount = to_decimal(float(amount) * rng.uniform(0.05, 0.25))
        elif roll < config.mismatch_rate + config.unusual_amount_rate:
            amount = _round_amount(float(amount) * rng.uniform(8, 20))
            declared_amount = to_decimal(float(amount) * rng.uniform(0.95, 1.02))

        day_offset = rng.randrange(total_days)
        # Mild weekday bias (fewer weekend transactions).
        occurred_date = window_start_date + timedelta(days=day_offset)
        if occurred_date.weekday() >= 5 and rng.random() < 0.45:
            occurred_date = window_start_date + timedelta(
                days=(day_offset + rng.randrange(1, 3)) % total_days
            )
        occurred_at = datetime.combine(
            occurred_date,
            time(rng.randrange(24), rng.randrange(60), tzinfo=UTC),
            tzinfo=UTC,
        )

        transactions.append(
            TransactionSeed(
                transaction_ref=f"TX-{i:08d}",
                external_ref=f"SRC-{i:08d}",
                business_ref=business.business_ref,
                occurred_at=occurred_at,
                amount=amount,
                declared_amount=declared_amount,
                sector=business.sector,
                payment_channel=_weighted(rng, CHANNEL_WEIGHTS),
                status=_weighted(rng, STATUS_WEIGHTS),
            )
        )

    _inject_repeated_refs(rng, transactions, config)
    _inject_activity_changes(rng, transactions, businesses, window_start_date, total_days, config)
    _inject_data_quality_defects(rng, transactions, window_start, window_end, config)

    return GeneratedDataset(
        config=config,
        window_start=window_start,
        window_end=window_end,
        businesses=businesses,
        transactions=transactions,
    )


def _inject_repeated_refs(
    rng: random.Random, transactions: list[TransactionSeed], config: GeneratorConfig
) -> None:
    """Give a small share of transactions a source reference already used elsewhere."""
    count = len(transactions)
    repeats = int(count * config.repeated_ref_rate)
    if repeats < 1:
        return
    # A handful of references repeat several times to exercise R04's high severity.
    heavy_refs = [
        transactions[rng.randrange(count)].external_ref for _ in range(max(1, repeats // 8))
    ]
    for _ in range(repeats):
        target = rng.randrange(count)
        source = transactions[rng.randrange(count)]
        ref = heavy_refs[0] if heavy_refs and rng.random() < 0.25 else source.external_ref
        txn = transactions[target]
        transactions[target] = TransactionSeed(
            transaction_ref=txn.transaction_ref,
            external_ref=ref,
            business_ref=txn.business_ref,
            occurred_at=txn.occurred_at,
            amount=txn.amount,
            declared_amount=txn.declared_amount,
            sector=txn.sector,
            payment_channel=txn.payment_channel,
            status=txn.status,
        )


def _inject_activity_changes(
    rng: random.Random,
    transactions: list[TransactionSeed],
    businesses: list[BusinessSeed],
    window_start_date: date,
    total_days: int,
    config: GeneratorConfig,
) -> None:
    """Create recent bursts (R03 increase) and quiet recent periods (R03 decrease)."""
    by_business: dict[str, list[int]] = {}
    for idx, txn in enumerate(transactions):
        by_business.setdefault(txn.business_ref, []).append(idx)

    recent_start = window_start_date + timedelta(days=max(total_days - 25, 1))
    baseline_start = window_start_date + timedelta(days=max(total_days - 115, 1))

    def baseline_count(ref: str) -> int:
        return sum(
            1
            for idx in by_business.get(ref, [])
            if baseline_start <= transactions[idx].occurred_at.date() < recent_start
        )

    eligible = sorted(
        (b for b in businesses if len(by_business.get(b.business_ref, [])) >= 6),
        key=lambda b: (-len(by_business[b.business_ref]), b.business_ref),
    )

    # Bursts: add many transactions in the last 25 days for the busiest businesses.
    burst_targets = eligible[: max(2, int(len(eligible) * config.burst_business_rate))]
    next_index = len(transactions) + 1
    for business in burst_targets:
        if baseline_count(business.business_ref) < 8:
            continue
        for _ in range(rng.randint(25, 70)):
            day = recent_start + timedelta(days=rng.randrange(1, 26))
            if day > window_start_date + timedelta(days=total_days):
                day = window_start_date + timedelta(days=total_days)
            amount = _round_amount(
                rng.lognormvariate(SECTOR_LOG_MEAN[business.sector], AMOUNT_SIGMA)
                * SIZE_VOLUME_MULTIPLIER[business.size_category]
            )
            transactions.append(
                TransactionSeed(
                    transaction_ref=f"TX-{next_index:08d}",
                    external_ref=f"SRC-{next_index:08d}",
                    business_ref=business.business_ref,
                    occurred_at=datetime.combine(
                        day, time(rng.randrange(24), rng.randrange(60), tzinfo=UTC), tzinfo=UTC
                    ),
                    amount=amount,
                    declared_amount=to_decimal(float(amount) * rng.uniform(0.95, 1.02)),
                    sector=business.sector,
                    payment_channel=_weighted(rng, CHANNEL_WEIGHTS),
                    status=_weighted(rng, STATUS_WEIGHTS),
                )
            )
            next_index += 1

    # Drops: move recent transactions into the baseline window for a few businesses.
    quiet_targets = eligible[len(burst_targets) : len(burst_targets) + config.drop_business_count]
    for business in quiet_targets:
        if baseline_count(business.business_ref) < 8:
            continue
        for idx in by_business.get(business.business_ref, []):
            txn = transactions[idx]
            if txn.occurred_at.date() >= recent_start:
                moved_day = baseline_start + timedelta(
                    days=rng.randrange(0, max((recent_start - baseline_start).days, 1))
                )
                transactions[idx] = TransactionSeed(
                    transaction_ref=txn.transaction_ref,
                    external_ref=txn.external_ref,
                    business_ref=txn.business_ref,
                    occurred_at=datetime.combine(
                        moved_day,
                        time(rng.randrange(24), rng.randrange(60), tzinfo=UTC),
                        tzinfo=UTC,
                    ),
                    amount=txn.amount,
                    declared_amount=txn.declared_amount,
                    sector=txn.sector,
                    payment_channel=txn.payment_channel,
                    status=txn.status,
                )


def _inject_data_quality_defects(
    rng: random.Random,
    transactions: list[TransactionSeed],
    window_start: datetime,
    window_end: datetime,
    config: GeneratorConfig,
) -> None:
    """Introduce a small number of data-quality defects for the quality dashboard."""
    count = len(transactions)
    used: set[int] = set()

    def pick(rate: float) -> int | None:
        for _ in range(8):
            idx = rng.randrange(count)
            if idx not in used:
                used.add(idx)
                return idx
        return None

    def replace(idx: int, **changes: object) -> None:
        txn = transactions[idx]
        transactions[idx] = TransactionSeed(
            transaction_ref=txn.transaction_ref,
            external_ref=txn.external_ref,
            business_ref=txn.business_ref,
            occurred_at=changes.get("occurred_at", txn.occurred_at),  # type: ignore[arg-type]
            amount=changes.get("amount", txn.amount),  # type: ignore[arg-type]
            declared_amount=changes.get("declared_amount", txn.declared_amount),  # type: ignore[arg-type]
            sector=changes.get("sector", txn.sector),  # type: ignore[arg-type]
            payment_channel=changes.get("payment_channel", txn.payment_channel),  # type: ignore[arg-type]
            status=changes.get("status", txn.status),  # type: ignore[arg-type]
        )

    for _ in range(int(count * config.dq_missing_rate)):
        idx = pick(config.dq_missing_rate)
        if idx is not None:
            field_name = rng.choice(["sector", "payment_channel", "status"])
            replace(idx, **{field_name: None})

    for _ in range(int(count * config.dq_nonpositive_rate)):
        idx = pick(config.dq_nonpositive_rate)
        if idx is not None:
            replace(idx, amount=Decimal("0.00"))

    for _ in range(int(count * config.dq_bad_date_rate)):
        idx = pick(config.dq_bad_date_rate)
        if idx is not None:
            offset = rng.choice([-1, 1]) * rng.randint(30, 400)
            replace(
                idx,
                occurred_at=(window_start if offset < 0 else window_end) + timedelta(days=offset),
            )

    for _ in range(int(count * config.dq_invalid_category_rate)):
        idx = pick(config.dq_invalid_category_rate)
        if idx is not None:
            replace(
                idx,
                sector=rng.choice(["Unspecified", "N/A"]),
                payment_channel=rng.choice(["Cheque", "Voucher"]),
            )

    for _ in range(int(count * config.dq_gross_mismatch_rate)):
        idx = pick(config.dq_gross_mismatch_rate)
        if idx is not None:
            amount = _round_amount(rng.uniform(80_000, 400_000))
            replace(idx, amount=amount, declared_amount=to_decimal(float(amount) * 0.08))
