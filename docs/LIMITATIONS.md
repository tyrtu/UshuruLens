# Limitations

<p align="center">
  <img src="../frontend/public/assets/graphics/shield-lock.png" alt="" width="72" />
</p>

UshuruLens is an **educational portfolio prototype**. This document states plainly what it is
not, so the demo is not mistaken for a production revenue-compliance or case-management system.

## Scope and affiliation

- **Not affiliated with, endorsed by, or connected to** the Kenya Revenue Authority (KRA) or any
  government body. "Ushuru" is used descriptively; the project is an independent study.
- **No real taxpayer data.** Every business, transaction, flag and review in the app is
  **synthetically generated** from a fixed random seed. Nothing is sourced from any live system.
- **No integration** with KRA iTax, bank feeds, ERP systems or any external data provider.
- **No official compliance or accuracy claim.** Flags are *rule-based indicators for human
  review*, not findings of wrongdoing, tax liability or fraud.

## Analytics

- **Rule-based, not machine learning.** Analytics are deterministic, explainable rules
  (R01–R04) and data-quality checks (DQ01–DQ07) implemented as pure functions. There is no ML
  model, no training, no scoring and no "risk score".
- **Thresholds are illustrative configuration**, not calibrated to any real distribution. They
  are visible in `backend/app/rules/config.py` and versioned with each analysis run.
- **No causal or predictive claims.** A flag means "this record matched a heuristic worth a
  human look", nothing more.
- Rule coverage is intentionally small (four rules). It demonstrates the architecture; it is not
  a comprehensive compliance rulebook.

## Authentication and security

- **Demo authentication only.** JWT + Argon2id with demo accounts is suitable for a local demo,
  **not production**. There is no SSO, MFA, account lockout lifecycle, or password rotation.
- **Login rate limiting is in-memory** (per-process sliding window). It is not distributed and
  resets on restart; a real deployment needs a shared store (e.g. Redis).
- **Tokens are stateless**; logout is client-side plus an audit entry — there is no server-side
  revocation list.
- Secrets are environment-provided and `.env` is git-ignored, but this is a prototype and has
  **not** undergone a professional security audit or penetration test.

## Database and deployment

- The **documented primary target is PostgreSQL** (Docker Compose / CI). This machine has no
  local Docker or PostgreSQL, so local development and the default test run use a **SQLite
  fallback**. A custom `MoneyType` keeps money exact (integer minor units on SQLite,
  `NUMERIC(18,2)` on PostgreSQL), but SQLite is a development convenience, not a production
  engine — see `docs/decisions/ADR-002-database-sqlite-fallback.md`.
- The stack is a **modular monolith**; there is no horizontal scaling, queue, cache or CDN.
- Migrations exist (Alembic) but there is no zero-downtime migration or backup/restore strategy.
- Deployment is demonstrated **locally** (Compose or two dev servers). No hosted environment,
  TLS termination, reverse proxy hardening or observability stack is included.

## Data volume

- The synthetic dataset is small (≈10k transactions) and runs analysis synchronously in-process.
  There is no job queue, streaming ingestion, or big-data pipeline.
- Exports are capped (20,000 rows) and generated in memory.

## Frontend

- Responsive and accessible to a reasonable degree (semantic landmarks, labelled controls,
  focus states), but **not audited against WCAG** and not tested across a full browser matrix.
- Charts are illustrative; there is no drill-down analytics or saved-view feature.

## Explicitly out of scope

- Real ingestion from any tax/bank system;
- multi-tenancy, organisations or fine-grained per-record permissions;
- workflow customisation, SLAs, notifications or case assignment rules;
- audit immutability guarantees beyond append-only writes within the app database;
- internationalisation, currency handling beyond KES, or tax-rule configuration.

These are honest boundaries for a student/portfolio prototype, chosen deliberately to keep the
project understandable, reliable and defensible in review.
