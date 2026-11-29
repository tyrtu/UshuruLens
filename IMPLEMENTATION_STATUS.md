# UshuruLens — Implementation Status

Progress log for the UshuruLens build. Records completed work, decisions, commands actually
run, verified results and remaining tasks. A phase is marked complete only once verified.

Last updated: 2026-11-26

---

## 0. Build location

The project is built in the canonical workspace:

    c:\Users\PROJECTS\Ushuru-Lens

> Note: writes to this folder were initially denied by the OS ACL (only `ReadAndExecute`
> for `BUILTIN\Users`). Building therefore started in a writable fallback
> (`c:\Users\user\Projects\Ushuru-Lens`). Write access was later restored, and the project
> was relocated here with `robocopy` (3660 files, 0 failures) and **re-verified** from this
> path: venv imports OK, dataset seeding OK, analysis run idempotent, `GET /health` → 200.
> A stale duplicate remains at the old fallback path (bulk recursive delete was blocked by
> the sandbox); it is unused and can be deleted manually.

No absolute paths are hardcoded inside the project.

---

## Environment inspection (Phase 0)

| Tool | Detected | Notes |
| --- | --- | --- |
| Node.js | v22.19.0 | available |
| npm | 11.2.0 | registry reachable |
| Python | 3.11.9 | `python` works; no `py` launcher |
| pip | 24.0 | PyPI reachable |
| git | 2.51.0 | available |
| Docker | **not installed** | cannot run Docker Compose locally |
| PostgreSQL / `psql` | **not installed** | no local Postgres server |

### Consequence and decision
The spec targets PostgreSQL + Docker Compose. That remains the **primary documented target**
(compose file, `psycopg` driver, Postgres-oriented migration). Because this machine has neither
Docker nor PostgreSQL, a **SQLite fallback** is supported for local dev and tests so the app can
genuinely run and be verified here. Rationale and money-precision handling:
`docs/decisions/ADR-002-database-sqlite-fallback.md`.

---

## Phase 0 — Inspect and plan

Status: **complete**

- [x] Inspected workspace (only the spec file present; nothing overwritten).
- [x] Confirmed tooling/environment (above).
- [x] System architecture, data-flow, analysis-pipeline, security docs.
- [x] Database schema + ERD (`docs/architecture/database-erd.md`).
- [x] API contract (`docs/API.md`).
- [x] Architecture decision records (`docs/decisions/`).
- [x] Risks and mitigations identified.
- [x] Task checklist created.

### Risks and mitigations
| Risk | Mitigation |
| --- | --- |
| No local Postgres (environment) | SQLite fallback for dev/tests; Postgres path validated in CI service container. |
| Money precision on SQLite | `MoneyType` decorator stores exact integer minor units on SQLite, `NUMERIC(18,2)` on Postgres. |
| Duplicate flags on re-analysis | Stable `dedupe_key` per flag + upsert preserving review state. |
| CSV formula injection | Central `csv_safety` neutraliser on every exported cell. |
| Demo auth mistaken for production auth | Labelled demo auth, env secret, docs + UI disclaimers; not claimed production-ready. |
| Scope creep | Spec-driven; no ML, no microservices, restrained UI. |

---

## Phase 1 — Foundation

Status: **complete (backend foundation verified; frontend items deferred to Phase 5)**

- [x] Repository structure (`backend/`, `docs/`, `.env.example`, `.gitignore`).
- [x] Config module (`Settings`, `USHURULENS_` prefix, prod secret enforcement).
- [x] DB layer (engine/session/base), Postgres + SQLite, FK pragma, `MoneyType`.
- [x] SQLAlchemy 2.x models — 10 tables; `create_all` verified.
- [x] Alembic setup + initial migration (`ceab715364e9`); `upgrade head`, `downgrade base`
      and `alembic check` (no drift) verified on SQLite.
