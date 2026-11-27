"""Shared constants: product labels, allowed values, rule and check registries."""

from __future__ import annotations

from app.core.enums import (
    DataQualityCheckCode,
    PaymentChannel,
    RuleCode,
    Sector,
    Severity,
    TransactionStatus,
)

# Persistent, user-facing disclaimer shown on dashboard and review screens.
DISCLAIMER = (
    "Educational prototype using synthetic data. Flags are illustrative indicators, "
    "not evidence of wrongdoing, tax advice or real compliance assessments."
)

NON_AFFILIATION = (
    "UshuruLens is an independent educational prototype. It is not affiliated with, "
    "endorsed by or connected to the Kenya Revenue Authority (KRA) or any government "
    "system, and it does not use real taxpayer data."
)

# Kenyan county names used purely as synthetic geographic labels.
COUNTIES: list[str] = [
    "Nairobi",
    "Mombasa",
    "Kisumu",
    "Nakuru",
    "Uasin Gishu",
    "Kiambu",
    "Machakos",
    "Kajiado",
    "Nyeri",
    "Kakamega",
]

SECTOR_VALUES: list[str] = [s.value for s in Sector]
ALLOWED_PAYMENT_CHANNELS: list[str] = [c.value for c in PaymentChannel]
ALLOWED_TRANSACTION_STATUSES: list[str] = [s.value for s in TransactionStatus]

# A few channels keep the source system's spelling (e.g. ``MobileMoney``); these are shown
# with a presentable label while the stored/filter value stays unchanged.
PAYMENT_CHANNEL_LABELS: dict[str, str] = {
    PaymentChannel.MOBILE_MONEY.value: "Mobile money",
}


def payment_channel_label(value: str) -> str:
    """Return a presentable label for a payment-channel value."""
    return PAYMENT_CHANNEL_LABELS.get(value, value)


# Sentinel option value used to filter records whose sector is blank (stored as NULL).
UNSPECIFIED_SECTOR = "Unspecified"
SECTOR_FILTER_VALUES: list[str] = [*SECTOR_VALUES, UNSPECIFIED_SECTOR]

# Fields whose absence is reported by data-quality check DQ01. Transaction ``status`` is
# optional free text on imports, so it is deliberately excluded to avoid flagging every row.
REQUIRED_TRANSACTION_FIELDS: tuple[str, ...] = ("sector", "payment_channel")

# --------------------------------------------------------------------------- #
# Rule registry (descriptions are analytical, never accusatory)
# --------------------------------------------------------------------------- #
RULE_TITLES: dict[str, str] = {
    RuleCode.R01.value: "Recorded vs declared amount mismatch",
    RuleCode.R02.value: "Unusual transaction amount for this business",
    RuleCode.R03.value: "Sudden change in business activity",
    RuleCode.R04.value: "Repeated source reference",
}

RULE_DESCRIPTIONS: dict[str, str] = {
    RuleCode.R01.value: (
        "Flags a transaction where the recorded amount and the synthetic declared amount "
        "differ by more than both a configurable absolute and relative threshold."
    ),
    RuleCode.R02.value: (
        "Compares a transaction amount with the same business's own historical amounts "
        "using a robust median/MAD baseline; requires a minimum history."
    ),
    RuleCode.R03.value: (
        "Flags a business whose recent transaction count changes substantially versus its "
        "prior baseline period, when a minimum baseline is met."
    ),
    RuleCode.R04.value: (
        "Flags transactions that reuse the same synthetic source reference more than once, "
        "which may indicate a repeated submission and is not an assertion of wrongdoing."
    ),
}

# --------------------------------------------------------------------------- #
# Data-quality check registry
# --------------------------------------------------------------------------- #
DQ_CHECKS: dict[str, dict[str, str]] = {
    DataQualityCheckCode.DQ01.value: {
        "name": "Missing required value",
        "description": "A required field (sector or payment channel) is empty.",
        "severity": Severity.MEDIUM.value,
        "remediation_hint": "Populate the missing field from the source batch.",
    },
    DataQualityCheckCode.DQ02.value: {
        "name": "Non-positive amount",
        "description": "The transaction amount is zero or negative.",
        "severity": Severity.HIGH.value,
        "remediation_hint": "Correct the amount or reverse the record at source.",
    },
    DataQualityCheckCode.DQ03.value: {
        "name": "Invalid or out-of-range date",
        "description": "The transaction date is missing, or falls outside the configured "
        "dataset window, or is in the future.",
        "severity": Severity.MEDIUM.value,
        "remediation_hint": "Verify the source timestamp for this record.",
    },
    DataQualityCheckCode.DQ04.value: {
        "name": "Duplicate source reference",
        "description": "The same synthetic source reference appears on more than one record.",
        "severity": Severity.HIGH.value,
        "remediation_hint": "De-duplicate the source reference before loading.",
    },
    DataQualityCheckCode.DQ05.value: {
        "name": "Declared/recorded gross inconsistency",
        "description": "The declared and recorded amounts differ very substantially, "
        "suggesting a data-entry problem rather than a routine variance.",
        "severity": Severity.MEDIUM.value,
        "remediation_hint": "Reconcile the declared and recorded values.",
    },
    DataQualityCheckCode.DQ06.value: {
        "name": "Invalid category value",
        "description": "A categorical field holds a value outside the allowed set.",
        "severity": Severity.MEDIUM.value,
        "remediation_hint": "Map the value to a valid category.",
    },
    DataQualityCheckCode.DQ07.value: {
        "name": "Invalid record relationship",
        "description": "A transaction is dated before its business's registration date.",
        "severity": Severity.MEDIUM.value,
        "remediation_hint": "Verify the business-to-transaction linkage and dates.",
    },
}

DQ_CHECK_ORDER: list[str] = [
    DataQualityCheckCode.DQ01.value,
    DataQualityCheckCode.DQ02.value,
    DataQualityCheckCode.DQ03.value,
    DataQualityCheckCode.DQ04.value,
    DataQualityCheckCode.DQ05.value,
    DataQualityCheckCode.DQ06.value,
    DataQualityCheckCode.DQ07.value,
]
