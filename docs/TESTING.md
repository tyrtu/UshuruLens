# Testing

<p align="center">
  <img src="../frontend/public/assets/icons/icon-checklist.png" alt="" width="56" />
</p>

UshuruLens is verified with four layers of tests. Everything below runs **locally** and in
CI (`.github/workflows/ci.yml`). No test requires Docker or a real KRA/PostgreSQL service
except the optional PostgreSQL CI job, which runs the same suite against a Postgres service
container.

> Tests use **synthetic data only** (seeded with a fixed seed) and a temporary database that
> is created and dropped per run. No real taxpayer data is ever involved.

---

## Layers at a glance

| Layer | Tooling | Location | Count |
| --- | --- | --- | --- |
| Backend unit | pytest | `backend/app/tests/test_units.py` | 35 |
| Backend integration (API) | pytest + FastAPI TestClient (httpx) | `backend/app/tests/test_api_e2e.py` | 41 |
| Frontend unit / component | Vitest + Testing Library | `frontend/src/**/*.test.ts(x)` | 51 |
| Browser end-to-end | Playwright (Chromium) | `frontend/e2e/` | 5 |

---

## Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest            # run everything
.\.venv\Scripts\python.exe -m pytest -q         # quiet
.\.venv\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing
```

Lint / format (must stay clean in CI):

```powershell
.\.venv\Scripts\python.exe -m ruff check app migrations
.\.venv\Scripts\python.exe -m ruff format --check app migrations
```

### `test_units.py` (35 tests)

Pure logic, no HTTP and no database:

- **Money utils** — exact minor-unit arithmetic and 2-dp string formatting (never floats).
- **CSV injection safety** — cells beginning with `=`, `+`, `-`, `@`, tab or CR are neutralised.
- **Pagination** — page/page_size clamping and page-count maths.
- **Rule engine** — R01 (amount mismatch) and R04 (duplicate reference) fire on crafted inputs
  and stay silent otherwise; rule evaluation is **deterministic** for a fixed seed.
- **Data-quality checks** — DQ01–DQ07 detect their target defects.
- **CSV import** — builds datasets from business, transaction and monthly-return rows; derives
  registration age, preserves valid missing values, rejects invalid rows / duplicate refs /
  a missing `record_type` column / empty input, and slugifies import labels.

### `test_api_e2e.py` (41 tests)

Drives the real FastAPI app through `TestClient` against a temporary database seeded with a
small synthetic dataset:

- login success/failure, user-enumeration resistance, rate limiting;
- RBAC (analyst vs admin) on admin-only and reviewer-only routes;
- dashboard summary + trends shapes and invariants;
- transaction filtering, sorting, pagination;
- flag listing/detail with rule explanations;
- the full review lifecycle `OPEN → IN_REVIEW → RESOLVED`, `dismiss`, admin-only `reopen`
  (analyst `reopen` → 422), `assign`, and notes;
- dataset endpoints and **idempotent** re-analysis (re-running preserves review state and
  creates no duplicate flags);
- CSV exports: headers, provenance metadata block, and one `export.downloaded` audit entry each;
- admin CSV import: creates + analyses datasets including monthly returns, writes a
  `dataset.imported` audit entry, is admin-only, requires confirmation, returns per-row errors
  without importing anything, replaces the active dataset, and rejects references that already
  exist;
- audit-log capture of review actions;
- **regression guard**: flags span both transaction and business scopes, every flag carries a
  `business_ref`/`sector`, and the dashboard aggregations sum to the flags-list total.

### Fixtures

`backend/app/tests/conftest.py` builds an isolated app instance and database per test session,
applies the schema, seeds users and a synthetic dataset, and yields authenticated clients for
both roles. It honours `USHURULENS_TEST_DATABASE_URL` so the same tests can run against
PostgreSQL.

---

## Frontend

```powershell
cd frontend
npm install
npm test            # vitest run
npm run lint        # eslint
npm run build       # tsc -b && vite build
```

### Vitest suites (51 tests)

- `src/lib/format.test.ts` (11) — money/percent/number/date formatting and `humanize`; em-dash
  fallbacks for missing or invalid values.
- `src/lib/api.test.ts` (20) — token storage; `buildQuery` (drops null/empty, keeps `0`/`false`,
  expands arrays, encodes values); `parseErrorResponse` envelope handling; `filenameFromDisposition`;
  `request` (bearer header, JSON body, typed `ApiError`, `204` handling, and the `401` → clear
  token + broadcast `UNAUTHORIZED_EVENT` behaviour); `uploadFile` (multipart body + fields, bearer
  header, no manual `Content-Type`, typed `ApiError` on rejection).
- `src/lib/auth.test.tsx` (7) — `RequireAuth` redirects unauthenticated visitors to `/login`,
  shows a loading status while restoring a session, renders the protected route once
  authenticated, and clears the session when `/auth/me` rejects; `useAuth` derives `isAdmin`;
  `login` persists the token and user.
- `src/components/Badges.test.tsx` (7) — severity/status/outcome badge labels and fallbacks.
- `src/components/States.test.tsx` (6) — spinner/loading, empty state, and error state
  (403 → access-denied with no retry; retry callback; generic fallback).

---

## End-to-end (Playwright)

`frontend/e2e/review-flow.spec.ts` (5 tests):

- Access control: an unauthenticated visit to a protected route is redirected to `/login`; an
  analyst does not see the admin-only **Audit Log** nav item or the **Import CSV** control; an
  admin does see the import control (and the button stays disabled until confirmed).
- The spec §13 minimum flow as the analyst:

1. log in as the analyst;
2. open the dashboard;
3. filter to open flags;
4. open a flag;
5. start the review;
6. add a note;
7. resolve with an outcome and reason;
8. verify status and history (across a reload);
9. sign out and confirm protected routes are unreachable again.

The backend must be running and seeded (see [RUNBOOK.md](./RUNBOOK.md)). Playwright starts the
Vite dev server automatically (`webServer` in `frontend/playwright.config.ts`) and proxies
`/api` to the backend on `http://localhost:8000`.

```powershell
cd frontend
npx playwright install chromium     # one-time browser download
npm run test:e2e                    # runs the flow headless
npm run test:e2e -- --ui            # interactive (optional)
```

> In sandboxed environments that block writes to the default browser cache
> (`%LOCALAPPDATA%\ms-playwright`), set `PLAYWRIGHT_BROWSERS_PATH` to a writable folder before
> installing and running, e.g. `$env:PLAYWRIGHT_BROWSERS_PATH=".cache/ms-playwright"`.

If a browser binary cannot be downloaded, the flow is still covered by the backend integration
tests above; a manual checklist mirroring these nine steps is in
[RUNBOOK.md](./RUNBOOK.md#10-manual-end-to-end-checklist).

---

## CI

`.github/workflows/ci.yml` runs four jobs, all of which must pass:

| Job | What it does |
| --- | --- |
| `lint` | `ruff check` + `ruff format --check` over `app` and `migrations`. |
| `test-sqlite` | full pytest suite on the SQLite fallback (with coverage). |
| `test-postgres` | PostgreSQL 16 service container: `alembic upgrade head`, `alembic check` (schema drift), then the full suite against Postgres via `USHURULENS_TEST_DATABASE_URL`. |
| `frontend` | `npm ci`, `npm run lint`, `npm test`, `npm run build`. |

CI fails on any lint error or test failure.
