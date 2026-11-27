# Data reference and synthetic methodology

<p align="center">
  <img src="../frontend/public/assets/charts/line-chart.png" alt="" width="180" />
</p>

> **All data in UshuruLens is synthetic.** No real taxpayer, business or government data is
> used, requested or imported. No connection to KRA, iTax or eTIMS exists or is intended.

## Identifiers

| Entity | Pattern | Example | Notes |
| --- | --- | --- | --- |
| Business | `SB-######` | `SB-000123` | visibly synthetic, 6 digits |
| Transaction | `TX-########` | `TX-00001234` | visibly synthetic, 8 digits |
| External (source) ref | `SRC-########` | `SRC-00004567` | may deliberately repeat (duplicate scenario) |
| Flag | `FLG-######` | `FLG-000001` | assigned at analysis time |

Business names are neutral and synthetic: `Demo Business 123`, `Sample Enterprise 456`, etc.
Counties use Kenyan county **names as geographic labels only** — no addresses, coordinates or
real business locations are implied.

## Business fields

| Field | Type | Notes |
| --- | --- | --- |
| `business_ref` | string | `SB-######`, unique |
| `name` | string | synthetic |
| `sector` | enum, nullable | Retail, Hospitality, Transport, Construction, Professional Services, Agriculture, Manufacturing, Wholesale, Healthcare, ICT — may be blank (stored NULL, reported by DQ01) |
| `county` | string | e.g. Nairobi, Kisumu, Mombasa (labels) |
| `size_category` | enum | micro, small, medium |
| `registered_on` | date | synthetic registration date |
| `registration_age_months` | int | derived |
| `status` | enum | active / inactive (synthetic state) |

## Transaction fields

| Field | Type | Notes |
| --- | --- | --- |
| `transaction_ref` | string | `TX-########`, unique |
| `external_ref` | string, nullable | source-system reference; may repeat |
| `business_id` | int | FK |
| `occurred_at` | timestamptz (UTC), nullable | synthetic; may be blank (stored NULL, reported by DQ03) |
| `amount` | decimal(18,2) | KES |
| `declared_amount` | decimal(18,2), nullable | synthetic "declared" value, **not** a tax declaration |
| `sector` | string, nullable | snapshot; free text on imported rows, validated by DQ06 |
| `payment_channel` | string, nullable | Cash, Card, Mobile, Bank Transfer, Other, Bank, MobileMoney, POS, Invoice |
| `status` | string, nullable | completed, pending, reversed |
| `dataset_batch_id` | int | FK |

## Generation methodology

- **Seed**: default `42`; `random.Random(seed)` drives all randomness so output is
  reproducible. `POST /api/v1/admin/seed` accepts a different seed for a fresh dataset.
- **Volume defaults**: 300 businesses, 10,000 transactions over 9 months.
- **Sector mix**: weighted (Retail and Hospitality largest) to look plausible.
- **Business size**: micro (60%), small (30%), medium (10%) — invented proportions.
- **Amount model**: log-normal-ish per sector, scaled by business size. Documented as
  fabricated; it is not derived from any real source.
- **Volume per business**: Poisson-ish monthly rate varying by size.
- **Injected anomalies** (~4–6% of transactions) for rules: recorded/declared mismatch,
  unusually large amounts, business activity spikes/drops, repeated external refs.
- **Injected defects** (~2%) for data quality: missing fields, non-positive amount,
  out-of-range dates, duplicate external refs, gross declared/recorded mismatch, invalid
  categories, pre-registration transactions.

## Dataset volumes actually used

| Item | Default target |
| --- | --- |
| Businesses | 300 |
| Transactions | ~10,000 |
| Window | 9 months |
| Intended flag rate | 3–8% |

Exact counts for a given run are recorded on the `dataset_batches` row.

## CSV import format (admin only)

Administrators can load their own **synthetic** data via `POST /api/v1/admin/import-csv` or the
**Import CSV** control on the *Dataset* page. The file is a single UTF-8 (optionally BOM) CSV
with a `record_type` column holding `business`, `transaction` and `return` rows. Maximum 5 MB /
50 000 rows. Genuinely missing values are **kept as-is** (not rejected): a blank business
`sector` or a blank transaction `occurred_at` is stored as NULL and reported later by the
data-quality checks. Never upload real taxpayer data (see `docs/LIMITATIONS.md`).

