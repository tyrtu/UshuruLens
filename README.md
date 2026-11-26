<p align="center">
  <img src="frontend/public/assets/logo/ushurulens-logo-full-flag-underline.png" alt="UshuruLens" width="380" />
</p>

<p align="center">
  <img src="frontend/public/assets/graphics/brand-color-dots.png" alt="" width="120" />
</p>

# UshuruLens

> Explainable analytics and case-review workflows built on **synthetic** revenue data.

UshuruLens is an educational prototype that demonstrates how a revenue-compliance team could
inspect synthetic transaction data, understand **why** an analytical flag was raised, review it
through a small case workflow, and export the results — with a full audit trail. It is a
portfolio/learning project, not a product.

## ⚠️ Disclaimer

- **Not affiliated with, endorsed by, or connected to the Kenya Revenue Authority (KRA) or any
  government body.**
- **All data is synthetic.** Businesses and transactions are generated from a fixed random seed.
  No real taxpayer data is used, and there is **no integration** with any live system.
- **Flags are rule-based indicators for human review — not evidence of wrongdoing, tax liability
  or fraud.** Analytics are deterministic and explainable; there is no machine learning and no
  "risk score".
- **Demo authentication only** (JWT + Argon2id). Not production-hardened. See
  [docs/LIMITATIONS.md](docs/LIMITATIONS.md).

<p align="center">
  <img src="frontend/public/assets/graphics/shield-lock.png" alt="" width="72" />
</p>

## Screenshots

| Dashboard | Flags |
| --- | --- |
| ![Dashboard](docs/images/dashboard.png) | ![Flags](docs/images/flags.png) |

| Flag detail (explainable) | Review queue |
| --- | --- |
| ![Flag detail](docs/images/flag-detail.png) | ![Review queue](docs/images/review-queue.png) |

More in [`docs/images/`](docs/images/) (login, transactions, data quality, reports, audit log).

## Features

- **Synthetic dataset generator** — businesses and 9 months of transactions, deterministic for a
  given seed, with anomalies injected on purpose.
