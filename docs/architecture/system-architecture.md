# System architecture

<p align="center">
  <img src="../../frontend/public/assets/graphics/dashboard-mockup.png" alt="" width="240" />
</p>

## Overview

UshuruLens is a **modular monolith**: one FastAPI backend, one React SPA, one relational
database. Modules are separated by responsibility (API, schemas, services, repositories,
rule engine, models) but deployed as a single unit. This keeps the prototype simple to run,
test and reason about while still demonstrating layered, testable design.

```mermaid
graph TB
    subgraph Client["Browser"]
        SPA["React + TypeScript SPA<br/>(Vite, Tailwind, Recharts)"]
    end

    subgraph Server["FastAPI application (modular monolith)"]
        API["app/api<br/>route handlers"]
        DEPS["app/core/deps<br/>auth, RBAC, sessions"]
        SVC["app/services<br/>domain logic"]
        RULES["app/rules<br/>pure rule engine"]
        REPO["app/repositories<br/>data access"]
        SCHEMA["app/schemas<br/>Pydantic models"]
        MODELS["app/models<br/>SQLAlchemy models"]
        GEN["app/services/seed_service<br/>synthetic generator"]
    end

    subgraph Data["Data layer"]
        PG[("PostgreSQL<br/>primary target")]
        SQLITE[("SQLite<br/>local dev / tests")]
    end

    CLI["app/cli.py<br/>seed / reset / analyse"]

    SPA -->|"JSON over HTTPS<br/>/api/v1 + Bearer token"| API
    API --> DEPS
    API --> SVC
    API --> SCHEMA
    SVC --> RULES
    SVC --> REPO
    REPO --> MODELS
    MODELS --> PG
    MODELS --> SQLITE
    GEN --> REPO
    CLI --> SVC
```

## Layers

| Layer | Location | Responsibility |
| --- | --- | --- |
| API | `backend/app/api/` | HTTP routing, request/response wiring, dependency injection. No business logic. |
| Schemas | `backend/app/schemas/` | Pydantic request/response models, validation, serialisation. ORM objects are never returned directly. |
| Domain / services | `backend/app/services/` | Transactions, dashboard aggregation, review workflow, reports, analysis orchestration, audit, seeding. |
| Rule engine | `backend/app/rules/` | Pure, deterministic, dependency-free rule functions + configuration. |
| Repositories | `backend/app/repositories/` | Query construction and persistence for each aggregate. |
| Models | `backend/app/models/` | SQLAlchemy 2.x declarative models. |
| Core | `backend/app/core/` | Config, security, dependencies, errors, logging, constants. |
| Utils | `backend/app/utils/` | Pagination, CSV safety, money/format helpers. |

## Technology choices

- **Backend**: Python 3.11, FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic.
- **Database**: PostgreSQL 16 (primary). SQLite is supported as an exact-precision local
  fallback — see `docs/decisions/ADR-002-database-sqlite-fallback.md`.
- **Frontend**: React 18 + TypeScript + Vite, Tailwind CSS, Recharts, React Router.
  Data fetching through a small typed API client backed by TanStack Query.
- **Testing**: Pytest + FastAPI `TestClient` (backend), Vitest + React Testing Library
  (frontend), Playwright where practical.

## Cross-cutting concerns

- **Auth**: demo JWT access tokens, Argon2id password hashing, server-side RBAC. See
  `docs/architecture/security-architecture.md`.
- **Auditability**: an append-only `audit_logs` table written inside the same transaction as
  the action it records.
- **Determinism**: the synthetic generator is seeded; the rule engine is pure and versioned.
- **Idempotency**: flags carry a stable `dedupe_key` so re-analysis updates rather than
  duplicates, and never resets human review state.

## Boundaries and constraints

- No external services, no KRA/iTax/eTIMS integration, no real data.
- No background workers: seeding, analysis and export run synchronously inside a request or
  the CLI.
- No microservices, message brokers or caches in the MVP.
