"""Admin CSV import: turn an uploaded CSV into the existing dataset pipeline.

The importer is deliberately narrow and defensive:

* one CSV with a ``record_type`` column holding ``business``, ``transaction`` and
  (optionally) ``return`` rows;
* the import reflects how real submissions arrive: **genuinely missing values are kept
  as-is** rather than rejected. A blank business ``sector`` or a blank transaction
  ``occurred_at`` is stored as NULL and reported later by the data-quality checks
  (DQ01/DQ03), not blocked at import time. Values are never fabricated or repaired;
* **business** rows still validate the values that *are* present: a non-blank ``sector``
  or ``size_category`` must be a known value, because those columns are real enums in the
  database (an unknown value would otherwise surface as an opaque integrity error);
* **transaction** rows keep their free-text categoricals, so the normal data-quality checks
  (DQ01–DQ07) report bad values instead of the import silently rejecting the file — this
  matches how generated data is validated downstream;
* **return** rows are declared monthly filings; their enums are validated strictly like
  businesses, and the return is only reference data (not yet part of the rule engine);
* the import is **all-or-nothing** for structural problems (unknown refs, unparseable
  numbers, duplicate ids): a single such row rejects the whole file with per-row error
  details and nothing is persisted;
* ``business_ref``, ``transaction_ref`` and ``return_ref`` are unique across the *whole*
  database, so the caller also rejects references that already exist (see
  :func:`find_conflicting_refs`).

Imported records flow through :mod:`app.services.seed_service` and
:mod:`app.services.analysis_service`, so they are analysed by exactly the same rule engine
as generated data. Only synthetic / demo data should ever be uploaded.
"""

from __future__ import annotations

import csv
import io
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import InstrumentedAttribute

from app.core.enums import BusinessStatus, FilingStatus, Sector, SizeCategory
from app.core.errors import bad_request
from app.models.business import Business
from app.models.monthly_return import MonthlyReturn
from app.models.transaction import Transaction
from app.services.generator import (
    BusinessSeed,
    GeneratedDataset,
    GeneratorConfig,
    ReturnSeed,
    TransactionSeed,
)
from app.utils.money import to_decimal

BUSINESS_RECORD_TYPE = "business"
TRANSACTION_RECORD_TYPE = "transaction"
RETURN_RECORD_TYPE = "return"

# Safety limits so a hostile or accidental upload cannot exhaust memory.
MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_ROWS = 50_000
MAX_REPORTED_ERRORS = 50

# Column lengths mirror the database columns, so overlong values fail with a clear 400
# instead of a database error.
MAX_BUSINESS_REF = 20
MAX_TRANSACTION_REF = 24
MAX_RETURN_REF = 40
MAX_EXTERNAL_REF = 24
MAX_NAME = 120
MAX_COUNTY = 60
MAX_TXN_SECTOR = 60
MAX_TXN_CHANNEL = 40
MAX_TXN_STATUS = 30
MAX_PERIOD = 7

# Only *structural* fields are required. ``sector`` (business) and ``occurred_at``
# (transaction) may be blank: real submissions arrive that way, so the value is stored as
# NULL and reported by the data-quality checks instead of rejecting the whole file.
REQUIRED_BUSINESS_FIELDS: tuple[str, ...] = (
    "business_ref",
    "name",
    "county",
    "size_category",
    "registered_on",
)
REQUIRED_TRANSACTION_FIELDS: tuple[str, ...] = (
    "transaction_ref",
    "business_ref",
    "amount",
)
REQUIRED_RETURN_FIELDS: tuple[str, ...] = (
    "return_ref",
    "business_ref",
    "period",
    "reported_turnover",
)

_SECTOR_VALUES = sorted(member.value for member in Sector)
_SIZE_VALUES = sorted(member.value for member in SizeCategory)
_STATUS_VALUES = sorted(member.value for member in BusinessStatus)
_FILING_VALUES = sorted(member.value for member in FilingStatus)
_SECTOR_LIST = ", ".join(_SECTOR_VALUES)
_SIZE_LIST = ", ".join(_SIZE_VALUES)
_STATUS_LIST = ", ".join(_STATUS_VALUES)
_FILING_LIST = ", ".join(_FILING_VALUES)

