# API reference

<p align="center">
  <img src="../frontend/public/assets/icons/icon-database.png" alt="" width="56" />
</p>

Base URL: `/api/v1` (health check at `/health`). OpenAPI/Swagger UI is served at `/docs`
and the raw schema at `/openapi.json` when the app is running.

Interactive examples in this document are illustrative; the served OpenAPI document is the
source of truth.

## Conventions

- **Auth**: send `Authorization: Bearer <access_token>` on every `/api/v1` request except
  `/api/v1/auth/login`.
- **Content type**: JSON (`application/json`) except CSV download endpoints
  (`text/csv; charset=utf-8`).
- **Timestamps**: ISO-8601 UTC (e.g. `2026-04-01T09:15:00Z`).
- **Money**: decimal numbers in KES (e.g. `125000.00`).
- **Pagination**: list endpoints accept `page` (≥1) and `page_size` (1–100) and return:

```json
{ "items": [], "total": 0, "page": 1, "page_size": 25, "pages": 0 }
```

- **Errors** use a consistent envelope:

```json
{ "error": { "code": "VALIDATION_ERROR", "message": "Request validation failed.",
             "details": [{ "field": "page_size", "message": "must be <= 100" }] } }
```

| HTTP | code | meaning |
| --- | --- | --- |
| 400 | `BAD_REQUEST` | malformed request |
| 401 | `UNAUTHENTICATED` | missing/invalid/expired token |
| 403 | `FORBIDDEN` | authenticated but not permitted |
| 404 | `NOT_FOUND` | resource not found |
| 409 | `CONFLICT` | invalid state transition / conflict |
| 422 | `VALIDATION_ERROR` | schema/query validation failed |
| 429 | `RATE_LIMITED` | too many requests |
| 500 | `INTERNAL_ERROR` | unexpected error |

---

## Health

`GET /health` → `200`

```json
{ "status": "ok", "app": "UshuruLens", "version": "0.1.0",
  "environment": "development", "database": "ok", "time": "2026-11-25T10:00:00Z" }
```
Reports database connectivity only — never credentials or connection strings.

---

## Auth

### `POST /api/v1/auth/login`
```json
{ "username": "analyst", "password": "AnalystDemo123!" }
```
→ `200`
```json
{ "access_token": "…", "token_type": "bearer", "expires_in": 3600,
  "user": { "id": 2, "username": "analyst", "full_name": "Demo Analyst",
            "role": "analyst" } }
```
`401 UNAUTHENTICATED` on bad credentials (no user-existence disclosure);
`429 RATE_LIMITED` when the login rate limit is exceeded.

### `GET /api/v1/auth/me` → `200 { id, username, full_name, email, role }`

### `POST /api/v1/auth/logout`
Records a logout audit event for the current token/session. Returns `204`.
(Tokens are stateless; the client discards it.)

---

## Dashboard

### `GET /api/v1/dashboard/summary`
Query: `date_from`, `date_to`, `sector`, `flag_status`.

```json
{
  "totals": { "transactions": 10120, "total_value_kes": "1843200000.00",
              "flagged_transactions": 486, "flag_rate_percent": 4.8,
              "open_review_items": 320, "records_with_data_quality_issues": 214 },
  "review_breakdown": { "OPEN": 320, "IN_REVIEW": 40, "RESOLVED": 110, "DISMISSED": 16 },
  "flags_by_rule": [ { "rule_code": "R01", "count": 180 }, … ],
  "sectors": [ { "sector": "Retail", "transaction_count": 2100, "total_value_kes": "…" }, … ],
  "disclaimer": "Educational prototype using synthetic data. …"
}
```

### `GET /api/v1/dashboard/trends`
Query: `date_from`, `date_to`, `sector`, `granularity` (`day|week|month`, default `month`).

```json
{ "granularity": "month",
  "points": [ { "period": "2026-01", "transaction_count": 980,
                "total_value_kes": "180000000.00", "flagged_count": 42 }, … ] }
```

---

## Transactions

### `GET /api/v1/transactions`
Query params:

| Param | Type | Notes |
| --- | --- | --- |
| `page`, `page_size` | int | pagination |
| `sort` | str | `occurred_at`, `amount`, `declared_amount`, `transaction_ref`, `created_at` (prefix `-` for desc) |
| `date_from`, `date_to` | date | inclusive |
| `sector` | str | sector name |
| `amount_min`, `amount_max` | decimal | |
| `flag_status` | str | `flagged`, `unflagged`, or a review status |
| `review_status` | enum | `OPEN\|IN_REVIEW\|RESOLVED\|DISMISSED\|NONE` |
| `rule_code` | str | `R01`…`R04` |
| `search` | str | matches `transaction_ref`, `external_ref`, business ref/name |

Returns a paginated list of transaction DTOs including `flag_count`, `review_status`
(derived from the flag) and `has_data_quality_issue`.

### `GET /api/v1/transactions/{id}`
Returns the transaction with `business`, `flags[]` (each with `rule_matches[]`),
`data_quality_findings[]` and `review_events[]`.

---

## Flags

### `GET /api/v1/flags`
Query: `page`, `page_size`, `status`, `severity`, `rule_code`, `scope`,
`date_from`, `date_to`, `sector`, `sort` (`created_at`, `severity`, `status`),
`search`. Returns paginated flag summaries.

### `GET /api/v1/flags/{id}`
Full flag detail: rule matches, linked transaction/business, review history.