- [x] FastAPI skeleton + `/health` (verified 200).
- [x] CLI (`python -m app.cli {init-db,seed,analyze,reset,info}`) verified end-to-end.
- [x] Docker Compose (`db` + `api`) and backend `Dockerfile` authored (cannot run locally —
      no Docker/Postgres; validated in CI).
- [x] CI workflow (`.github/workflows/ci.yml`): ruff job; SQLite test job; PostgreSQL
      service-container job that applies migrations, runs `alembic check` and executes the
      **full** suite against Postgres via `USHURULENS_TEST_DATABASE_URL`.
- [x] Ruff (backend) configured + clean (`ruff check` and `ruff format --check` both pass).
- [ ] ESLint/Prettier.
- [ ] Frontend skeleton.

> ESLint/Prettier and the frontend skeleton are frontend concerns delivered with Phase 5.

---

## Phase 2 — Synthetic data and analytics

Status: **complete (core + unit tests verified)**

- [x] Seeded, deterministic generator (businesses, transactions, 9-month window).
- [x] Seeded anomaly injection: amount mismatch, unusual amount, activity change,
      repeated references, plus data-quality defects.
- [x] Explainable rule engine R01–R04 (pure functions, no ML).
- [x] Data-quality checks DQ01–DQ07 (report-only).
- [x] `seed_service`: demo accounts, dataset persistence, activation, reset (FK-safe).
- [x] `analysis_service`: idempotent runs, `dedupe_key` upsert, supersede instead of delete,
      review state preserved, audit entry in the same transaction.
- [x] Verified: seed → analyse → re-analyse creates **0** duplicate flags (2nd run updates 106).
- [x] Tuning verified: flag rate **6.78 %** of transactions (target band 3–8 %); all four rules
      and all seven DQ checks fire; regeneration is byte-identical (deterministic).
- [x] Pytest unit tests for money utils, CSV safety, pagination, rules (R01/R04, determinism)
      and DQ checks (`app/tests/test_units.py`).

---

## Phase 3 — API and dashboard

Status: **complete (verified end-to-end)**

Delivered surface (all under `/api/v1`, see `docs/API.md`):

- [x] Auth: `POST /auth/login` (sliding-window rate limit → 429, user-enumeration-resistant),
      `GET /auth/me`, `POST /auth/logout`.
- [x] Dashboard: `GET /dashboard/summary`, `GET /dashboard/trends` (day|week|month).
- [x] Transactions: `GET /transactions` (paginated, filterable), `GET /transactions/{id}`
      (with rule explanations + data-quality briefs).
- [x] Flags: list/detail + review transitions `start-review`, `notes`, `outcome`, `resolve`,
      `dismiss`, `reopen` (admin-only), `assign`; `GET /review-queue`.
- [x] Data quality: `GET /data-quality/summary`, `GET /data-quality/findings`.
- [x] Meta: `GET /meta/rules`, `/meta/filters`, `/meta/notice`, `/meta/current-user`.
- [x] Dataset/admin: `GET /dataset`, `/dataset/batches`, `/dataset/analysis-runs`;
      `POST /admin/seed`, `/admin/reset-demo-data`, `/admin/analyze`,
      `/admin/batches/{id}/activate`, `/admin/import-csv` (admin-only).
- [x] Audit: `GET /audit-log` (admin-only).
- [x] Exports: `GET /reports/{transactions,flags,reviews,data-quality}.csv` — filter-parity with
      the JSON endpoints, 20 000-row cap, formula-injection-safe cells, provenance metadata
      block, and an `export.downloaded` audit entry per download.
- [x] All routes registered on the aggregated `/api/v1` router and import-verified
      (37 OpenAPI paths incl. `/health`).

Verified this session:

- [x] `app/tests/test_api_e2e.py` — 26 tests: auth + RBAC, dashboard, transactions, flags,
      full review lifecycle (OPEN → IN_REVIEW → RESOLVED, conflicts → 409, admin-only reopen
      → 403 for analysts), assignment, DQ, dataset, idempotent re-analysis preserving review
      state, CSV export headers/metadata, audit-log capture of downloads, and admin CSV import
      (create+analyse, audit entry, admin-only, confirmation required, per-row errors, replaces
      the active dataset, rejects duplicate refs).
