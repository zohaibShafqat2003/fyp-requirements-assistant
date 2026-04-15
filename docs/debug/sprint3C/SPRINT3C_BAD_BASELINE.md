# Sprint 3C Bad Baseline

## Run Snapshot
- Run ID: `61d68293-9516-4390-b01d-45c4d408c64c`
- Metadata null issue: fixed (`journey`/`persona` non-null in top hits).
- Remaining issue: dominant title family + journey collapse.

## Phase A Corpus Sample Baseline (Hospital)
- Source: `apps/api/rag/data/normalized/all.normalized.jsonl`
- Filter: `domain=hospital` and `journey=opd_consultation`
- First sample size: 30 rows
- Top family distribution:
  - `schedule outpatient consultation`: 24/30
  - `record patient record for opd consultation`: 3/30
  - `validate appointment for opd consultation`: 1/30
  - `schedule appointment for opd consultation`: 1/30
  - `automated lab result analysis & reporting`: 1/30

## Current Failure Signals
- Top-8 max title-family count per node:
  - `System_Analyze`: 7
  - `Business_Analyze`: 7
  - `UIUX_Design`: 7
  - `LeadDev_Plan`: 5
  - `Validate`: 6
- Top-8 unique title count remains low in several nodes.
- Overlap remains elevated on some node pairs.

## Canonical Example of Meaning Collapse
- Source title: `Medical Record Viewing to Reduce Errors`
- Observed dominant runtime family: `Schedule outpatient consultation`
- Result: source intent (record-access safety/compliance) is overshadowed by consultation template family.

## Additional Collapse Evidence
- `US-C2-2564`, `US-C2-2932`, `US-C2-2964`, `US-C2-3150`, `US-C2-2544`, `US-C2-2516`, `US-C2-2847`, `US-C2-2586`
  - raw titles are care/compliance/safety variants
  - normalized title collapses to `Schedule outpatient consultation`
  - raw journey `clinical-care` collapses to normalized `opd_consultation`
- `US-C2-3270` (RBAC for records) keeps title text but still maps to `opd_consultation`, indicating journey over-catch independent of title rewriting.

## Why This Baseline Matters
- Plumbing and metadata propagation are now healthy.
- Remaining failure is semantic collapse caused by aggressive normalization + weak family suppression.
