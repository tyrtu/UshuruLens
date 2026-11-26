# UshuruLens — Master Project Specification
## Revenue Compliance Analytics & Case Review Prototype

**Document purpose:** This is the authoritative implementation brief for an AI coding agent building UshuruLens. Read it fully before implementation. It defines product scope, architecture, data, workflows, requirements, quality gates, UX, security, testing, documentation and delivery. Make sensible decisions within these constraints without asking the user routine clarification questions.

---

## 1. Product vision

UshuruLens is an independent educational software prototype inspired by the general challenges of revenue administration, data quality, analytics and case review. It helps a fictional analyst explore **synthetic business transaction data**, identify explainable anomalies, review flagged records and document review outcomes.

It is not a tax calculator, tax advice product, taxpayer surveillance system, nor a replica of any Kenya Revenue Authority (KRA) internal system. It is not affiliated with KRA. All data, rules, identifiers, rates, entities and scenarios are synthetic and clearly labeled.

### Main objective
Create a straightforward, usable, complete end-to-end application that demonstrates:
- full-stack software development;
- relational database design and migrations;
- data generation, validation and analytics;
- explainable rule-based anomaly flagging;
- workflow and case management;
- security, auditability and privacy-aware design;
- automated tests, CI and deployment readiness;
- clean documentation and professional presentation.

### Target user
A fictional Revenue Analytics Reviewer who needs to:
1. see an overview of synthetic data;
2. find records flagged by transparent rules;
3. understand why a record was flagged;
4. review it without assuming wrongdoing;
5. record a conclusion and notes;
6. view review history and aggregate trends.

---

## 2. Scope and non-goals

### MVP must include
- responsive web application;
- demo sign-in (securely implemented; no real taxpayer identities);
- role-based access for `admin` and `analyst`;
- overview dashboard;
- transaction explorer with filtering, search, pagination and sorting;
- data-quality checks;
- explainable anomaly/risk indicators using transparent deterministic rules;
- case review workflow;
- audit log;
- CSV export of filtered synthetic data and review results;
- synthetic data generation and reset/seed utility;
- REST API with validation and documented schemas;
- database persistence;
- automated backend and frontend tests;
- Docker-based local setup;
- CI workflow;
- documentation and demo instructions.

### Explicitly out of scope
- connection to KRA, iTax, eTIMS, government systems, real taxpayer data or real tax accounts;
- legal tax advice, actual tax computation, tax filing, payments or enforcement;
- real-time external data collection;
- scraping or importing personal/business data from the internet;
- automatic accusation, enforcement recommendation, taxpayer sanction or decision;
- ML models that claim to predict tax evasion;
- complicated microservices, Kubernetes, Kafka or unnecessary infrastructure;
- production-scale multi-tenant architecture;
- payment integration;
- production identity provider;
- unnecessary AI/LLM integration;
- mobile native app.

Prefer a well-tested modular monolith over complexity.

---

## 3. Product language and safeguards

Use these labels consistently:
- **Flag:** a record matched a transparent analytical rule.
- **Indicator:** a signal that may merit human review.
- **Review:** a human assessment of a flagged record.
- **Reviewed:** a workflow state, not proof of compliance or wrongdoing.
- **Synthetic:** data generated for this prototype.

Never label a business, person or record as “fraudulent”, “evading tax”, “criminal” or “guilty”. Avoid presenting a numerical risk score as a probability of wrongdoing.

Display a persistent notice on dashboard and review screens:
> Educational prototype using synthetic data. Flags are illustrative indicators, not evidence of wrongdoing, tax advice or real compliance assessments.

---

## 4. Product experience

### 4.1 Navigation
Simple sidebar/navigation:
- Overview
- Transactions
- Review Queue
- Data Quality
- Reports
- Audit Log (admin or appropriately authorized role)
- Settings / About

Use clear responsive behavior. On small screens, collapse navigation to a drawer or compact menu.