- [x] `app/tests/test_units.py` — 32 tests for the pure logic (incl. 8 CSV-import cases).
- [x] **All backend tests pass** (72 total, re-verified 2026-11-26); `ruff check` and
      `ruff format --check` clean.

---

## Phase 4 — Review workflow

Status: **complete (verified by API tests, unit tests and Playwright E2E)**

- [x] Guarded status machine (OPEN → IN_REVIEW → RESOLVED/DISMISSED, admin-only reopen).
- [x] Illegal transitions rejected with `409 Conflict`; role violations with `403`.
- [x] Every transition appends a `review_events` row **and** an `audit_logs` row in one
      transaction (append-only history; no destructive edits).
- [x] Notes, outcome recording (`EXPLANATION_RECORDED`, etc.), assignment and reopen surfaces.
- [x] Verified: full lifecycle OPEN → IN_REVIEW → RESOLVED; conflicts → 409; analyst reopen
      → 403; admin reopen → 200; idempotent re-analysis preserves review state.
- [x] Verified end-to-end in the browser via Playwright (`e2e/review-flow.spec.ts`).

---

## Phase 5 — Frontend application

Status: **complete (verified: unit tests, lint, production build, E2E)**

- [x] React 18 + TypeScript + Vite 6 SPA; Tailwind; Recharts; `@tanstack/react-query`;
      `react-router-dom` 7.
- [x] Pages: Login, Dashboard, Transactions, Flags, Flag detail (review workflow),
      Review queue, Data quality, Reports, Audit log (admin), Dataset
      (seed / re-analyse / import CSV / activate / reset — admin-gated actions).
- [x] Auth context: token in **`sessionStorage`** (not `localStorage`), `RequireAuth`
      route guard, 401 → clear token + redirect, admin-only nav/RBAC.
- [x] API client (`src/lib/api.ts`): typed `ApiError`, query builder, error-envelope parsing,
      CSV filename extraction, bearer header, `uploadFile` multipart helper.
- [x] Component library: badges (severity/status/outcome), states (spinner/empty/error),
      modal, flag list, tables.
- [x] ESLint + Prettier configured and clean (1 benign `react-refresh` warning in `auth.tsx`).
- [x] Vitest: **51 tests across 5 files** — `api.test.ts` (20), `format.test.ts` (11),
      `Badges.test.tsx` (7), `States.test.tsx` (6), `auth.test.tsx` (7).
- [x] Production build verified (`tsc -b && vite build`; ~407 kB charts chunk gzip 111 kB).
- [x] Playwright E2E (**5 tests**, Chromium): access control (incl. admin-only CSV-import
      control visibility) + analyst review flow.
      Browsers installed under `frontend/.cache/ms-playwright` (sandbox cannot write AppData).

---

## Phase 6 — Documentation, CI and hardening

Status: **complete (verified)**

- [x] `README.md` — disclaimer, real screenshots, features, Mermaid architecture, stack,
      rule examples, local setup, demo accounts, testing, docs links, security/limitations.
- [x] `docs/TESTING.md` — 4-layer test strategy table + exact commands + CI job table.
- [x] `docs/LIMITATIONS.md` — non-affiliation, synthetic data, rule-based (no ML), demo auth,
      in-memory rate limit, SQLite caveats, explicit out-of-scope list.
- [x] `docs/RUNBOOK.md` — prereqs, SQLite & Docker quick starts, config table, demo accounts,
      CLI ops, migrations, tests, troubleshooting table, 9-step manual E2E checklist.
- [x] `docs/images/` — 15 screenshots captured from a live instance, in two uniform sizes:
      laptop `docs/images/laptop/` (1440×900) and phone `docs/images/phone/` (390×844), each
      including the login screen.
