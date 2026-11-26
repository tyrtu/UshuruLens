# Analysis pipeline

## Purpose

Turn synthetic transaction data into **explainable, deterministic, reproducible** review
indicators. Nothing here computes tax, accuses anyone, or uses machine learning. Every flag
is fully derivable from the seed data plus a documented threshold configuration.

## Pipeline

```mermaid
flowchart TD
    SEED["Seeded generator<br/>300 businesses · ~10k transactions"] --> STORE["Persist<br/>(dataset_batch)"]
    STORE --> DQ["Data-quality checks<br/>DQ01..DQ07"]
    STORE --> RULES["Analytical rules<br/>R01..R04"]
    DQ --> F["data_quality_findings"]
    RULES --> G["flags + flag_rule_matches"]
    F --> RUN["analysis_runs<br/>metadata + thresholds"]
    G --> RUN
```

## Data-quality checks (report only — no auto-correction)

| Code | Detects | Severity | Remediation hint |
| --- | --- | --- | --- |
| DQ01 | Missing value in a required field (`sector`, `payment_channel`, `status`) | Medium | Populate the missing field from the source batch. |
| DQ02 | Non-positive transaction amount (`amount <= 0`) | High | Correct the amount or reverse the record. |
| DQ03 | Transaction date outside the configured dataset window or in the future | Medium | Verify the source timestamp. |
| DQ04 | Duplicate `external_ref` (same source-system reference submitted more than once) | High | De-duplicate before loading. |
| DQ05 | Declared vs recorded amount grossly inconsistent (≥ 80% and ≥ 50,000 KES apart) | Medium | Reconcile declared and recorded values. |
| DQ06 | Value outside the allowed set for `sector` / `payment_channel` / `status` | Medium | Map to a valid category. |
| DQ07 | Transaction dated before the business's registration date (invalid relationship) | Medium | Verify business↔transaction linkage. |

MVP **reports** findings; it does not auto-fix data. Each finding records the record reference,
message, remediation hint and the analysis run that produced it.

## Analytical rules

Every flag stores: rule ID, rule version, description, matched values, severity, a generated
explanation and the creation timestamp. Thresholds live in one configuration object
(`app/rules/config.py`, `RuleThresholds`) — never scattered across modules.

### R01 — Transaction/declaration mismatch (transaction scope)
- Flags a **single transaction** where `declared_amount` is present and
  `|amount − declared_amount| > absolute_threshold (default 10,000 KES)` **and**
  `|amount − declared_amount| > relative_threshold (default 20%) × amount`.
- Both conditions must hold; this avoids flagging tiny absolute gaps on huge amounts and
  huge relative gaps on tiny amounts.
- Edge cases: `amount <= 0` → skipped (handled by DQ02); `declared_amount` null → skipped
  (handled by DQ01 where required, otherwise treated as "not declared").
- Severity: scaled by the relative gap (≥ 50% → High, ≥ 30% → Medium, else Low).

### R02 — Unusual transaction amount (transaction scope)
- Compares a transaction amount against the **same business's** own history — never across
  sectors or businesses.
- Requires a minimum history of `min_history` transactions (default 10) for that business.
- Robust method: `median` and `MAD` (median absolute deviation).
  `robust_z = 0.6745 × (amount − median) / MAD`.
- Flags when `robust_z > z_threshold` (default 3.5) and `amount > median`.
- Edge cases: `MAD == 0` (identical historical amounts) → falls back to an IQR/percentile
  rule and records the fallback in the explanation. Insufficient history → skipped.

### R03 — Sudden activity change (business scope)
- Compares a business's transaction **count** in the most recent `recent_days` (default 30)
  against the preceding `baseline_days` (default 90), relative to a fixed reference date
  (the latest transaction date in the dataset, for determinism).
- Requires `min_baseline_count` (default 8) transactions in the baseline window.
- Expected recent = `baseline_count / baseline_days × recent_days`.
- Flags when `recent / expected > increase_ratio` (default 2.5) or
  `recent / expected < decrease_ratio` (default 0.4). Records direction and both counts.
- Edge cases: `expected == 0` → skipped (no baseline to compare against).
- Produces **one business-level flag** per affected business per run.

### R04 — Repeated / duplicate record (transaction scope)
- Flags transactions whose `external_ref` occurs more than once in the dataset
  (repeated source-system submissions).
- Distinguishes this from DQ04 (identical IDs = data integrity) by wording: R04 is a
  "repeated reference — review wording", not an assertion of wrongdoing.
- Severity: Medium; High when the same reference repeats ≥ 4 times.
- Edge cases: missing `external_ref` → skipped.

## Determinism and explanation

- Rules are pure functions over plain record objects; they take no database or web dependency
  and can be unit-tested in isolation.
- Sort order inside rules is by `id` so output is stable.
- Explanations are generated from **actual matched values** (e.g. `Recorded 250,000 KES vs
  declared 40,000 KES — gap 210,000 KES (525%)`), not vague templates.
- `rule_version` lets a later threshold change be distinguished from an earlier run.

## Severity

Severity reflects **configured rule impact only** (Low / Medium / High). It is explicitly
*not* a prediction of guilt, fraud or non-compliance; the UI labels it as rule severity.

## Idempotent execution

- Each flag has `dedupe_key = "<rule_code>:<scope>:<record_ref>:<rule_version>"`, unique.
- Re-analysis upserts: refresh severity/explanation/matched values; never touch review state.
- Flags from previous runs whose rule no longer matches are set `is_current = false`.
- `analysis_runs` stores `records_scanned`, `flags_created`, `flags_updated`,
  `dq_findings_created` and the threshold config used.