### 4.2 Dashboard (Overview)
Show useful but not overwhelming KPI cards:
- total synthetic transactions;
- total transaction value (KES);
- number of flagged transactions;
- flag rate (% of records flagged; label clearly);
- open review items;
- records with data-quality issues.

Charts:
- transaction value over time;
- count of records by business sector;
- flags grouped by rule type;
- review statuses.

Dashboard filters:
- date range;
- sector;
- flag status.

Charts must derive from backend data, not hardcoded chart values. Show empty states and errors. Provide a brief description/tooltip for metric definitions. Use KES formatting and proper number formatting.

### 4.3 Transactions explorer
Table fields:
- synthetic transaction reference;
- synthetic business reference;
- sector;
- transaction date;
- amount (KES);
- declared amount (KES);
- payment channel (synthetic);
- flag status;
- review status.

Features:
- pagination on the server;
- sort by permitted fields;
- search by synthetic references;
- filters: date range, sector, amount range, flag status, review status, rule type;
- row detail view;
- visible indicator explanation;
- export current filtered result to CSV;
- never silently truncate data.

No unnecessary columns or dense UI. Table is usable on laptop and mobile; on narrow screens use responsive table behavior or detail cards.

### 4.4 Transaction detail
Show:
- transaction fields;
- generated record provenance (synthetic);
- flags and rule explanations;
- data quality messages;
- associated review history;
- review status;
- button/link to start or continue review.

### 4.5 Review queue
List flagged records awaiting human review, with:
- record reference;
- date;
- sector;
- amount;
- matched rule(s);
- severity (rule-defined severity, not culpability);
- review status;
- assigned reviewer if implemented.

Filters:
- rule type;
- status;
- severity;
- date;
- sector.

Review states:
- `OPEN`
- `IN_REVIEW`
- `RESOLVED`
- `DISMISSED`

Workflow:
1. Analyst opens a flag.
2. Analyst marks it `IN_REVIEW`.
3. Analyst may add notes.
4. Analyst records one of the outcomes:
   - `NEEDS_MORE_INFORMATION`
   - `EXPLANATION_RECORDED`
   - `DATA_ISSUE`
   - `NO_ACTION`
5. Analyst may resolve or dismiss the flag.
6. System records the reviewer, timestamp, transition, notes and outcome in audit history.

A reviewer must not be able to dismiss/resolution without a reason note. Admin can reopen a case with a reason. Do not delete review history.

### 4.6 Data Quality
Display checks and results:
- missing values in required fields;
- negative or zero transaction amounts where disallowed;
- invalid date values / dates outside configured synthetic dataset range;
- duplicate transaction identifiers;
- inconsistent declared and recorded values, where relevant;
- invalid sector or channel values;
- records with invalid relationships.

Show:
- number of records checked;
- number of records with issues;
- check name;
- severity;
- record reference;
- remediation hint.

Checks are deterministic. Explain what a check detects. Do not auto-correct records without recording the correction and preserving original data; MVP can report rather than auto-fix.

### 4.7 Reports
Allow CSV downloads for:
- filtered transaction records;
- flagged records;
- review outcomes;
- data-quality findings.

CSV exports:
- use server-side authorization and filters;
- export only synthetic data;
- safely escape CSV values to prevent spreadsheet formula injection (prefix or neutralize cells beginning with `=`, `+`, `-`, `@`, tabs or carriage returns as appropriate);
- include generation timestamp and applied filters in report metadata or a companion header;
- don't expose internal secrets, credentials or unnecessary user information.

MVP need not create PDF reports.

### 4.8 Audit log
Record meaningful actions:
- login/demo session events;
- review status transitions;
- note additions;
- case resolution/dismissal/reopening;
- dataset seed/reset;
- CSV export;
- admin role changes if implemented.

Audit entries include actor, action, target type/id, timestamp, and structured metadata sufficient for accountability. Do not store passwords, tokens or sensitive secret values. Audit log is append-only from normal application workflows; users cannot edit/delete entries through the UI. Access must be restricted.