- [x] CI: 4th job `frontend` added (node 22, `npm ci`, lint, test, build) alongside the
      ruff, SQLite and PostgreSQL jobs.
- [x] `.env.example` files present for backend and frontend; no real secrets committed;
      DB file git-ignored; secrets-pattern scan clean.
- [x] Reset protection verified: CLI requires `--yes` **and** `allow_demo_reset`; API requires
      admin role **and** `confirm=true` **and** `allow_demo_reset`.
- [x] Production secret enforcement verified (`USHURULENS_SECRET_KEY` required when
      `environment=production`); CORS is an explicit allowlist with credentials disabled.
- [x] Security alignment: SPA token storage changed from `localStorage` to `sessionStorage`
      to match `docs/security-architecture.md` and `ADR-004`.

### Verification snapshot (2026-11-26)

| Layer | Result |
| --- | --- |
| Backend pytest | **72 passed** (includes user-provisioning API tests) |
| Backend ruff (`check` + `format --check`) | clean |
| Frontend vitest | **51 passed** (5 files) |
| Frontend eslint | 0 errors, 1 benign warning |
| Frontend production build | success |
| Playwright E2E (Chromium) | **5 passed** |
| Alembic `check` (no drift) | clean |

---

## Post-MVP — Admin CSV import

Status: **complete (verified by unit tests, API E2E tests, and a live round-trip)**

Requested by the user ("add admin CSV import"). Scoped to **synthetic/demo data only**, per the
spec's "do not import real data" constraint.

- [x] `app/services/import_service.py` — parses a single uploaded CSV with a `record_type`
      column (`business` / `transaction` rows) into the existing `GeneratedDataset`, which then
      flows through `seed_service` → `analysis_service` (same rules + DQ checks as generated
      data). Business rows validated strictly (real enums); transaction categoricals left as
      free text so DQ01–DQ07 report them. All-or-nothing with per-row `details`
      (`row`/`field`/`message`); 5 MB / 50 000-row caps; BOM-tolerant.
- [x] Global-uniqueness guard: `find_conflicting_refs` rejects `business_ref` /
      `transaction_ref` values that already exist anywhere (a real correctness issue surfaced by
      the tests, since the columns are `unique=True` DB-wide, not per batch).
- [x] `POST /api/v1/admin/import-csv` (admin-only, `multipart/form-data`): `file`, `confirm`
      (required), `run_analysis`. Activates the new batch, returns `{ dataset, analysis,
      message, warnings }`, and writes a `dataset.imported` audit entry with the filename and
      row counts.
- [x] `seed_service.create_dataset` extended to accept a pre-built dataset, a custom label
      and a custom audit action/metadata.
- [x] Frontend: **Import CSV** card on the *Dataset* page (admin-gated), `uploadFile` multipart
      helper in `src/lib/api.ts`, `ImportResponse` type in `src/types.ts`; per-row error details
      rendered on failure.
- [x] `python-multipart` added to `requirements.txt` (FastAPI upload/form dependency).
- [x] Docs: `docs/API.md` (endpoint), `docs/DATA.md` (column reference + example),
      `docs/RUNBOOK.md` (UI + curl usage).
- [x] Verified live: login → `POST /admin/import-csv` → `200` with dataset + analysis; an
      invalid row → `400` with structured per-row details and nothing persisted. Demo dataset
      re-activated afterwards so the demo state is unchanged.

---

## Post-MVP — User provisioning (Module 10)

Status: **complete (verified by API tests + frontend lint/tests/build)**

