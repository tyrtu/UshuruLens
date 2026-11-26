# ADR-002 — PostgreSQL primary with an exact SQLite fallback

**Status:** accepted

## Context
The specification requires PostgreSQL and Docker Compose. The build machine has **neither
Docker nor a PostgreSQL server installed**, and the intended workspace is read-only. The spec
instructs the agent to "use a local alternative and document the limitation rather than
blocking unnecessarily".

## Decision
- **PostgreSQL 16 remains the primary, documented target**: `psycopg` driver, a
  `docker-compose.yml` with a Postgres service, and CI running the backend test suite against
  a real Postgres service container.
- A **SQLite fallback** is supported for local development and automated tests, selected purely
  by `DATABASE_URL`. The same SQLAlchemy models and services run on both.

### Money precision
Monetary columns use a small `MoneyType(TypeDecorator)`:
- on **PostgreSQL**: `NUMERIC(18,2)` → `Decimal` (exact);
- on **SQLite**: stored as an **integer number of minor units (cents)** and converted
  back to `Decimal` on read.
This guarantees monetary values are exact and never float on either engine, and keeps
`SUM`/`AVG`/range filters working in SQL on both.

### Enum handling
Python enums use `native_enum=False` with a CHECK constraint, which behaves identically on
Postgres (VARCHAR + CHECK) and SQLite, and avoids dialect-specific migration steps.

## Consequences
- The app genuinely runs and is testable in this environment (SQLite) without Docker.
- Postgres-specific behaviour is validated in CI, not locally.
- Documented in `IMPLEMENTATION_STATUS.md`, `docs/RUNBOOK.md` and `docs/LIMITATIONS.md`.
- Trade-off: SQLite does not enforce all Postgres semantics (e.g. strict typing); tests that
  depend on Postgres-only features are avoided or guarded.