### Included sample files

All included CSVs contain synthetic data and are stored under [`data/samples/`](../data/samples/).
For a direct UI/API import, use [`bulk_import.csv`](../data/samples/bulk_import.csv); it combines
business, transaction and return rows with the required `record_type` column. The separate
[`businesses.csv`](../data/samples/businesses.csv),
[`transactions.csv`](../data/samples/transactions.csv) and
[`monthly_returns.csv`](../data/samples/monthly_returns.csv) are source-format files and are not
accepted directly by the single-file importer.

| Column | Applies to | Required | Notes |
| --- | --- | --- | --- |
| `record_type` | all | yes | `business`, `transaction` or `return`. |
| `business_ref` | all | yes | Stable id; transaction/return rows reference a `business_ref` defined by a business row. |
| `name` | business | yes | Display name. |
| `sector` | business | no | Strict enum: Retail, Hospitality, Transport, Construction, Professional Services, Agriculture, Manufacturing, Wholesale, Healthcare, ICT. Blank allowed. |
| `county` | business | yes | County label. |
| `size_category` | business | yes | Strict enum: micro, small, medium. |
| `registered_on` | business | yes | ISO date, e.g. `2024-01-31`. |
| `status` | both | no | Business status (`active`/`inactive`) on business rows; free text on transaction rows. |
| `registration_age_months` | business | no | Integer; derived from `registered_on` when omitted. |
| `transaction_ref` | transaction | yes | Unique across the whole database. |
| `occurred_at` | transaction | no | ISO date-time, e.g. `2025-04-01T09:30:00Z`. Blank allowed. |
| `amount` | transaction | yes | Recorded amount in KES; must be numeric. |
| `declared_amount` | transaction | no | Numeric; drives the R01 / DQ05 checks. |
| `external_ref` | transaction | no | Source-system reference (may repeat). |
| `payment_channel` | transaction | no | Free text; validated by DQ06. |
| `return_ref` | return | yes | Unique across the whole database. |
| `period` | return | yes | Accounting period, `YYYY-MM`. |
| `reported_turnover` | return | yes | Reported turnover in KES; must be numeric. |
| `computed_transaction_total` | return | no | Numeric; turnover computed from the business's transactions. |
| `illustrative_tax_due` | return | no | Numeric; illustrative figure only. |
| `payment_amount` | return | no | Numeric; amount paid against the return. |
| `filing_status` | return | no | Strict enum: Filed, Late, Missing. |
| `filing_date` | return | no | ISO date, e.g. `2025-05-20`. |

Minimal example (one business and one transaction):

```csv
record_type,business_ref,name,sector,county,size_category,registered_on,status,transaction_ref,occurred_at,amount,declared_amount,external_ref,payment_channel
business,IMP-B000001,Imported Retail Ltd,Retail,Nairobi,micro,2023-01-15,active,,,,,,
transaction,IMP-B000001,,,,,,,IMP-T0001,2025-04-01T09:30:00Z,1234.00,1234.00,SRC-1,Mobile
```

Business and return rows are validated strictly (their columns are real database enums); a
blank `sector` is the one exception and is stored as NULL. Transaction categoricals are kept as
free text so the normal data-quality checks (DQ01–DQ07) report bad values instead of the import
silently failing. The import is **all-or-nothing for structural problems** — an unknown
reference, an unparseable number or a duplicate id rejects the whole file with per-row error
details — while genuinely missing values are accepted as-is. `business_ref`, `transaction_ref`
and `return_ref` must not collide with references that already exist. On success the new batch
becomes the active dataset (replacing the previous one) and, unless `run_analysis=false`, is
analysed by the same rule engine as generated data. An `dataset.imported` audit entry records
the filename and row counts.

## Reset and retention (demo environment)

- `POST /api/v1/admin/seed` adds a new dataset batch and deactivates the previous one.
- `POST /api/v1/admin/reset-demo-data` **destructively** deletes synthetic data and re-seeds
  (guarded by `USHURULENS_ALLOW_DEMO_RESET`, admin-only, audited).
- Because all data is synthetic, there is no personal-data retention obligation; the demo
  dataset may be deleted freely at any time.
