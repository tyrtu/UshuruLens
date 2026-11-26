# ADR-003 — Deterministic, explainable rule-based analytics

**Status:** accepted

## Context
The product must flag records for *human review* in a way an interviewer can scrutinise and a
non-technical reader can trust. The spec explicitly forbids ML models that claim to predict
tax evasion and forbids presenting a score as a probability of wrongdoing.

## Decision
Implement a **transparent, deterministic rule engine** (R01–R04) with:
- pure functions over plain records (no DB/web dependency, trivially unit-testable);
- a single documented threshold configuration object;
- a recorded `rule_version`;
- explanations generated from **actual matched values**;
- severity reflecting configured rule impact only.

## Consequences
- Every flag is fully explainable and reproducible from seed data + thresholds.
- No black boxes; no false claims of predictive accuracy.
- Thresholds are demo defaults, **not tax law**, and are labelled as such in the UI and docs.