### 4.9 About and limitations
Explain the prototype, synthetic-data methodology, analytical rules, limitations and non-affiliation. Provide project links, if configured.

---

## 5. Synthetic dataset

Create deterministic seed data using a fixed seed so test and demo data can be reproduced. Include an option for a fresh randomized dataset, but make tests deterministic.

### Entities
Generate fictional businesses with:
- synthetic business ID (e.g. `SB-000123`);
- business name such as `Demo Business 123` or neutral synthetic names;
- sector;
- county (Kenyan county names may be used as geographical labels);
- business size category (micro, small, medium);
- synthetic registration age in months;
- status (active/inactive synthetic state).

No real KRA PINs, national IDs, phone numbers, addresses or identifiable individuals. Do not generate IDs that could plausibly be mistaken for valid official identifiers. Use visibly synthetic IDs.

### Sectors (sample categories)
- Retail
- Hospitality
- Transport
- Construction
- Professional Services
- Agriculture
- Manufacturing
- Wholesale

### Transaction fields
- synthetic transaction ID;
- synthetic business ID;
- date/time;
- amount in KES;
- declared amount in KES (synthetic field, not an actual tax declaration);
- sector snapshot or sector reference;
- payment channel (Cash, Card, Mobile, Bank Transfer, Other — synthetic);
- transaction status;
- source batch ID;
- created timestamp.

Use appropriate integer or decimal precision for money. Never use floating point for persisted monetary values; use PostgreSQL `NUMERIC` / decimal and corresponding safe handling in Python.

### Dataset volume
For local/demo use, generate approximately:
- 200–500 synthetic businesses;
- 5,000–15,000 synthetic transactions over 6–12 months;
- a manageable proportion of rule flags, around 3–8%, seeded intentionally;
- a small but visible proportion of data-quality anomalies for the quality dashboard.

Keep seed/reset performance reasonable. Make the generator configurable.

### Synthetic generation
Use deterministic distributions that vary by sector and business size, but document that these distributions are invented. Use baseline behavior and intentionally seeded anomalies. No external source data.

---

## 6. Analytical rules

Use an explainable, deterministic, rule-based engine. A rule flags a record or business-level pattern for review; it does not establish misconduct. Every flag must contain rule ID, rule version, rule description, matched values, severity, explanation and creation timestamp.

Implement a small set of meaningful rules with configurable thresholds. Avoid pretending thresholds are tax law or official compliance rules.

### Rule R01 — Transaction/declaration mismatch
Flag transactions where recorded synthetic transaction amount and synthetic declared amount exceed a configurable relative or absolute difference threshold. Avoid divide-by-zero; handle missing values separately. Clearly define whether the flag is per transaction or aggregate.

Example demonstration rule (illustrative, not legal):
- flag if absolute difference exceeds both KES 10,000 and 20% of recorded amount.
Make these thresholds configurable and documented.

### Rule R02 — Unusual transaction amount
Compare a transaction amount to the synthetic business's historical pattern, using a minimum history requirement and a simple robust method such as median and MAD or percentile-based thresholds. Explain exactly what baseline is used. Do not compare businesses indiscriminately across sectors.

### Rule R03 — Sudden activity change
Flag a business whose recent transaction volume (e.g., rolling 30 days) substantially changes versus its previous period (e.g., prior 90 days), only if minimum transaction count and baseline are met. Document edge cases and use a configurable threshold.

### Rule R04 — Duplicate record
Flag exact duplicate records or repeated transaction IDs/identical key fields. Distinguish duplicate IDs (data integrity issue) from suspicious-looking repeated purchases. Never automatically imply wrongdoing.

### Rule R05 — Data quality
Generate flags for invalid or missing data separately from analytics flags.

