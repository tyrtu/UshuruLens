# Runbook

<p align="center">
  <img src="../frontend/public/assets/icons/icon-settings.png" alt="" width="56" />
</p>

Operational guide for running, seeding, migrating and troubleshooting UshuruLens locally.

All commands assume the repository root is `ushurulens/`. Backend commands run from
`backend/`, frontend commands from `frontend/`.

> **Synthetic data only.** Everything below creates or resets *synthetic* data. Never point
> `USHURULENS_DATABASE_URL` at a database that holds real data.

---

## 1. Prerequisites

| Tool | Version used | Notes |
| --- | --- | --- |
| Python | 3.11+ | backend runtime |
| Node.js | 20+ (22 used) | frontend build/dev |
| Docker + Compose | optional | for the PostgreSQL path; not required for the SQLite path |
| PostgreSQL 16 | optional | primary documented target; not required locally |

---

## 2. Quick start — local, no Docker (SQLite)

This is the fastest way to get a running, seeded demo on a machine without Docker/PostgreSQL.
A custom `MoneyType` preserves exact money precision on SQLite.

```powershell
# Backend
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
Copy-Item ..\.env.example .env                 # safe demo defaults
.\.venv\Scripts\python.exe -m app.cli init-db  # create schema + demo accounts
.\.venv\Scripts\python.exe -m app.cli seed     # generate + analyse a synthetic dataset
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
# → API on http://localhost:8000  (Swagger UI at /docs, health at /health)
```

```powershell
# Frontend (second terminal)
cd frontend
npm install
npm run dev
# → http://localhost:5173  (Vite proxies /api to http://localhost:8000)
```

Sign in with a demo account (see §5).

---

## 3. Quick start — Docker Compose (full stack, PostgreSQL)

Requires Docker. `docker-compose.yml` starts PostgreSQL 16, the API and the web app. The API
container applies migrations and then runs `app.cli bootstrap`, which creates the demo accounts
and — only when the database has no active dataset — seeds and analyses one. The stack is
therefore usable the moment it starts, and restarting it never overwrites existing data.

```powershell
Copy-Item .env.example .env
docker compose up --build
# → app  http://localhost:8080
#   API  http://localhost:8000   (Swagger at /docs)
#   db   localhost:5432          (db/user/password: ushurulens)
```

The `web` container serves the built SPA and proxies `/api` and `/health` to the API, so the
browser only ever talks to a single origin. No `VITE_API_BASE` is needed for this shape.

To regenerate the synthetic dataset at any time:

```powershell
docker compose exec api python -m app.cli seed
```

---

## 4. Configuration

Backend settings use the `USHURULENS_` prefix and are read from the environment or `.env`
(copy `.env.example`). Key variables:

| Variable | Default | Purpose |
| --- | --- | --- |
| `USHURULENS_ENVIRONMENT` | `development` | `development` \| `production`; production enforces a real secret. |
| `USHURULENS_SECRET_KEY` | insecure dev value | JWT signing key. **Must** be set to a strong value outside development. |
| `USHURULENS_DATABASE_URL` | `sqlite:///./ushurulens.db` | SQLAlchemy URL. Use `postgresql+psycopg://…` for Postgres. |
| `USHURULENS_CORS_ORIGINS` | localhost dev origins | Comma-separated allowlist (no wildcard). |
| `USHURULENS_ALLOW_DEMO_RESET` | `true` | Gates the destructive reset endpoint/CLI. |
| `USHURULENS_DEFAULT_SEED` | `42` | Seed for deterministic generation. |
| `USHURULENS_DEMO_ADMIN_*` / `USHURULENS_DEMO_ANALYST_*` | demo creds | Demo account username/password. |

Frontend configuration lives in `frontend/.env.example` (`VITE_API_BASE`, optional).

---

## 5. Demo accounts

Local demo credentials (also in `.env.example`). They are **clearly fake, local-only** and
should be changed for anything beyond a demo.

| Role | Username | Password | Can do |
| --- | --- | --- | --- |
| Admin | `admin` | `AdminDemo123!` | everything, incl. seeds/reset, batch activation, reopen flags, audit log |
| Analyst | `analyst` | `AnalystDemo123!` | review workflow (start/note/outcome/resolve/dismiss), read dashboards/exports |

---

## 6. Common operations

All backend CLI commands run from `backend/`:

```powershell
.\.venv\Scripts\python.exe -m app.cli init-db     # create tables + demo accounts (idempotent)
.\.venv\Scripts\python.exe -m app.cli bootstrap   # init-db + a first dataset, only if none exists
.\.venv\Scripts\python.exe -m app.cli seed        # new synthetic dataset + analysis
.\.venv\Scripts\python.exe -m app.cli seed --transactions 20000 --seed 7 --no-analyze
.\.venv\Scripts\python.exe -m app.cli analyze     # (re)analyse the active dataset — idempotent
.\.venv\Scripts\python.exe -m app.cli info        # active dataset + row counts
.\.venv\Scripts\python.exe -m app.cli reset --yes # delete synthetic data (keeps users + audit)
```