# Seed used on imported batches (0 marks "not a generated seed").
IMPORT_SEED = 0

ErrorSink = Callable[[int, str, str], None]


@dataclass(frozen=True, slots=True)
class ColumnSpec:
    """A documented column of the import template."""

    name: str
    applies_to: str
    required: bool
    description: str


# Public column reference — kept here so the API docs and the UI can stay in step.
COLUMNS: tuple[ColumnSpec, ...] = (
    ColumnSpec("record_type", "all", True, "'business', 'transaction' or 'return'."),
    ColumnSpec(
        "business_ref",
        "both",
        True,
        "Stable id. Transactions reference the id defined by a business row.",
    ),
    ColumnSpec("name", "business", True, "Business display name."),
    ColumnSpec("sector", "business", False, f"One of: {_SECTOR_LIST}. Blank is allowed."),
    ColumnSpec("county", "business", True, "County label."),
    ColumnSpec("size_category", "business", True, f"One of: {_SIZE_LIST}."),
    ColumnSpec("registered_on", "business", True, "ISO date, e.g. 2024-01-31."),
    ColumnSpec(
        "status",
        "both",
        False,
        f"Business status on business rows ({_STATUS_LIST}); else transaction status free text.",
    ),
    ColumnSpec(
        "registration_age_months",
        "business",
        False,
        "Integer; derived from registered_on when omitted.",
    ),
    ColumnSpec("transaction_ref", "transaction", True, "Unique per file."),
    ColumnSpec(
        "occurred_at",
        "transaction",
        False,
        "ISO date-time, e.g. 2025-04-01T09:30:00Z. Blank is allowed.",
    ),
    ColumnSpec("amount", "transaction", True, "Recorded amount in KES; must be numeric."),
    ColumnSpec("declared_amount", "transaction", False, "Numeric; drives the R01/DQ05 checks."),
    ColumnSpec("external_ref", "transaction", False, "Source-system reference (may repeat)."),
    ColumnSpec("payment_channel", "transaction", False, "Free text; validated by DQ06."),
    ColumnSpec("return_ref", "return", True, "Unique per file."),
    ColumnSpec("period", "return", True, "Accounting period, 'YYYY-MM'."),
    ColumnSpec("reported_turnover", "return", True, "Reported turnover in KES; must be numeric."),
    ColumnSpec(
        "computed_transaction_total",
        "return",
        False,
        "Numeric; turnover computed from the business's transactions.",
    ),
    ColumnSpec(
        "illustrative_tax_due",
        "return",
        False,
        "Numeric; illustrative figure only, not a real assessment.",
    ),
    ColumnSpec("payment_amount", "return", False, "Numeric; amount paid against the return."),
    ColumnSpec("filing_status", "return", False, f"One of: {_FILING_LIST}."),
    ColumnSpec("filing_date", "return", False, "ISO date, e.g. 2025-05-20."),
)


def _months_between(start: date, end: date) -> int:
    months = (end.year - start.year) * 12 + (end.month - start.month)
    if end.day < start.day:
        months -= 1
    return max(months, 0)


def _parse_datetime(value: str) -> datetime | None:
    text = value.strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed


def _parse_date(value: str) -> date | None:
    text = value.strip()
    if not text:
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def _parse_amount(value: str) -> Decimal | None:
    text = value.strip().replace(",", "")
    if not text:
        return None
    try:
        amount = Decimal(text)
    except InvalidOperation:
        return None
    if not amount.is_finite():
        return None
    return to_decimal(amount)


def _is_valid_period(value: str) -> bool:
    """True for an accounting period formatted ``YYYY-MM``."""
    if len(value) != MAX_PERIOD or value[4] != "-":
        return False
    year, _, month = value.partition("-")
    return year.isdigit() and month.isdigit() and 1 <= int(month) <= 12