### Rule engine design
- rules are pure functions where feasible;
- input and output schemas are explicit;
- rule execution is deterministic;
- thresholds are configuration, not hardcoded across modules;
- rule version is recorded;
- no automatic punitive actions;
- tests cover normal, boundary, missing-data and unusual cases;
- explanations must be generated from actual matched values, not vague templates.

Severity is based only on configured rule impact:
- Low
- Medium
- High

Severity is not a prediction of guilt or fraud.

---

## 7. Case/review data model

A flag can have one or more analytical rule results. Review workflow should be attached to a flag or case record, not mutate the transaction itself.

Possible entities:
- `users`
- `businesses`
- `transactions`
- `analysis_runs`
- `flags`
- `flag_rule_matches`
- `cases` (optional, or flags can act as cases if scope is kept simple)
- `review_events`
- `audit_logs`
- `dataset_batches`

Keep the model simple. Do not duplicate data unnecessarily. The agent should design and document the final schema before implementing. Use foreign keys, constraints and indexes where appropriate.

---

## 8. Technical architecture

### Preferred stack
- Frontend: React + TypeScript + Vite
- Styling: Tailwind CSS (or an equivalent simple consistent design system)
- Charts: Recharts
- Backend: Python + FastAPI
- Validation: Pydantic
- ORM: SQLAlchemy 2.x
- Migrations: Alembic
- Database: PostgreSQL
- Analytics: Pandas only where useful; pure Python for simpler rules
- Testing: Pytest + TestClient; Vitest + React Testing Library
- API documentation: OpenAPI generated by FastAPI
- Containerization: Docker and Docker Compose
- CI: GitHub Actions

Use current stable, mutually compatible versions and pin dependencies appropriately. Do not invent package APIs. Verify configuration and test after installation.

### Architectural style
Modular monolith with clear separation:
- frontend presentation and API client;
- backend API/routes;
- schemas;
- domain/services;
- rule engine;
- repositories/data access;
- database models/migrations;
- seed/generator utilities;
- tests.

Avoid giant route files, circular imports and excessive abstraction. Keep rule logic testable without database or web dependencies.

### Proposed backend modules (adapt as necessary)
- `app/main.py`
- `app/api/`
- `app/core/config.py`
- `app/core/security.py`
- `app/db/`
- `app/models/`
- `app/schemas/`
- `app/repositories/`
- `app/services/`
- `app/rules/`
- `app/utils/`
- `app/tests/`

### Proposed frontend modules (adapt as necessary)
- `src/app/` or route setup
- `src/components/`
- `src/features/dashboard/`
- `src/features/transactions/`
- `src/features/reviews/`
- `src/features/data-quality/`
- `src/features/reports/`
- `src/features/audit/`
- `src/lib/api/`
- `src/types/`
- `src/hooks/`
- `src/utils/`

---

## 9. API contract (initial proposal)

Use `/api/v1`. API must return consistent JSON, validation and error responses. Pagination is required for list endpoints.

Suggested endpoints:
- `GET /health` — service health (not disclose secrets).
- `GET /api/v1/dashboard/summary`
- `GET /api/v1/dashboard/trends`
- `GET /api/v1/transactions`
- `GET /api/v1/transactions/{id}`
- `GET /api/v1/flags`
- `GET /api/v1/flags/{id}`
- `GET /api/v1/review-queue`
- `POST /api/v1/flags/{id}/start-review`
- `POST /api/v1/flags/{id}/notes`
- `POST /api/v1/flags/{id}/resolve`
- `POST /api/v1/flags/{id}/dismiss`
- `POST /api/v1/flags/{id}/reopen` (authorized, reason required)
- `GET /api/v1/data-quality/summary`
- `GET /api/v1/data-quality/findings`
- `GET /api/v1/reports/transactions.csv`
- `GET /api/v1/reports/flags.csv`
- `GET /api/v1/reports/reviews.csv`
- `GET /api/v1/audit-log` (authorized)
- `POST /api/v1/admin/seed` (admin only; local/demo only, confirmation and audit)
- `POST /api/v1/admin/reset-demo-data` (admin only; local/demo only, confirmation and audit)