`bootstrap` is what container startup uses; unlike `seed` it never creates a second dataset if
one already exists, so it is safe to run repeatedly.

**Reset** is destructive and requires `--yes` *and* `USHURULENS_ALLOW_DEMO_RESET=true`.
Re-running **`analyze` is safe**: flags are de-duplicated by a stable key and review state is
preserved (a second run creates 0 duplicate flags).

Admins can also trigger these from the UI/API: `POST /api/v1/admin/seed`,
`/admin/analyze`, `/admin/reset-demo-data`, `/admin/batches/{id}/activate`.

### Importing a CSV (admin)

Use the **Import CSV** control on the *Dataset* page (visible to admins), or call the API
directly. The file must be synthetic data in the documented format (`docs/DATA.md`); invalid
rows reject the whole upload with per-row messages shown in the UI.

```powershell
# multipart upload; -F fields are read by the backend via FastAPI Form
curl.exe -X POST "http://127.0.0.1:8000/api/v1/admin/import-csv" `
  -H "Authorization: Bearer <ADMIN_TOKEN>" `
  -F "file=@data.csv;type=text/csv" -F "confirm=true" -F "run_analysis=true"
```

The import **replaces the active dataset** (the previous batch stays available and can be
re-activated from the *Batches* table). References must be unique across the database; prefix
them (e.g. `IMP-B000001`, `IMP-T0001`) to avoid clashing with generated `SB-…` / `TXN-…` ids.

---

## 7. Migrations

```powershell
cd backend
.\.venv\Scripts\python.exe -m alembic upgrade head          # apply migrations
.\.venv\Scripts\python.exe -m alembic check                 # detect schema drift (CI gate)
.\.venv\Scripts\python.exe -m alembic downgrade base        # roll everything back
.\.venv\Scripts\python.exe -m alembic revision --autogenerate -m "describe change"
```

`create_all` is used by `init-db` for the SQLite convenience path; **Alembic is the source of
truth** for the schema and is what CI applies against PostgreSQL.

---

## 8. Tests

See [TESTING.md](./TESTING.md) for the full strategy. Quick reference:

```powershell
# Backend
cd backend
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check app migrations
.\.venv\Scripts\python.exe -m ruff format --check app migrations

# Frontend
cd frontend
npm test
npm run lint
npm run build
```

---

## 9. Troubleshooting

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `401 UNAUTHENTICATED` immediately after login | token expired / clock skew | sign in again; token TTL is `USHURULENS_ACCESS_TOKEN_EXPIRE_MINUTES`. |
| `429 RATE_LIMITED` on login | too many attempts (in-memory window) | wait for the window, or lower `USHURULENS_LOGIN_RATE_LIMIT_ATTEMPTS` friction by restarting the API. |
| CORS error in the browser console | origin not in the allowlist | add the origin to `USHURULENS_CORS_ORIGINS`. |
| Dashboard shows zeros | no active dataset / not analysed | run `app.cli seed` (or `analyze`) with the backend stopped, then restart. |
| `alembic check` reports drift | model changed without a migration | create a migration (`alembic revision --autogenerate`). |
| `reset` refuses to run | missing `--yes` or reset disabled | pass `--yes` and ensure `USHURULENS_ALLOW_DEMO_RESET=true`. |
| Postgres connection refused | DB not up / wrong URL | `docker compose up db`, check `USHURULENS_DATABASE_URL`. |
| Frontend can't reach the API | backend not running / wrong base | start the API on `:8000`, or set `VITE_API_BASE`. |

Logs: uvicorn prints request/exception logs to the console. Errors use a consistent envelope
(`{ "error": { "code", "message", "details" } }`) — see [API.md](./API.md).

---

## 10. Manual end-to-end checklist

Mirrors the spec §13 minimum flow. Use it if the Playwright browser binary is unavailable.

1. [ ] **Login as analyst** (`analyst` / `AnalystDemo123!`) → lands on the Dashboard.
2. [ ] **Dashboard** shows totals, flag-rate, review breakdown, charts and the disclaimer banner.
3. [ ] **Transactions** → filter to flagged → results update; pagination works.
4. [ ] Open a **flag** detail → rule explanation, evidence and severity are visible.
5. [ ] **Start review** → status becomes `IN_REVIEW`.
6. [ ] **Add a note** → note appears in the history with author and timestamp.
7. [ ] **Resolve** with an outcome + reason → status becomes `RESOLVED`.
8. [ ] **Verify** status and history persist after a page reload.
9. [ ] **Log out** → redirected to login; protected routes are inaccessible.

Additional checks: analyst cannot see the Audit Log (admin-only); admin can reopen a resolved
flag; CSV exports download with filters preserved; the audit log records the review actions.
