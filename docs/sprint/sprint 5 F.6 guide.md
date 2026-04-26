# Sprint 5F.6 - Global Story Semantic Repair + Required Flow Guarantees

## Sprint Execution Status (Updated 2026-04-26)

- Semantic-safe actor language repair: complete
- Actor/object placeholder repair (`Patient ID`, `patient data`, `patient harm`): complete
- Verb-leading flow phrase realization upgrade: complete
- Required flow catalog priorities (`critical`, `normal`, `supporting`): complete
- Coverage semantics tightened (`standalone_story`, `merged_reference`, `missing`): complete
- Final semantic polish pass after repair/enrichment: complete
- AF status debug additions (`standalone_coverage_ratio`, `coverage_by_flow`, `story_semantic_repair_summary`): complete
- Runner selection logic and thresholds: unchanged

## Goal

Fix remaining BA quality regressions globally by improving deterministic AF repair logic rather than adding prompt-specific patches.

## Implemented Behavior

- `_align_story_role_language` now rewrites only actor-position role phrases (for example `As a Nurse`, `Nurse can`, `Only Nurse role`, `Nurse is authenticated`) instead of replacing every persona token.
- `_repair_actor_object_placeholders` repairs known object corruption patterns while preserving domain objects such as `Patient ID`, `patient data`, and `patient harm`.
- `_realize_flow_phrase` now handles verb-leading flows cleanly (`view appointments`, `view lab reports`, `view prescriptions`, `cancel appointment`, `reschedule appointment`, `returning patient lookup`, `walk-in patient handling`) and avoids `perform view ...`.
- Required flow catalog now includes `priority` and favors critical standalone repair stories when capacity allows.
- Flow coverage now distinguishes:
  - `standalone_story`
  - `merged_reference`
  - `missing`
- AF status now reports deeper coverage and semantic repair diagnostics:
  - `flow_coverage_summary.standalone_coverage_ratio`
  - `flow_coverage_summary.coverage_by_flow`
  - `story_semantic_repair_summary`

## Verification

- `apps/api/tests/sprint5f`: 49 passed
- `apps/api/tests/sprint5e`: 11 passed
- `apps/api/tests/sprint5d`: 9 passed
- `apps/api/tests/sprint5c`: 13 passed