def _check_length(value: str, limit: int, field: str, line_no: int, add_error: ErrorSink) -> bool:
    if len(value) > limit:
        add_error(line_no, field, f"Exceeds the maximum length of {limit} characters.")
        return False
    return True


def _parse_business(
    record: dict[str, str],
    line_no: int,
    add_error: ErrorSink,
    seen_refs: set[str],
) -> BusinessSeed | None:
    ok = True

    for field in REQUIRED_BUSINESS_FIELDS:
        if not record.get(field, "").strip():
            add_error(line_no, field, f"Required value for '{field}' is missing.")
            ok = False

    business_ref = record.get("business_ref", "")
    if business_ref:
        if business_ref in seen_refs:
            add_error(line_no, "business_ref", f"Duplicate business_ref '{business_ref}'.")
            ok = False
        else:
            seen_refs.add(business_ref)
        ok = (
            _check_length(business_ref, MAX_BUSINESS_REF, "business_ref", line_no, add_error) and ok
        )

    name = record.get("name", "")
    ok = _check_length(name, MAX_NAME, "name", line_no, add_error) and ok
    county = record.get("county", "")
    ok = _check_length(county, MAX_COUNTY, "county", line_no, add_error) and ok

    # A blank sector is accepted as-is (stored as NULL); only a *non-blank* value that is
    # not a known sector is a structural error (the column is a real enum with a CHECK).
    sector = record.get("sector", "").strip() or None
    if sector is not None and sector not in _SECTOR_VALUES:
        add_error(line_no, "sector", f"'{sector}' is not valid. Allowed: {_SECTOR_LIST}.")
        ok = False

    size_category = record.get("size_category", "")
    if size_category and size_category not in _SIZE_VALUES:
        add_error(line_no, "size_category", f"'{size_category}' invalid. Allowed: {_SIZE_LIST}.")
        ok = False

    status = record.get("status", "") or BusinessStatus.ACTIVE.value
    if status not in _STATUS_VALUES:
        add_error(line_no, "status", f"'{status}' is not valid. Allowed: {_STATUS_LIST}.")
        ok = False

    registered_on = _parse_date(record.get("registered_on", ""))
    if registered_on is None and record.get("registered_on", "").strip():
        add_error(line_no, "registered_on", "Use an ISO date, e.g. 2024-01-31.")
        ok = False

    age_raw = record.get("registration_age_months", "").strip()
    if age_raw:
        try:
            registration_age_months = int(age_raw)
        except ValueError:
            add_error(line_no, "registration_age_months", "Must be an integer.")
            ok = False
            registration_age_months = 0
    else:
        registration_age_months = (
            _months_between(registered_on, date.today()) if registered_on else 0
        )

    if not ok or registered_on is None:
        return None

    return BusinessSeed(
        business_ref=business_ref,
        name=name,
        sector=sector,
        county=county,
        size_category=size_category,
        registered_on=registered_on,
        registration_age_months=registration_age_months,
        status=status,
    )