### `POST /api/v1/flags/{id}/start-review` → `OPEN → IN_REVIEW`
Body: `{ "note": "optional" }`.

### `POST /api/v1/flags/{id}/notes`
Body: `{ "note": "required, 1–2000 chars" }`.

### `POST /api/v1/flags/{id}/resolve`
Body: `{ "outcome": "NEEDS_MORE_INFORMATION|EXPLANATION_RECORDED|DATA_ISSUE|NO_ACTION",
"reason": "required" }` → status `RESOLVED`.

### `POST /api/v1/flags/{id}/dismiss`
Body: `{ "reason": "required" }` → status `DISMISSED`.

### `POST /api/v1/flags/{id}/reopen` (admin only)
Body: `{ "reason": "required" }` → status `IN_REVIEW`.

### `GET /api/v1/review-queue`
Convenience view of flagged records awaiting review. Query: `rule_code`, `status`,
`severity`, `date_from`, `date_to`, `sector`, plus pagination. Returns flag rows with the
associated transaction summary, matched rules and severity.

---

## Data quality

### `GET /api/v1/data-quality/summary`
```json
{ "records_checked": 10120, "records_with_issues": 214,
  "checks": [ { "check_code": "DQ02", "check_name": "Non-positive amount",
                "severity": "high", "finding_count": 12,
                "description": "…", "remediation_hint": "…" }, … ] }
```

### `GET /api/v1/data-quality/findings`
Query: `page`, `page_size`, `check_code`, `severity`, `date_from`, `date_to`, `search`.

---

## Reports (CSV)

Server-side authorized, filtered, formula-injection-safe exports with metadata header rows.

| Endpoint | Query |
| --- | --- |
| `GET /api/v1/reports/transactions.csv` | same filters as `/transactions` |
| `GET /api/v1/reports/flags.csv` | same filters as `/flags` |
| `GET /api/v1/reports/reviews.csv` | `date_from`, `date_to`, `status`, `outcome` |
| `GET /api/v1/reports/data-quality.csv` | `check_code`, `severity` |

Each export writes an `audit_logs` entry (`report.export`).

---

## Audit log (admin only)

### `GET /api/v1/audit-log`
Query: `page`, `page_size`, `action`, `actor`, `date_from`, `date_to`, `target_type`,
`sort` (`created_at`).

---

## Users (admin only)

Account provisioning and access management. All endpoints below require an administrator;
every change is audited (`user.created`, `user.role_changed`, `user.activated`,
`user.deactivated`). Passwords are stored as Argon2id hashes and never returned.

### `GET /api/v1/users`
Query: `page`, `page_size`, `search` (matches username, full name or email),
`role` (`admin|analyst`), `is_active`, `sort`, `order`. Returns paginated account rows.

### `POST /api/v1/users`
```json
{ "username": "reviewer1", "full_name": "Reviewer One",
  "email": "reviewer1@example.invalid", "role": "analyst", "password": "min 8 chars" }
```
→ `201` with the created account (`email` is optional). Returns `409 CONFLICT` when the
username or email is already taken, and `422 VALIDATION_ERROR` for a malformed username,
email or a password shorter than 8 characters.

### `PATCH /api/v1/users/{id}/role`
Body: `{ "role": "admin|analyst" }` → `200` with the updated account.

### `POST /api/v1/users/{id}/activate` · `POST /api/v1/users/{id}/deactivate`
Enable or disable an account. An administrator cannot deactivate their own account, and the
last active administrator can neither be deactivated nor demoted (`409 CONFLICT`).

---

## Admin

All endpoints here are **admin-only**, require an explicit confirmation and are audited.
They are intended for local/demo use.

### `POST /api/v1/admin/seed`
```json
{ "confirm": true, "seed": 42, "businesses": 300, "transactions": 10000, "months": 9 }
```
Seeds a new dataset batch (chosen seed/volume), runs analysis, activates the batch.

### `POST /api/v1/admin/analyze`
Re-runs rules and data-quality checks on the active dataset.

### `POST /api/v1/admin/batches/{batch_id}/activate`
Makes an existing dataset batch the active one.

### `POST /api/v1/admin/reset-demo-data`
```json
{ "confirm": true }
```
Destructively removes synthetic data and re-seeds with defaults. Guarded by
`USHURULENS_ALLOW_DEMO_RESET`; returns `403 FORBIDDEN` when disabled.

### `POST /api/v1/admin/import-csv` (multipart/form-data)
| Field | Type | Notes |
| --- | --- | --- |
| `file` | file | UTF-8 (optionally BOM) CSV, up to 5 MB / 50 000 rows. |
| `confirm` | bool | must be `true` — importing replaces the active dataset. |
| `run_analysis` | bool | default `true` — run rules/DQ on the imported rows. |

Imports **synthetic/demo data only** (never real taxpayer data). The CSV has one
`record_type` column with `business`, `transaction` and `return` rows; see `docs/DATA.md` for
the full column reference and `GET /api/v1/meta/...` for allowed enumerations. Genuinely
missing values are accepted as-is (a blank business `sector` or transaction `occurred_at` is
stored as NULL and reported by the data-quality checks). The import is **all-or-nothing for
structural problems**: an unknown reference, an unparseable number or a duplicate id rejects
the whole file with per-row `details` (`row`, `field`, `message`) and nothing is persisted.
References (`business_ref`, `transaction_ref`, `return_ref`) must be unique across the whole
database — collisions are rejected with `400`. On success the new batch is activated, its
analysis run is returned, and an `dataset.imported` audit entry records the filename and row
counts.
