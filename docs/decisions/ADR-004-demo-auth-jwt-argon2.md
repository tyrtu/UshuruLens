# ADR-004 — Demo authentication with JWT + Argon2id

**Status:** accepted

## Context
The MVP needs functional, non-weak authentication that is clearly labelled as demo. The spec
requires strong password hashing, no plaintext passwords, environment-based secrets and
server-side RBAC, while explicitly warning not to claim production readiness.

## Decision
- Seed **demo accounts** (`admin`, `analyst`) with passwords hashed using **Argon2id**.
- Issue short-lived **HS256 JWT access tokens** (default 60 min) signed with an
  environment-provided secret.
- Re-read the user (and role) from the database on every request so role changes take effect
  immediately and deactivated users are rejected.
- **No refresh tokens** in the MVP: the SPA re-authenticates on expiry.
- Rate-limit login attempts.
- Store the token in `sessionStorage` in the SPA (see `security-architecture.md` for the
  explicit risk evaluation), never in `localStorage`.

## Consequences
- Real hashing + real server-side authorization, honestly labelled as demo.
- Demo credentials are documented, obviously fake and changeable via environment.
- A future production build should move to an IdP / HttpOnly-cookie or BFF model — noted as a
  limitation, not hidden.