def _parse_transaction(
    record: dict[str, str],
    line_no: int,
    add_error: ErrorSink,
    defined_refs: set[str],
    seen_refs: set[str],
) -> TransactionSeed | None:
    ok = True

    for field in REQUIRED_TRANSACTION_FIELDS:
        if not record.get(field, "").strip():
            add_error(line_no, field, f"Required value for '{field}' is missing.")
            ok = False

    transaction_ref = record.get("transaction_ref", "")
    if transaction_ref:
        if transaction_ref in seen_refs:
            add_error(line_no, "transaction_ref", f"Duplicate transaction_ref '{transaction_ref}'.")
            ok = False
        else:
            seen_refs.add(transaction_ref)
        ok = (
            _check_length(
                transaction_ref, MAX_TRANSACTION_REF, "transaction_ref", line_no, add_error
            )
            and ok
        )

    business_ref = record.get("business_ref", "")
    if business_ref and business_ref not in defined_refs:
        add_error(line_no, "business_ref", f"No business row defines '{business_ref}'.")
        ok = False

    # A blank date is accepted as-is (stored as NULL) and flagged later by DQ03; only a
    # *present but unparseable* value is a structural error.
    occurred_at = _parse_datetime(record.get("occurred_at", ""))
    if occurred_at is None and record.get("occurred_at", "").strip():
        add_error(line_no, "occurred_at", "Use an ISO date-time, e.g. 2025-04-01T09:30:00Z.")
        ok = False

    amount = _parse_amount(record.get("amount", ""))
    if amount is None and record.get("amount", "").strip():
        add_error(line_no, "amount", "Must be a number, e.g. 12500.00.")
        ok = False
    # Non-positive amounts are allowed on purpose: DQ02 reports them as findings.

    declared_amount: Decimal | None = None
    if record.get("declared_amount", "").strip():
        declared_amount = _parse_amount(record["declared_amount"])
        if declared_amount is None:
            add_error(line_no, "declared_amount", "Must be a number.")
            ok = False

    external_ref = record.get("external_ref", "").strip() or None
    if external_ref is not None:
        ok = (
            _check_length(external_ref, MAX_EXTERNAL_REF, "external_ref", line_no, add_error) and ok
        )

    sector = record.get("sector", "").strip() or None
    if sector is not None:
        ok = _check_length(sector, MAX_TXN_SECTOR, "sector", line_no, add_error) and ok

    payment_channel = record.get("payment_channel", "").strip() or None
    if payment_channel is not None:
        ok = (
            _check_length(payment_channel, MAX_TXN_CHANNEL, "payment_channel", line_no, add_error)
            and ok
        )

    status = record.get("status", "").strip() or None
    if status is not None:
        ok = _check_length(status, MAX_TXN_STATUS, "status", line_no, add_error) and ok

    if not ok or amount is None:
        return None

    return TransactionSeed(
        transaction_ref=transaction_ref,
        external_ref=external_ref,
        business_ref=business_ref,
        occurred_at=occurred_at,
        amount=amount,
        declared_amount=declared_amount,
        sector=sector,
        payment_channel=payment_channel,
        status=status,
    )


def _parse_return(
    record: dict[str, str],
    line_no: int,
    add_error: ErrorSink,
    defined_refs: set[str],
    seen_refs: set[str],
) -> ReturnSeed | None:
    ok = True

    for field in REQUIRED_RETURN_FIELDS:
        if not record.get(field, "").strip():
            add_error(line_no, field, f"Required value for '{field}' is missing.")
            ok = False

    return_ref = record.get("return_ref", "")
    if return_ref:
        if return_ref in seen_refs:
            add_error(line_no, "return_ref", f"Duplicate return_ref '{return_ref}'.")
            ok = False
        else:
            seen_refs.add(return_ref)
        ok = _check_length(return_ref, MAX_RETURN_REF, "return_ref", line_no, add_error) and ok

    business_ref = record.get("business_ref", "")
    if business_ref and business_ref not in defined_refs:
        add_error(line_no, "business_ref", f"No business row defines '{business_ref}'.")
        ok = False

    period = record.get("period", "").strip()
    if period and not _is_valid_period(period):
        add_error(line_no, "period", "Use an accounting period formatted 'YYYY-MM', e.g. 2025-04.")
        ok = False

    reported_turnover = _parse_amount(record.get("reported_turnover", ""))
    if reported_turnover is None and record.get("reported_turnover", "").strip():
        add_error(line_no, "reported_turnover", "Must be a number, e.g. 12500.00.")
        ok = False

    optional_amounts: dict[str, Decimal | None] = {}
    for field in ("computed_transaction_total", "illustrative_tax_due", "payment_amount"):
        raw = record.get(field, "").strip()
        if not raw:
            optional_amounts[field] = None
            continue
        parsed = _parse_amount(raw)
        if parsed is None:
            add_error(line_no, field, "Must be a number.")
            ok = False
        optional_amounts[field] = parsed

    filing_status = record.get("filing_status", "").strip() or None
    if filing_status is not None and filing_status not in _FILING_VALUES:
        add_error(
            line_no, "filing_status", f"'{filing_status}' is not valid. Allowed: {_FILING_LIST}."
        )
        ok = False

    filing_date = _parse_date(record.get("filing_date", ""))
    if filing_date is None and record.get("filing_date", "").strip():
        add_error(line_no, "filing_date", "Use an ISO date, e.g. 2025-05-20.")
        ok = False

    if not ok or reported_turnover is None:
        return None

    return ReturnSeed(
        return_ref=return_ref,
        business_ref=business_ref,
        period=period,
        reported_turnover=reported_turnover,
        computed_transaction_total=optional_amounts["computed_transaction_total"],
        illustrative_tax_due=optional_amounts["illustrative_tax_due"],
        payment_amount=optional_amounts["payment_amount"],
        filing_status=filing_status,
        filing_date=filing_date,
    )