Completes the last outstanding Module 10 task from the project explanation ("user
provisioning and role assignment"). Role assignment, enable/disable, login/logout, session
handling, protected routes, backend authorization and access-denied handling already existed.

- [x] `POST /api/v1/users` (admin-only): provisions an account with a chosen username, full
      name, optional email, role and password. Username/email uniqueness enforced (`409`);
      the password is stored as an Argon2id hash and never returned.
- [x] `UserCreateRequest` schema: username `[A-Za-z0-9._-]{3,60}`, full name 1–120 chars,
      optional email (light shape check, consistent with the seeded `example.invalid` demo
      accounts), role (`admin|analyst`, default `analyst`), password 8–200 chars.
- [x] `users_repo.get_by_username` / `users_repo.email_in_use` lookups.
- [x] New `user.created` audit action; the creation writes its audit entry in the same
      transaction.
- [x] Frontend: **New user** button + create-account modal on the *Users* page (client-side
      password/confirm validation, server error surfacing).
- [x] Tests: RBAC (`401`/`403`), successful creation + sign-in with the new credentials,
      duplicate username/email (`409`), short password and malformed email (`422`), and the
      `user.created` audit entry.
- [x] Docs: `docs/API.md` "Users (admin only)" section.

---

## Post-MVP — Branding & app assets

Status: **complete (verified by frontend lint/tests/build)**

- [x] Consolidated all brand artwork under `frontend/public/assets/` (served at `/assets/…`),
      grouped into `logo/` (5 lockups/marks), `app-icons/` (5), `icons/` (27), `status/` (14),
      `charts/` (5) and `graphics/` (7).
- [x] Generated the favicon/app-icon set from the official mark (`favicon-16/32.png`,
      `apple-touch-icon.png`, `icon-192/512.png`) and a 1200×630 social card (`og-image.png`).
- [x] `index.html`: real PNG favicons + `site.webmanifest` + `theme-color` + Open Graph/Twitter
      meta tags (replacing the old inline SVG favicon).
- [x] `README.md`: full lockup shown at the top; header (`Layout.tsx`) and login page
      (`Login.tsx`) use the brand logo.
- [x] Full visual pass applying the pack inside the app UI (all icons decorative + `aria-hidden`,
      so accessible names are unchanged):
      - status/severity icons inside `StatusBadge`/`SeverityBadge` (`Badges.tsx`);
      - icons on the top navigation items (`Layout.tsx`);
      - empty-state illustration (with per-page override), error-state icon
        (`States.tsx`) and a 404 illustration (`NotFound.tsx`);
      - brand graphic panel on the login screen (`Login.tsx`);
      - action icons on buttons: Dataset seed/analysis/reset/import/activate, Reports download,
        Businesses search.
- [x] Added shared helpers: `components/Icon.tsx` (decorative `<img>`) and
      `lib/assets.ts` (asset path builders).
- [x] Docs visuals: brand graphics in `README.md` (logo + dots divider, shield, architecture
      graphic) and a small header graphic in `docs/API.md`, `docs/DATA.md`, `docs/TESTING.md`,
      `docs/RUNBOOK.md`, `docs/LIMITATIONS.md` and `docs/architecture/system-architecture.md`;
      corrected the README test counts to 72 (backend) / 51 (frontend).

---

## Post-MVP — UI polish & layout robustness

Status: **complete (verified by frontend lint/tests/build)**

Hardened the shell and shared components so nothing overflows off-screen, gets cut off, or
displays incorrectly across widths (down to ~360px):

- [x] Header (`Layout.tsx`): brand mark and right-hand controls are `shrink-0`; the primary nav
      is a `min-w-0 overflow-x-auto` row with `shrink-0 whitespace-nowrap` links and hidden
      scrollbar chrome (`no-scrollbar` utility in `index.css`) so it degrades gracefully instead
      of pushing the layout wide; the user block truncates (`max-w-[12rem]`, `truncate` + `title`).
- [x] `Modal.tsx`: dialog is a `max-h-[85vh]` flex column — the body scrolls
      (`min-h-0 flex-1 overflow-y-auto`) while the header/footer stay fixed, so tall forms are
      never cut off; footer wraps on narrow screens.
- [x] `Dashboard.tsx`: chart grid items get `min-w-0` (the Recharts/`ResponsiveContainer`
      overflow guard) alongside their bounded heights.
- [x] `Login.tsx`: both `lg:grid-cols-2` children get `min-w-0` so the graphic/form columns
      shrink correctly.
- [x] `TransactionDetail.tsx`: field grids gained intermediate breakpoints
      (`md:grid-cols-3`, `lg:grid-cols-4`) for smoother reflow.
- [x] `Users.tsx`: table action buttons wrap (`flex flex-wrap`).
- [x] Verified responsive/overflow patterns across pages: every `<table>` sits in an
      `overflow-x-auto` wrapper; `Pagination` and cards are already responsive.

---

## Post-MVP — Realistic import (lenient CSV ingest, monthly returns, wider vocabulary)

Status: **complete (verified: pytest 72, ruff, frontend lint/tests/build, live importer run)**

Triggered by a real test upload of three source-format CSVs
([`businesses.csv`](data/samples/businesses.csv), [`transactions.csv`](data/samples/transactions.csv),
[`monthly_returns.csv`](data/samples/monthly_returns.csv)) that the importer rejected. The
validated single-file test import is [`bulk_import.csv`](data/samples/bulk_import.csv). Three
gaps were found and fixed so that
realistic submissions are **accepted as-is** and any anomalies are surfaced later by the
data-quality engine instead of blocking the import:

- [x] **Single-file contract vs. three source files.** The importer expects one CSV with a
      `record_type` column; the source was three files with different column names. A converter
      merges them into one import-ready file, preserving blanks and original channel labels.
- [x] **Missing schema coverage.** `Sector` gained `Healthcare` and `ICT`; a `MonthlyReturn`
      entity + `ReturnSeed` + importer `return` support were added (returns are persisted via
      `seed_service` and validated strictly like businesses).
- [x] **Leniency policy.** Genuinely missing values are **kept as-is, never fabricated**:
      `Business.sector` and `Transaction.occurred_at` are now nullable (migration
      `24394f92345b`; up/down + `alembic check` verified). A blank sector/date is stored NULL and
      reported by DQ01/DQ03 rather than rejecting the file. Only *structural* problems
      (unknown refs, unparseable non-blank numbers, duplicate ids) remain all-or-nothing.
- [x] **Null-safety across the stack.** Rule engine (`TxnRecord.occurred_at`/`BusinessRecord`
      `sector`), R03 grouping, analysis loader, DQ checks (DQ03 missing-date finding, DQ07
      guard), Pydantic schemas and the frontend types/rendering (`"—"`) all handle NULL.
- [x] **Wider payment vocabulary.** `PaymentChannel` extended with real-world source-system
      labels (`Bank`, `MobileMoney`, `POS`, `Invoice`) alongside `Cash`/`Card`/`Mobile`/
      `Bank Transfer`/`Other`, so a realistic upload is not reported as an invalid category.
- [x] Tests: `test_dq03_flags_missing_date`,
      `test_csv_import_keeps_blank_business_sector_as_null`,
      `test_csv_import_keeps_blank_transaction_date_as_null`.
- [x] Docs: `docs/DATA.md` (field lists + import column reference incl. `return` rows and the
      blank-value policy) and `docs/API.md` (import endpoint note).
- [x] Verified live: the merged 3-file dataset (300 businesses, 11,747 transactions, 3,600
      returns) imports cleanly through `build_dataset_from_csv`; its blanks are preserved and
      accepted.

---

## Remaining / out of scope here

- Fresh-clone verification — **not run**: the repo is now initialized and pushed to
  `https://github.com/tyrtu/UshuruLens`, but cloning into a clean directory and walking the
  `README`/`RUNBOOK` setup steps end-to-end is still open.
- Docker Compose / live PostgreSQL — cannot run on this machine (no Docker/Postgres);
  the compose file and the CI PostgreSQL job cover that path.
- A stale duplicate build remains at the old fallback path
  (`c:\Users\user\Projects\Ushuru-Lens`); unused, safe to delete manually.
