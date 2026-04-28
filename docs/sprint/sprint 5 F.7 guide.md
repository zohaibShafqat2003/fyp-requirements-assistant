# Sprint 5F.7 - Final BA Stabilization Layer

## Sprint Execution Status (Updated 2026-04-26)

- Full-field semantic repair across story/objective/AC/preconditions/postconditions/business value: complete
- Grammar hardening (`FLOW_REWRITE_MAP` + bad-pattern repair for `I want to perform` and `Execute:`): complete
- Capability anchoring switched from broad token matching to flow/journey-aware mapping: complete
- Patient Portal flow-to-journey overrides (`view appointments`, `view prescriptions`, `view lab reports`, `download invoices`, reminders): complete
- Duplicate collapse before final persist/selection: complete
- Stable required-flow priority tiers and critical-flow standalone guarantee: complete
- Priority-aware story cap trimming with deterministic ordering: complete
- Stable deterministic repair IDs (SHA-256 based): complete
- Runner propagation for extended AF summaries: complete
- Sprint5f/5e tests extended for semantic, grammar, duplicate, coverage, and propagation checks: complete

## Goal

Finalize Sprint 5 BA stabilization so AF outputs remain selected while eliminating role leakage, boilerplate phrasing, duplicate shells, and critical-flow churn across reruns.

## Implemented Scope

- Deterministic semantic and grammar post-processing after AF normalization.
- Pre-persist duplicate collapse and story-cap pressure trimming using quality-priority rules.
- Critical-flow standalone enforcement with coverage semantics:
  - `standalone_story`
  - `merged_reference`
  - `missing`
- Extended BA debug summaries for closure auditability:
  - `ba_af_duplicate_summary`
  - `ba_af_flow_stability_summary`
  - `ba_af_semantic_repair_summary`
  - plus propagated existing flow/grammar/polish summaries.

## Out of Scope (unchanged)

- AF/native source selection architecture
- Determinism policy
- Prompt architecture redesign
- Runner comparison strategy

## Verification

- `.venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5f` → 53 passed
- `.venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5e` → 12 passed
- `.venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5d` → 9 passed
- `.venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5c` → 13 passed