Add endpoints only when required by the UX. Define query parameter validation, pagination, permitted sort fields, filtering and error codes. Never expose ORM objects directly without schemas.

---

## 10. Authentication and authorization

MVP authentication should be functional but clearly labeled demo authentication. Do not use weak authentication patterns merely to simplify the project.

Preferred options:
- implement seeded demo accounts with hashed passwords and a short-lived access token; if refresh tokens are used, rotate and revoke them properly; or
- use a reputable authentication library/service only if integration is practical and documented.

Never store plaintext passwords. Use a strong password hashing algorithm such as Argon2id or bcrypt through a vetted library. Do not hardcode real secrets in source. Demo secrets must be documented as local-only and replaceable; environment variables are used for configuration. Provide a login flow and role checks on the server.

Roles:
- `analyst`: dashboard, transaction viewing, reviews and report export;
- `admin`: analyst permissions plus seed/reset, restricted audit access and administrative actions.

Enforce authorization server-side. Frontend route hiding is not security. Do not claim production-ready authentication. Add tests for unauthorized, forbidden and permitted actions. For demo deployment, protect seed/reset endpoints or disable them.

---

## 11. Security, privacy and reliability

### Security baseline
- environment-based secrets; `.env` ignored and `.env.example` safe;
- no secrets in Git, frontend bundles, logs, fixtures or screenshots;
- secure password hashing;
- server-side RBAC;
- SQLAlchemy parameterization and safe queries;
- strict input validation;
- CORS allowlist;
- secure error responses (no stack traces in production);
- rate-limit login and sensitive operations if practical;
- protect CSV exports from formula injection;
- audit sensitive operations;
- avoid collecting unnecessary personal data;
- dependencies and security checks in CI;
- do not store auth tokens in localStorage without explicitly evaluating risk; prefer safer session/token handling appropriate to deployment;
- validate file upload only if a file-upload feature is added (not required MVP).

### Reliability
- transactions for multi-step review operations;
- consistent state transitions;
- pagination and bounded queries;
- sensible database indexes;
- explicit time zone handling (store timestamps in UTC);
- graceful empty/error states;
- retry only where appropriate; no blind retry for non-idempotent operations;
- audit writes and case transitions should not silently fail;
- backup/restore instructions for local demo data;
- seed/reset must be idempotent or clearly destructive and protected;
- avoid background jobs unless necessary.

### Privacy
Data is synthetic only. No personal data or real taxpayer information. Do not request or accept real datasets. If user-provided real data appears, do not import it; advise using sanitized synthetic data. No external telemetry required. Document data retention and deletion for demo environment.

---

## 12. UX and design system

Aim for a clean, restrained, modern analytics interface. Professional, not flashy:
- light neutral background or a restrained dark theme, but ensure contrast;
- typography hierarchy and consistent spacing;
- accessible keyboard navigation;
- semantic labels and accessible charts/table summaries;
- loading skeletons where useful;
- clear empty states;
- helpful validation errors;
- confirmation for destructive actions;
- toast/inline success and failure feedback;
- no fake metrics;
- no charts that use hardcoded data once connected;
- responsive at desktop, tablet and mobile sizes;
- use a consistent icon set;
- avoid excessive gradients, glassmorphism, animations and badges.

Suggested overview layout:
1. top header: UshuruLens + synthetic-data badge + date filter;
2. KPI cards;
3. revenue trend and flag trend;
4. sector distribution;
5. recent flags table;
6. review workload.

Use the persistent synthetic-data disclaimer in a compact, visible manner.

---

## 13. Test strategy and required quality gates

### Backend unit tests
- each analytical rule;
- rule thresholds and boundary cases;
- missing values and zero denominators;
- deterministic data generation;
- data-quality checks;
- state transition validation;
- CSV formula-injection protection;
- formatting utilities.

