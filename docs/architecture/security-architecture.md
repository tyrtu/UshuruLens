# Security architecture

> UshuruLens is an **educational prototype**. Its authentication is deliberately labelled
> *demo authentication* and must not be presented as production-ready identity management.
> All data is synthetic.

## Trust boundaries

```mermaid
flowchart LR
    subgraph Untrusted["Untrusted zone"]
        B["Browser (SPA)"]
        U["User input / query params"]
    end
    subgraph Trusted["Trusted server zone"]
        API["FastAPI process"]
        DB[("Database")]
    end
    B -->|"HTTPS + Bearer JWT"| API
    U --> API
    API -->|"parameterised SQL"| DB
```

- The **browser is untrusted**: all authorization is enforced server-side. Frontend route
  hiding is UX only, never security.
- The **API process** is the trust boundary: it validates and authorizes every request.
- The **database** is reached only through parameterised SQLAlchemy queries.

## Authentication

- Passwords hashed with **Argon2id** (`argon2-cffi`) — never stored or logged in plaintext.
- A short-lived (default 60 min) **JWT access token** signed with `HS256` using a secret from
  the environment (`USHURULENS_SECRET_KEY`). No refresh tokens in the MVP; the client simply
  re-authenticates on expiry.
- Login is **rate limited** (per-IP + per-username sliding window) to slow brute force.
- Failed logins do not reveal whether a username exists.
- The JWT subject is the user id; role is re-read from the database on every request so a
  role change takes effect immediately (no stale role in the token).

### Token storage trade-off (explicit evaluation)
The SPA stores the access token in **`sessionStorage`**, not `localStorage`:
- `sessionStorage` is cleared when the tab closes and is not shared across tabs, reducing the
  window for token theft via persisted XSS.
- The residual XSS risk of any browser-accessible token is documented in `docs/LIMITATIONS.md`.
- A production system should prefer HttpOnly, `SameSite` cookies with CSRF protection or a
  BFF pattern; that is out of scope for a single-origin demo deployment and is called out as a
  known limitation rather than hidden.

## Authorization (RBAC)

| Capability | analyst | admin |
| --- | :---: | :---: |
| Dashboard, transactions, flags, review queue | ✅ | ✅ |
| Start review / note / resolve / dismiss | ✅ | ✅ |
| CSV exports | ✅ | ✅ |
| Reopen a resolved/dismissed case | ❌ | ✅ |
| Audit log | ❌ | ✅ |
| Seed / reset demo data | ❌ | ✅ |

Enforced with a `require_role(...)` dependency on the server. Integration tests cover
permitted, forbidden (403) and unauthenticated (401) cases.

## Input validation

- Pydantic v2 schemas validate every request body and query parameter.
- Enum-like values validated against explicit allowlists.
- Pagination is bounded (`page_size ≤ 100`); sort fields are whitelisted to prevent
  injection/DoS through arbitrary ordering.
- Monetary values are `Decimal`, never float.

## Data protection

- **No personal data**: no real names, PINs, national IDs, phone numbers or addresses. All
  identifiers are visibly synthetic (`SB-`, `TX-`, `FLG-`).
- **No secrets in Git**: `.env` is git-ignored; only a safe `.env.example` is committed.
- Secrets never appear in responses, logs or error payloads.
- Error responses are generic in production (`USHURULENS_ENV=production`); stack traces are
  never returned to clients.
- CORS uses an explicit allowlist from configuration — no wildcard with credentials.

## CSV export safety

- Every cell passes through `neutralise_csv_cell()` which prefixes a leading
  `= + - @ TAB CR` with a single quote so spreadsheet software cannot execute it as a formula.
- Exports are server-side authorized and honour the same filters as the UI.
- Only synthetic columns are exported; no password hashes, tokens or user secrets.

## Auditing

- Login/logout, review transitions, notes, resolutions, reopenings, exports, seed/reset and
  role changes are written to `audit_logs` (append-only via app workflow).
- Audit rows store actor, action, target, timestamp and structured metadata — never
  passwords, tokens or secret values.
- Audit visibility is restricted to `admin`.

## Threat notes / accepted risks

| Threat | Status |
| --- | --- |
| XSS stealing a token from `sessionStorage` | Accepted for demo; documented limitation. Mitigated by React escaping and no `dangerouslySetInnerHTML`. |
| CSRF | Not applicable to Bearer-token APIs without cookies. |
| Brute-force login | Mitigated with rate limiting; demo accounts are documented and replaceable. |
| SQL injection | Mitigated with SQLAlchemy parameterisation + whitelisted sort fields. |
| CSV formula injection | Mitigated centrally. |
| Privilege escalation | Roles re-read from the DB per request; admin-only routes guarded. |
| Seed/reset abuse | Admin-only + explicit confirmation body + audited; documented as local/demo-only. |
