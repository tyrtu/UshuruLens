# Data flow

## Analytics flow — synthetic data to persisted results

```mermaid
flowchart LR
    A["Synthetic generator<br/>(seeded, deterministic)"] --> B["Persist businesses<br/>+ transactions"]
    B --> C["Data-quality checks<br/>DQ01..DQ07"]
    B --> D["Analytical rule engine<br/>R01..R04"]
    C --> E["data_quality_findings<br/>(idempotent upsert)"]
    D --> F["flags + flag_rule_matches<br/>(idempotent upsert)"]
    E --> G["analysis_runs<br/>(run metadata, thresholds)"]
    F --> G
    G --> H["Dashboard aggregates"]
    G --> I["Review queue / explorer"]
    H --> J["API /api/v1/dashboard/*"]
    I --> K["API /api/v1/transactions, /flags, /review-queue"]
```

Steps:

1. `app/services/seed_service.py` generates businesses and transactions from a fixed seed
   and writes them under a new `dataset_batches` row.
2. `app/services/analysis_service.py` creates an `analysis_runs` row, loads the records,
   and runs:
   - `app/data_quality/checks.py` (deterministic checks DQ01..DQ07), and
   - `app/rules/engine.py` (pure rules R01..R04).
3. Results are **upserted** by `dedupe_key`:
   - a new match inserts a `flags` row + `flag_rule_matches` rows;
   - an existing match updates severity/explanation/matched-values but **never** resets
     `status`, `outcome`, `assigned_to_user_id` or review history.
4. The run summary (records scanned, flags created/updated, DQ findings) is stored on
   `analysis_runs` together with the exact threshold configuration used.
5. Dashboard, explorer and review queue read the persisted results — no on-the-fly
   re-computation on every page load.

### Re-analysis behaviour
Re-running analysis is safe and idempotent. Each flag carries `analysis_run_id` and an
`is_current` flag. When re-analysis runs, flags whose rule no longer matches are set
`is_current = false` and dropped from the default queue (their review history is preserved),
while still-matching flags are refreshed. Flags are never silently deleted by analysis.

## Review flow

```mermaid
sequenceDiagram
    participant R as Analyst (browser)
    participant API as FastAPI
    participant S as Review service
    participant DB as Database

    R->>API: POST /flags/{id}/start-review
    API->>S: start_review(flag, actor)
    S->>DB: BEGIN
    S->>DB: INSERT review_events (START_REVIEW, OPEN -> IN_REVIEW)
    S->>DB: UPDATE flags.status = IN_REVIEW
    S->>DB: INSERT audit_logs (review.start)
    S->>DB: COMMIT
    API-->>R: 200 flag JSON (status IN_REVIEW)

    R->>API: POST /flags/{id}/notes {note}
    API->>S: add_note(flag, actor, note)
    S->>DB: INSERT review_events (NOTE_ADDED) + audit_logs
    API-->>R: 200

    R->>API: POST /flags/{id}/resolve {outcome, reason}
    API->>S: resolve(flag, actor, outcome, reason)
    S->>S: validate transition + reason required
    S->>DB: INSERT review_events (OUTCOME_RECORDED, RESOLVED)
    S->>DB: UPDATE flags (status, outcome, resolved_at/by)
    S->>DB: INSERT audit_logs (review.resolve)
    API-->>R: 200 flag JSON (status RESOLVED)
```

Principles:
- The review workflow attaches to the **flag**, never mutates the transaction.
- State transitions are validated server-side against an explicit transition table.
- A resolution/dismissal **requires a reason note**; reopening (admin) requires a reason.
- Every transition writes both a `review_events` row and an `audit_logs` row **in the same
  transaction** as the state change, so state and history cannot diverge.
- Review history is append-only and never deleted through the UI.

## Export flow

```mermaid
flowchart LR
    Q["Validated query params<br/>(filters, sort, auth)"] --> S["Service builds a<br/>bounded, filtered query"]
    S --> C["CSV writer with<br/>formula-injection neutraliser"]
    C --> M["Metadata rows:<br/>generated_at, filters, rule set"]
    M --> O["Streaming response<br/>text/csv"]
    O --> A["audit_logs: report.export"]
```
