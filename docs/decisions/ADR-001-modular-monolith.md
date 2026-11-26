# ADR-001 — Modular monolith

**Status:** accepted

## Context
UshuruLens demonstrates full-stack, database, analytics, workflow, security and testing
skills in a portfolio-sized prototype. Microservices, brokers and Kubernetes would add
operational surface with no benefit at this scale, and the spec explicitly places them out
of scope.

## Decision
Build a **modular monolith**: a single FastAPI application with clearly separated internal
modules (api / schemas / services / repositories / rules / models) plus one React SPA and one
relational database.

## Consequences
- Simple to run, test and reason about; one deployable backend unit.
- Module boundaries are conventions enforced by imports, not network calls.
- If scale ever demanded it, the service layer could be extracted per-domain.