def build_dataset_from_csv(content: bytes) -> GeneratedDataset:
    """Parse an uploaded CSV into a :class:`GeneratedDataset`.

    Raises :class:`~app.core.errors.ApiError` (HTTP 400) with per-row ``details`` when the
    file cannot be parsed or any row fails validation. Nothing is persisted here.
    """
    if not content or not content.strip():
        raise bad_request("The uploaded file is empty.")

    if len(content) > MAX_FILE_BYTES:
        raise bad_request(
            f"The file exceeds the {MAX_FILE_BYTES // (1024 * 1024)} MB import limit."
        )

    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise bad_request(
            "The CSV must be UTF-8 encoded.",
            [{"field": "file", "message": f"Invalid byte at offset {exc.start}."}],
        ) from exc

    try:
        rows = list(csv.reader(io.StringIO(text)))
    except csv.Error as exc:
        raise bad_request(
            "The CSV could not be parsed.", [{"field": "file", "message": str(exc)}]
        ) from exc

    if not rows:
        raise bad_request("The CSV has no header row.")

    header = [name.strip().lower() for name in rows[0]]
    if "record_type" not in header:
        raise bad_request(
            "The CSV must include a 'record_type' column ('business', 'transaction' or 'return').",
            [{"field": "record_type", "message": "Missing required column."}],
        )

    data_rows = rows[1:]
    if len(data_rows) > MAX_ROWS:
        raise bad_request(f"The CSV has {len(data_rows)} data rows; the maximum is {MAX_ROWS}.")

    errors: list[dict[str, object]] = []
    error_count = 0

    def add_error(row: int, field: str, message: str) -> None:
        nonlocal error_count
        error_count += 1
        if len(errors) < MAX_REPORTED_ERRORS:
            errors.append({"row": row, "field": field, "message": message})

    businesses: list[BusinessSeed] = []
    transaction_rows: list[tuple[int, dict[str, str]]] = []
    return_rows: list[tuple[int, dict[str, str]]] = []
    seen_business_refs: set[str] = set()

    for line_no, raw in enumerate(data_rows, start=2):
        if not raw or all(not cell.strip() for cell in raw):
            continue  # tolerate blank lines
        record = {
            header[index]: (raw[index].strip() if index < len(raw) else "")
            for index in range(len(header))
        }
        record_type = record.get("record_type", "").lower()
        if record_type == BUSINESS_RECORD_TYPE:
            business = _parse_business(record, line_no, add_error, seen_business_refs)
            if business is not None:
                businesses.append(business)
        elif record_type == TRANSACTION_RECORD_TYPE:
            transaction_rows.append((line_no, record))
        elif record_type == RETURN_RECORD_TYPE:
            return_rows.append((line_no, record))
        else:
            add_error(line_no, "record_type", "Must be 'business', 'transaction' or 'return'.")

    defined_refs = {business.business_ref for business in businesses}
    transactions: list[TransactionSeed] = []
    seen_transaction_refs: set[str] = set()
    for line_no, record in transaction_rows:
        transaction = _parse_transaction(
            record, line_no, add_error, defined_refs, seen_transaction_refs
        )
        if transaction is not None:
            transactions.append(transaction)

    returns: list[ReturnSeed] = []
    seen_return_refs: set[str] = set()
    for line_no, record in return_rows:
        parsed_return = _parse_return(record, line_no, add_error, defined_refs, seen_return_refs)
        if parsed_return is not None:
            returns.append(parsed_return)

    if error_count:
        raise bad_request(
            f"Import rejected: {error_count} validation error(s). No data was imported.",
            errors,
        )

    if not businesses:
        raise bad_request("The CSV must contain at least one business row.")
    if not transactions:
        raise bad_request("The CSV must contain at least one transaction row.")

    # Blank dates are allowed, so derive the window from the transactions that do have one.
    occurred = [t.occurred_at for t in transactions if t.occurred_at is not None]
    if occurred:
        window_start, window_end = min(occurred), max(occurred)
    else:
        window_start = window_end = datetime.now(UTC)
    config = GeneratorConfig(
        seed=IMPORT_SEED,
        business_count=len(businesses),
        transaction_count=len(transactions),
    )
    return GeneratedDataset(
        config=config,
        window_start=window_start,
        window_end=window_end,
        businesses=businesses,
        transactions=transactions,
        returns=returns,
    )


