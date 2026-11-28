"""Unit tests for the pure logic: money, CSV safety, pagination, rules and DQ checks.

These run without a database, so failures point directly at the analytical core rather than
at wiring.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest

from app.core.config import Settings
from app.core.errors import ApiError
from app.data_quality.checks import run_checks
from app.rules.config import RuleThresholds
from app.rules.engine import run_rules
from app.rules.types import BusinessRecord, TxnRecord
from app.services import import_service
from app.utils.csv_safety import build_csv, neutralise_csv_cell
from app.utils.money import format_kes, format_money, percent, to_decimal
from app.utils.pagination import Page, normalise

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def make_txn(
    txn_id: int,
    *,
    amount: str = "1000.00",
    declared: str | None = "1000.00",
    external_ref: str | None = "EXT-1",
    sector: str | None = "Retail",
    channel: str | None = "Cash",
    status: str | None = "completed",
    occurred_at: datetime | None = None,
    business_id: int = 1,
) -> TxnRecord:
    return TxnRecord(
        id=txn_id,
        transaction_ref=f"TXN-{txn_id:04d}",
        external_ref=external_ref,
        business_id=business_id,
        occurred_at=occurred_at or NOW,
        amount=Decimal(amount),
        declared_amount=None if declared is None else Decimal(declared),
        sector=sector,
        payment_channel=channel,
        status=status,
    )


# --------------------------------------------------------------------------- money


def test_to_decimal_quantises_and_handles_none() -> None:
    assert to_decimal(None) is None
    assert to_decimal("10.005") == Decimal("10.01")  # ROUND_HALF_UP
    assert to_decimal(3) == Decimal("3.00")


def test_money_formatting() -> None:
    assert format_money("1234567.891") == "1,234,567.89"
    assert format_money(None) == "—"
    assert format_kes("1000") == "KES 1,000.00"
    assert format_kes(None) == "—"


def test_percent_is_division_safe() -> None:
    assert percent(Decimal(25), Decimal(100)) == 25.0
    assert percent(Decimal(1), Decimal(0)) == 0.0


# --------------------------------------------------------------------------- csv safety


@pytest.mark.parametrize("payload", ["=1+1", "+SUM(A1)", "-2+3", "@cmd", "\tlead"])
def test_neutralise_blocks_formula_injection(payload: str) -> None:
    assert neutralise_csv_cell(payload) == "'" + payload


def test_neutralise_leaves_safe_and_numeric_values_untouched() -> None:
    assert neutralise_csv_cell("normal text") == "normal text"
    assert neutralise_csv_cell(42) == 42
    assert neutralise_csv_cell(None) == ""


def test_build_csv_includes_metadata_and_headers() -> None:
    document = build_csv(["ref", "amount"], [["TXN-1", "10.00"]], metadata=[("dataset", "seed-7")])
    lines = document.splitlines()
    assert lines[0] == "# dataset: seed-7"
    assert lines[1] == "ref,amount"
    assert lines[2] == "TXN-1,10.00"


# --------------------------------------------------------------------------- pagination


def test_normalise_clamps_bounds() -> None:
    assert normalise(None, None) == (1, 25)
    assert normalise(0, 1000) == (1, 100)
    assert normalise(-5, -1) == (1, 1)


def test_page_computes_page_count() -> None:
    assert Page(items=[], total=0, page=1, page_size=25).pages == 0
    assert Page(items=[], total=51, page=1, page_size=25).pages == 3


# --------------------------------------------------------------------------- rules


def test_r01_flags_large_amount_mismatch_as_high() -> None:
    txn = make_txn(1, amount="100000.00", declared="50000.00")
    matches = [m for m in run_rules([txn], {}).matches if m.rule_code == "R01"]
    assert len(matches) == 1
    assert matches[0].severity.value == "high"
    assert matches[0].transaction_id == 1


def test_r01_ignores_small_mismatch_and_missing_declared() -> None:
    thresholds = RuleThresholds()
    small = make_txn(1, amount="1000.00", declared="900.00")  # below absolute threshold
    missing = make_txn(2, declared=None)
    codes = {m.rule_code for m in run_rules([small, missing], {}).matches}
    assert "R01" not in codes
    assert thresholds.r01_absolute_threshold == Decimal("10000")


def test_r04_flags_repeated_reference() -> None:
    txns = [make_txn(1, external_ref="DUP-1"), make_txn(2, external_ref="DUP-1")]
    matches = [m for m in run_rules(txns, {}).matches if m.rule_code == "R04"]
    assert len(matches) == 2
    assert all(m.severity.value == "medium" for m in matches)
    assert matches[0].matched_values["occurrence_count"] == 2


def test_rule_engine_is_deterministic() -> None:
    txns = [
        make_txn(1, amount="500000.00", declared="1000.00", external_ref="X"),
        make_txn(2, amount="500000.00", declared="1000.00", external_ref="X"),
    ]
    first = run_rules(txns, {}, reference_date=NOW)
    second = run_rules(txns, {}, reference_date=NOW)
    assert first.per_rule_counts == second.per_rule_counts
    assert [m.rule_code for m in first.matches] == [m.rule_code for m in second.matches]


# --------------------------------------------------------------------------- data quality


def _dq(txns: list[TxnRecord]) -> list[str]:
    findings = run_checks(txns, {}, window_start=NOW - timedelta(days=30), window_end=NOW, now=NOW)
    return [f.check_code for f in findings]


def test_dq01_flags_missing_required_values() -> None:
    assert "DQ01" in _dq([make_txn(1, sector=None)])


def test_dq02_flags_non_positive_amount() -> None:
    assert "DQ02" in _dq([make_txn(1, amount="0.00")])


def test_dq03_flags_future_dates() -> None:
    future = make_txn(1, occurred_at=NOW + timedelta(days=10))
    assert "DQ03" in _dq([future])


def test_dq03_flags_missing_date() -> None:
    txn = TxnRecord(
        id=1,
        transaction_ref="TXN-0001",
        external_ref=None,
        business_id=1,
        occurred_at=None,
        amount=Decimal("10.00"),
        declared_amount=None,
        sector="Retail",
        payment_channel="Cash",
        status="completed",
    )
    assert "DQ03" in _dq([txn])


def test_clean_record_has_no_findings() -> None:
    clean = make_txn(1, occurred_at=NOW - timedelta(days=1))
    assert _dq([clean]) == []


def test_run_checks_uses_business_records_without_error() -> None:
    business = BusinessRecord(
        id=1,
        business_ref="B-1",
        name="Demo",
        sector="Retail",
        size_category="Micro",
        registered_on=date(2024, 1, 1),
    )
    findings = run_checks(
        [make_txn(1, occurred_at=NOW - timedelta(days=1))],
        {1: business},
        window_start=NOW - timedelta(days=30),
        window_end=NOW,
        now=NOW,
    )
    assert findings == []


# --------------------------------------------------------------------------- #
# CSV import service
# --------------------------------------------------------------------------- #
IMPORT_HEADER = (
    "record_type,business_ref,name,sector,county,size_category,registered_on,status,"
    "transaction_ref,occurred_at,amount,declared_amount,external_ref,payment_channel"
)


def _csv(*rows: str) -> bytes:
    return ("\n".join([IMPORT_HEADER, *rows]) + "\n").encode("utf-8")


BUSINESS_ROW = "business,SB-000001,Demo Retail Ltd,Retail,Nairobi,micro,2023-01-15,active,,,,,,"


def _txn_row(
    ref: str,
    *,
    business_ref: str = "SB-000001",
    occurred: str = "2025-04-01T09:30:00Z",
    amount: str = "10.00",
    declared: str = "",
    external: str = "",
    channel: str = "",
) -> str:
    """Build a transaction row that lines up with the shared header."""
    blanks = ",,,,,,,"
    return (
        f"transaction,{business_ref}{blanks}{ref},{occurred},{amount},"
        f"{declared},{external},{channel}"
    )


def test_csv_import_builds_generated_dataset() -> None:
    dataset = import_service.build_dataset_from_csv(
        _csv(
            BUSINESS_ROW,
            _txn_row(
                "TXN-0001", amount="1000.00", declared="1000.00", external="EXT-1", channel="Mobile"
            ),
        )
    )
    assert [b.business_ref for b in dataset.businesses] == ["SB-000001"]
    assert len(dataset.transactions) == 1
    txn = dataset.transactions[0]
    assert txn.amount == Decimal("1000.00")
    assert txn.declared_amount == Decimal("1000.00")
    assert txn.external_ref == "EXT-1"
    assert txn.payment_channel == "Mobile"
    assert txn.occurred_at.tzinfo is not None
    assert dataset.counts["businesses"] == 1
    assert dataset.counts["transactions"] == 1
    assert dataset.window_start == dataset.window_end


def test_csv_import_derives_registration_age_when_omitted() -> None:
    dataset = import_service.build_dataset_from_csv(_csv(BUSINESS_ROW, _txn_row("TXN-0001")))
    assert dataset.businesses[0].registration_age_months > 0
    # A blank declared amount is allowed (R01 then has nothing to compare).
    assert dataset.transactions[0].declared_amount is None


def test_csv_import_allows_nonpositive_amount_for_dq02() -> None:
    dataset = import_service.build_dataset_from_csv(
        _csv(BUSINESS_ROW, _txn_row("TXN-0001", amount="0.00"))
    )
    assert dataset.transactions[0].amount == Decimal("0.00")


def test_csv_import_keeps_blank_business_sector_as_null() -> None:
    blank_sector = "business,SB-000001,Demo Retail Ltd,,Nairobi,micro,2023-01-15,active,,,,,,"
    dataset = import_service.build_dataset_from_csv(_csv(blank_sector, _txn_row("TXN-0001")))
    assert dataset.businesses[0].sector is None


def test_csv_import_keeps_blank_transaction_date_as_null() -> None:
    dataset = import_service.build_dataset_from_csv(
        _csv(BUSINESS_ROW, _txn_row("TXN-0001", occurred=""))
    )
    assert dataset.transactions[0].occurred_at is None
    # With no dated rows the window falls back to "now" instead of failing.
    assert dataset.window_start == dataset.window_end


@pytest.mark.parametrize(
    "row",
    [
        # unknown business reference
        _txn_row("TXN-0001", business_ref="SB-999999"),
        # invalid business sector
        "business,SB-000002,Bad Sector,Nonexistent,Nairobi,micro,2023-01-15,active,,,,,,",
        # missing required business name
        "business,SB-000003,,Retail,Nairobi,micro,2023-01-15,active,,,,,,",
        # unparseable amount is rejected (0.00 above is *allowed* and left to DQ02)
        _txn_row("TXN-0001", amount="not-a-number"),
    ],
)
def test_csv_import_rejects_invalid_rows(row: str) -> None:
    with pytest.raises(ApiError) as excinfo:
        import_service.build_dataset_from_csv(_csv(row))
    assert excinfo.value.details, "rejection must carry per-row details"


def test_csv_import_requires_record_type_column() -> None:
    with pytest.raises(ApiError):
        import_service.build_dataset_from_csv(b"business_ref,name\nSB-1,Demo\n")


def test_csv_import_rejects_duplicate_transaction_refs() -> None:
    dup = _txn_row("TXN-0001")
    with pytest.raises(ApiError) as excinfo:
        import_service.build_dataset_from_csv(_csv(BUSINESS_ROW, dup, dup))
    assert any(detail["field"] == "transaction_ref" for detail in excinfo.value.details)


def test_csv_import_rejects_empty_file() -> None:
    with pytest.raises(ApiError):
        import_service.build_dataset_from_csv(b"")


def test_build_import_label_is_slugged_and_unique() -> None:
    label = import_service.build_import_label(
        "My Demo (v2).CSV", datetime(2026, 11, 26, tzinfo=UTC)
    )
    assert label == "import-my-demo-v2-20261126T000000Z"


# --------------------------------------------------------------------------- #
# Configuration
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("prefix", ["postgres://", "postgresql://"])
def test_settings_normalise_driverless_postgres_urls(prefix: str) -> None:
    """Managed hosts hand out URLs without a driver; SQLAlchemy needs psycopg 3 spelled out."""
    settings = Settings(database_url=f"{prefix}u:p@host:5432/db")
    assert settings.database_url == "postgresql+psycopg://u:p@host:5432/db"


def test_settings_leave_explicit_driver_and_sqlite_urls_untouched() -> None:
    assert (
        Settings(database_url="postgresql+psycopg://u:p@h/db").database_url
        == "postgresql+psycopg://u:p@h/db"
    )
    assert Settings(database_url="sqlite:///./x.db").database_url == "sqlite:///./x.db"
