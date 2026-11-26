# ADR-005 — Synthetic data generation methodology

**Status:** accepted

## Context
The application must never touch real taxpayer data or connect to KRA/iTax/eTIMS. It needs a
realistic-looking dataset that is unambiguously synthetic, reproducible for tests and demos,
and rich enough to exercise the analytics and review workflow.

## Decision
- Generate data from a **seeded PRNG** (`random.Random(seed)`) using a **fixed default seed**
  so tests and screenshots are reproducible; a fresh random dataset is available on demand.
- Invent **skewed, sector- and size-dependent distributions** (log-normal-ish amounts built
  from `random.gauss`/`random.lognormvariate`) and document that these distributions are
  fabricated.
- Deliberately **seed anomalies** (~4–6% of transactions) so rules fire at a realistic rate.
- Use **visibly synthetic identifiers**: `SB-000123`, `TX-00001234`, `FLG-000001`. Volumes:
  ~300 businesses and ~10,000 transactions over ~9 months.
- Inject a small proportion of **data-quality defects** (missing values, non-positive amounts,
  out-of-range dates, duplicate `external_ref`, gross declared/recorded mismatch, invalid
  categories, pre-registration transactions).

## Consequences
- Dataset is reproducible, safe, and clearly labelled synthetic everywhere in the UI.
- No external source data, no scraping, no real identifiers.
- Distribution realism is illustrative only and asserted nowhere as authoritative.