def _existing_values(
    db: Session, column: InstrumentedAttribute[str], values: list[str]
) -> set[str]:
    """Return the subset of ``values`` already present in ``column`` (chunked for safety)."""
    found: set[str] = set()
    for start in range(0, len(values), 1000):
        chunk = values[start : start + 1000]
        found.update(db.execute(select(column).where(column.in_(chunk))).scalars().all())
    return found


def find_conflicting_refs(db: Session, dataset: GeneratedDataset) -> list[dict[str, object]]:
    """Report refs in ``dataset`` that already exist in the database.

    ``business_ref``, ``transaction_ref`` and ``return_ref`` are globally unique, so an import
    must not reuse a reference from any existing batch (including a still-present seeded
    dataset).
    """
    conflicts: list[dict[str, object]] = []

    business_refs = [business.business_ref for business in dataset.businesses]
    if business_refs:
        existing = _existing_values(db, Business.business_ref, business_refs)
        conflicts += [
            {"field": "business_ref", "message": f"'{ref}' already exists."}
            for ref in business_refs
            if ref in existing
        ]

    transaction_refs = [transaction.transaction_ref for transaction in dataset.transactions]
    if transaction_refs:
        existing = _existing_values(db, Transaction.transaction_ref, transaction_refs)
        conflicts += [
            {"field": "transaction_ref", "message": f"'{ref}' already exists."}
            for ref in transaction_refs
            if ref in existing
        ]

    return_refs = [monthly_return.return_ref for monthly_return in dataset.returns]
    if return_refs:
        existing = _existing_values(db, MonthlyReturn.return_ref, return_refs)
        conflicts += [
            {"field": "return_ref", "message": f"'{ref}' already exists."}
            for ref in return_refs
            if ref in existing
        ]

    return conflicts


def build_import_label(filename: str, now: datetime) -> str:
    """Build a unique, filesystem-safe batch label, e.g. ``import-demo-20261126T101500Z``."""
    stem = filename.rsplit(".", 1)[0] if "." in filename else filename
    slug = "".join(ch if ch.isalnum() else "-" for ch in stem.lower()).strip("-")
    slug = "-".join(part for part in slug.split("-") if part)[:60] or "upload"
    return f"import-{slug}-{now:%Y%m%dT%H%M%SZ}"


__all__ = ["COLUMNS", "MAX_FILE_BYTES", "build_dataset_from_csv", "build_import_label"]