### Backend integration tests
- login;
- RBAC;
- dashboard aggregate endpoints;
- transaction filtering, sorting and pagination;
- flag listing and details;
- start review;
- note creation;
- resolve/dismiss/reopen;
- audit log creation;
- data quality endpoints;
- CSV exports;
- seed/reset authorization and behavior;
- API validation and error handling.

### Frontend tests
- navigation and route guards;
- loading/error/empty states;
- filters and pagination;
- review workflow and validation;
- explanation display;
- export actions;
- dashboard rendering with realistic mocked API data;
- accessibility basics.

### End-to-end test (minimum)
A realistic flow:
1. login as analyst;
2. open dashboard;
3. filter flagged transactions;
4. open a flag;
5. start review;
6. add note;
7. resolve with outcome and reason;
8. verify status and history;
9. logout.

Use Playwright if practical. If time constraints make full browser E2E too difficult, include at least a documented manual test checklist and automated integration tests, but aim to include E2E.

### CI
GitHub Actions should run:
- backend formatting/lint checks;
- backend tests;
- frontend lint;
- frontend tests;
- frontend build;
- dependency/security scan where feasible.

Do not claim tests pass unless they actually ran and passed. CI must fail on errors.

### Acceptance criteria
- fresh clone can run using README instructions;
- Docker Compose starts backend and PostgreSQL reliably;
- migration and seed commands work;
- demo credentials are documented as local demo credentials and changeable;
- frontend connects to backend through configuration;
- all core screens work with persisted data;
- analytics are computed from real seed data;
- rules explain every flag;
- analyst can complete the review workflow;
- audit history is visible to authorized users;
- filters, pagination and exports work;
- tests cover critical behavior;
- CI passes;
- no secret committed;
- no unhandled critical errors in main workflows;
- limitations and non-affiliation are documented.

---

## 14. Data flow

### Analytics flow
1. Synthetic seed/generator creates businesses and transactions.
2. Data is persisted in PostgreSQL.
3. Data-quality checks run.
4. Analytical rules evaluate the configured dataset.
5. Analysis results and rule matches are stored with rule version and analysis run metadata.
6. Dashboard and review queue read persisted results.
7. Reviewer actions create review events and audit entries.

Make re-analysis behavior explicit. Do not duplicate flags every time analysis runs. Use idempotency or a clearly defined analysis-run strategy and unique constraints as appropriate. Preserve previous analysis history where practical, but keep MVP manageable.

### Review flow
1. Authorized reviewer opens flag.
2. Backend validates transition.
3. Backend persists transition, notes/outcome and audit event atomically.
4. UI refreshes status/history.
5. Reviewer can see who reviewed and when.

---

## 15. Architecture diagrams and documentation

Create `docs/` with:
- `architecture/system-architecture.md` — Mermaid diagram and explanation;
- `architecture/data-flow.md` — analytics and review flow;
- `architecture/database-erd.md` — ER diagram matching actual schema;
- `architecture/security-architecture.md` — trust boundaries, threat notes;
- `architecture/analysis-pipeline.md` — synthetic data → quality → rules → flags;
- `decisions/` — short ADRs for key decisions (monolith, rule-based analytics, synthetic data, auth approach);
- `API.md` — endpoint overview and example responses;
- `TESTING.md` — test strategy and commands;
- `LIMITATIONS.md` — explicit limitations;
- `DATA.md` — dataset schema and synthetic methodology;
- `RUNBOOK.md` — setup, seed, reset, migration, troubleshooting;
- screenshots in `docs/images/`.

Use Mermaid diagrams that render on GitHub. Keep diagrams consistent with implementation; update them when architecture changes.

---

## 16. Repository quality and README

README should include:
1. project name and concise positioning;
2. prominent synthetic-data/non-affiliation disclaimer;
3. screenshots or short demo GIF/video;
4. features;
5. architecture overview diagram;
6. stack;
7. local setup;
8. demo accounts;
9. testing commands;
10. example analytics/rule explanations;
11. documentation links;
12. security and limitations;
13. roadmap;
14. contact or project author links, if provided.

