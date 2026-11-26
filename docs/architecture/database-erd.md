# Database ERD

The diagram below matches the actual SQLAlchemy models in `backend/app/models/`.
Money columns use a `MoneyType` decorator: `NUMERIC(18,2)` on PostgreSQL and exact
integer minor units on SQLite (see ADR-002). All timestamps are stored in UTC.

```mermaid
erDiagram
    users ||--o{ review_events : "acts"
    users ||--o{ audit_logs : "acts"
    users ||--o{ flags : "assigned"

    dataset_batches ||--o{ businesses : "contains"
    dataset_batches ||--o{ transactions : "contains"
    dataset_batches ||--o{ analysis_runs : "analysed_by"

    businesses ||--o{ transactions : "has"
    businesses ||--o{ flags : "may_own"
    businesses ||--o{ data_quality_findings : "may_own"

    transactions ||--o{ flags : "may_own"
    transactions ||--o{ data_quality_findings : "may_own"

    analysis_runs ||--o{ flags : "produces"
    analysis_runs ||--o{ data_quality_findings : "produces"

    flags ||--o{ flag_rule_matches : "has"
    flags ||--o{ review_events : "history"

    users {
        int id PK
        string username UK
        string full_name
        string email UK
        enum role "admin | analyst"
        string password_hash
        bool is_active
        datetime created_at
        datetime updated_at
        datetime last_login_at
    }

    dataset_batches {
        int id PK
        string label UK
        int seed
        bool is_active
        json counts
        datetime created_at
    }

    businesses {
        int id PK
        string business_ref UK "SB-000123"
        string name
        enum sector
        string county
        enum size_category "micro | small | medium"
        date registered_on
        int registration_age_months
        enum status "active | inactive"
        int dataset_batch_id FK
        datetime created_at
    }

    transactions {
        int id PK
        string transaction_ref UK "TX-00001234"
        string external_ref "nullable, non-unique (duplicate source refs)"
        int business_id FK
        datetime occurred_at
        decimal amount "KES, NUMERIC(18,2)"
        decimal declared_amount "nullable"
        string sector "free text, validated at DQ layer"
        string payment_channel "nullable, validated at DQ layer"
        string status "nullable"
        int dataset_batch_id FK
        datetime created_at
    }

    analysis_runs {
        int id PK
        datetime started_at
        datetime finished_at
        enum status "running | completed | failed"
        string rule_version
        json config
        int dataset_batch_id FK
        int records_scanned
        int flags_created
        int flags_updated
        int dq_findings_created
        string notes
    }

    flags {
        int id PK
        string public_id UK "FLG-000001"
        string dedupe_key UK
        enum scope "transaction | business"
        int transaction_id FK "nullable"
        int business_id FK "nullable"
        int analysis_run_id FK
        string primary_rule_code
        string rule_version
        enum severity "low | medium | high"
        enum status "OPEN | IN_REVIEW | RESOLVED | DISMISSED"
        enum outcome "nullable"
        bool is_current "false when a later run no longer matches"
        string title
        text explanation
        json matched_values
        int assigned_to_user_id FK "nullable"
        datetime created_at
        datetime updated_at
        datetime resolved_at
        int resolved_by_user_id FK "nullable"
    }

    flag_rule_matches {
        int id PK
        int flag_id FK
        string rule_code
        string rule_version
        enum severity
        string description
        text explanation
        json matched_values
        datetime created_at
    }

    review_events {
        int id PK
        int flag_id FK
        int actor_user_id FK
        enum event_type
        string from_status "nullable"
        string to_status "nullable"
        string outcome "nullable"
        text note "nullable"
        json event_metadata
        datetime created_at
    }

    data_quality_findings {
        int id PK
        string dedupe_key UK
        string check_code "DQ01..DQ07"
        string check_name
        enum severity
        int transaction_id FK "nullable"
        int business_id FK "nullable"
        string record_ref
        text message
        text remediation_hint
        int analysis_run_id FK
        datetime detected_at
    }

    audit_logs {
        int id PK
        int actor_user_id FK "nullable"
        string actor_username "snapshot"
        string action "auth.login, review.resolve, ..."
        string target_type
        string target_id
        json log_metadata
        string ip_address
        datetime created_at
    }
```

## Constraints and indexes

- `flags.dedupe_key` is **unique** — the basis of idempotent re-analysis
  (`<rule_code>:<scope>:<record_ref>:<rule_version>`).
- `flag_rule_matches` has a unique `(flag_id, rule_code)` pair.
- `data_quality_findings.dedupe_key` is unique (`<check_code>:<record_ref>`).
- `flags` has a check constraint requiring at least one of `transaction_id` / `business_id`.
- Indexes: `transactions(occurred_at)`, `transactions(business_id, occurred_at)`,
  `transactions(amount)`, `transactions(external_ref)`, `flags(status)`,
  `flags(severity)`, `flags(primary_rule_code)`, `flags(created_at)`,
  `data_quality_findings(check_code)`, `audit_logs(created_at)`, `audit_logs(action)`.
- Foreign keys use `ON DELETE CASCADE` from `flags` → `flag_rule_matches` / `review_events`
  so deleting demo data is clean; `dataset_batches` deletion cascades to its data
  (used by the destructive demo reset).
- Append-only tables (`audit_logs`, `review_events`) are never updated or deleted by
  normal application workflows; only the destructive demo reset (admin-only) removes them.