- **Explainable rule engine (R01–R04)** — every flag stores the rule, version, matched values and
  a human-readable explanation (see [Rule examples](#rule-examples)).
- **Data-quality checks (DQ01–DQ07)** — report-only findings for missing/invalid data.
- **Idempotent analysis** — re-running analysis upserts by a stable dedupe key; it never
  duplicates flags and preserves review state.
- **Dashboard** — totals, flag rate, review breakdown, flags by rule, sector mix and trends.
- **Review workflow** — `OPEN → IN_REVIEW → RESOLVED/DISMISSED`, notes, outcomes, assignment,
  and admin-only reopen, all validated server-side.
- **Audit log** — append-only record of logins, review actions and exports (admin-visible).
- **Admin CSV import** — admins can upload synthetic `business`/`transaction` data from a CSV
  (validated, all-or-nothing, analysed by the same rules); see `docs/DATA.md` for the format.
- **Filtering, sorting, pagination and CSV exports** — exports preserve filters, neutralise CSV
  formula injection, and embed provenance metadata.
- **Roles** — `admin` and `analyst`, enforced on the server (not just the UI).

## Architecture

A **modular monolith**: one FastAPI app with clear module boundaries, and a React SPA that talks
to it over `/api/v1`.

<p align="center">
  <img src="frontend/public/assets/graphics/database-network.png" alt="Modular monolith" width="180" />
</p>

```mermaid
flowchart LR
    subgraph Client
        SPA["React SPA<br/>(Vite + Tailwind + Recharts)"]
    end
    subgraph Backend["FastAPI (modular monolith)"]
        API["API routers<br/>auth · dashboard · transactions · flags ·<br/>data-quality · reports · dataset · audit"]
        SVC["Services<br/>seed · analysis · review · audit"]
        RULES["Rule engine<br/>R01–R04 + DQ01–DQ07"]
        REPO["Repositories<br/>(queries & filters)"]
    end
    DB[("PostgreSQL (primary)<br/>· SQLite (local fallback)")]

    SPA -->|"/api/v1 (JSON, Bearer JWT)"| API
    API --> SVC
    SVC --> RULES
    API --> REPO
    SVC --> DB
    REPO --> DB
```

Details: [system architecture](docs/architecture/system-architecture.md) ·
[data flow](docs/architecture/data-flow.md) · [analysis pipeline](docs/architecture/analysis-pipeline.md) ·
[database ERD](docs/architecture/database-erd.md) · [security](docs/architecture/security-architecture.md).

## Stack

| Area | Choice |
| --- | --- |
| Backend | Python 3.11, FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic |
| Database | PostgreSQL 16 (primary target) · SQLite (local fallback, exact-precision `MoneyType`) |
| Auth | Demo JWT + Argon2id, server-side RBAC, login rate limiting |
| Frontend | React 18, TypeScript, Vite 6, Tailwind CSS, Recharts, TanStack Query, React Router |
| Testing | pytest (backend) · Vitest + Testing Library (frontend) · Playwright (E2E) |
| Tooling | ruff, ESLint, Prettier, GitHub Actions CI, Docker Compose |

## Rule examples

Rules are deterministic and their thresholds live in one place
(`backend/app/rules/config.py`, versioned with each analysis run). Examples of what a flag says:

- **R01 — Recorded vs declared amount mismatch.** "Recorded amount 125,000.00 differs from the
  declared amount 82,000.00 by 34.4% (absolute 43,000.00, thresholds ≥ 20% and ≥ 10,000.00)."
- **R02 — Unusual transaction amount for this business.** Compares an amount against the same
  business's own history using a robust median/MAD baseline (requires ≥ 10 prior records).
- **R03 — Sudden change in business activity.** Flags a business whose recent (30-day) transaction
  count changes substantially versus its prior 90-day baseline.
- **R04 — Repeated source reference.** Flags transactions reusing the same synthetic source
  reference — an indicator worth a look, not an assertion of wrongdoing.

Each flag detail page shows the rule, its version, the matched values and this explanation, plus
an append-only review history.

## Local setup

Two supported paths. Quickest (no Docker): the SQLite fallback.

```powershell
# 1. Backend
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
Copy-Item ..\.env.example .env                     # safe, local demo defaults
.\.venv\Scripts\python.exe -m app.cli init-db      # schema + demo accounts
.\.venv\Scripts\python.exe -m app.cli seed         # generate + analyse synthetic data
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000

# 2. Frontend (second terminal)
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>. The Vite dev server proxies `/api` to the backend on `:8000`.

Prefer Docker + PostgreSQL (the primary target)? Use `docker compose up --build`, then
`docker compose exec api python -m app.cli seed`. Full instructions, configuration, migrations and
troubleshooting are in [docs/RUNBOOK.md](docs/RUNBOOK.md).

## Demo accounts

Clearly fake, local-only credentials (changeable via `.env`):

| Role | Username | Password |
| --- | --- | --- |
| Admin | `admin` | `AdminDemo123!` |
| Analyst | `analyst` | `AnalystDemo123!` |

## Testing

```powershell
# Backend
cd backend
.\.venv\Scripts\python.exe -m pytest              # 72 tests
.\.venv\Scripts\python.exe -m ruff check app migrations

# Frontend
cd frontend
npm test                                          # 51 tests
npm run lint
npm run build
npm run test:e2e                                  # Playwright (backend must be running+seeded)
```

Strategy and coverage per layer: [docs/TESTING.md](docs/TESTING.md).

## Documentation

- [API reference](docs/API.md) — endpoints, params and example responses
- [Data & dataset](docs/DATA.md) — schema and synthetic methodology
- [Testing](docs/TESTING.md) — strategy, commands, CI
- [Runbook](docs/RUNBOOK.md) — setup, seed, reset, migrations, troubleshooting
- [Limitations](docs/LIMITATIONS.md) — what this is **not**
- [Architecture diagrams](docs/architecture/) and [ADRs](docs/decisions/)

## Security and limitations

- Server-side RBAC on every protected route; demo JWT + Argon2id.
- CSV exports neutralise formula injection and carry provenance metadata; audit log is append-only.
- Secrets are environment-provided; `.env` is git-ignored and no secret is committed.
- Rate limiting is in-memory; tokens are stateless (no revocation list); no security audit has
  been performed. The full, honest list is in [docs/LIMITATIONS.md](docs/LIMITATIONS.md).

## Roadmap

- Optional PostgreSQL-only deployment guide and container hardening.
- More rules and configurable thresholds via the UI.
- Server-side pagination for the audit log; saved filter views.
- Accessibility audit and cross-browser E2E matrix.

## Author

Built as a solo learning/portfolio project. Add your name and links here.

## License

Add a license (e.g. MIT) before distributing. Intended for educational use.