Use clear, concise writing. Avoid exaggerated claims, fake metrics, fake testimonials, fake coverage percentages or misleading affiliations.

Suggested project tagline:
> Explainable analytics and case-review workflows built on synthetic revenue data.

---

## 17. Implementation plan (agent must follow)

Work in phases. Keep a concise progress file such as `IMPLEMENTATION_STATUS.md` updated with completed items, decisions, commands run, test results and remaining tasks. Do not mark a phase complete unless verified.

### Phase 0 — inspect and plan
- inspect existing repository if one exists; don't overwrite useful files blindly;
- confirm available tooling and environment;
- identify existing conventions;
- write architecture and implementation plan;
- define schema and API contracts;
- identify risks;
- create a task checklist.
Proceed without asking routine questions. If the repository already has a framework or code, adapt this specification to it where reasonable and explain any material deviation.

### Phase 1 — foundation
- repository structure;
- Docker Compose;
- PostgreSQL;
- configuration and environment example;
- backend skeleton and health endpoint;
- frontend skeleton;
- migrations;
- basic CI;
- linting/formatting.

### Phase 2 — data and analytics
- synthetic dataset generator;
- database entities;
- data-quality checks;
- analytical rule engine;
- idempotent analysis execution and persistence;
- unit tests.

### Phase 3 — API and dashboard
- API schemas, routes and services;
- dashboard aggregation;
- dashboard UI;
- transaction explorer;
- filters, pagination and detail view;
- frontend tests.

### Phase 4 — review workflow
- review queue;
- review transitions;
- notes/outcomes;
- audit log;
- RBAC;
- integration tests.

### Phase 5 — reporting and polish
- CSV exports;
- formula-injection protection;
- responsive UX;
- empty/loading/error states;
- documentation;
- screenshots;
- E2E test or equivalent validated workflow.

### Phase 6 — hardening
- review dependency/security checks;
- test fresh-clone setup;
- migrations and seed/reset;
- inspect logs and error handling;
- run all tests and CI checks locally;
- verify demo deployment;
- audit for secrets and unintended data;
- finalize limitations and README.

The agent may split work into parallel tasks only if integration is controlled and tasks have clear interfaces. Prefer completing a working vertical slice early over building all backend pieces without a usable UI.

---

## 18. Agent behavior instructions

- Treat this document as the project specification.
- Do not stop to ask questions for routine decisions; choose reasonable defaults and record them.
- Ask only when a decision is genuinely blocked, has irreversible consequences, requires credentials, or changes the scope substantially.
- Do not fake test results, repository inspection, deployment, security review or API availability.
- Do not use real taxpayer data or connect to KRA systems.
- Do not make claims of official compliance or accuracy.
- Do not add features merely because they are trendy.
- Keep code readable and suitable for a student portfolio.
- Prioritize functional, reliable and testable behavior over visual novelty.
- Work phase by phase and run verification commands.
- Fix errors rather than hiding them or weakening tests.
- Update documentation to match implementation.
- Keep a concise record of architectural decisions and progress.
- Ensure the project is runnable and usable at every major milestone.
- If a tool, service or deployment credential is unavailable, use a local alternative and document the limitation rather than blocking unnecessarily.
- Use sample/demo credentials only and never commit real secrets.
- Finish by providing a summary of features implemented, commands to run, test results, demo credentials (if safe), limitations, and the most important next steps.

---

## 19. Definition of done

UshuruLens is considered done for the portfolio MVP when a reviewer can clone the repository, start it, log into a clearly labeled demo environment, inspect synthetic transactions, understand why analytical flags exist, review a flagged item, record a decision and note, see the audit history, filter and export data, read the diagrams and docs, and run the tests.

The application should be **simple enough to understand, functional enough to demonstrate, reliable enough to trust as a prototype, and honest enough to defend in an interview**.
