# Sprint 5F.5 - Global Story Grammar + Flow Coverage Repair

## Sprint Execution Status (Updated 2026-04-25)

- Global/domain-aware flow phrase realization: complete
- AF role-language consistency repair: complete
- Flow-level coverage summary and deterministic completion: complete
- Unconditional generic-value cleanup retained: complete
- AF debug status extended (`flow_coverage_summary`, `story_grammar_summary`): complete
- Runner source selection logic: unchanged

## Goal

Improve AF BA story quality and required sub-flow completeness using deterministic post-processing, while keeping runner selection and AF/native comparison architecture unchanged.

## Implemented Behavior

- Story phrasing now uses `_realize_flow_phrase(flow, persona, journey, domain)` for:
  - capability fallback story generation
  - journey-shape repair paths
  - title/story text polish defaults
- Role-language alignment now repairs contradictions across:
  - `objective`
  - `ac`
  - `preconditions`
  - `postconditions`
  - role tags
- Flow coverage is measured from capability `selected_flows + custom_flows`, then repaired before final AF contract output.
- If story cap has room, AF adds deterministic repair stories.
- If cap is tight, AF merges missing flows into same-journey stories.
- Final AF output is re-scored so `specificity_score` and `genericity_flags` reflect repaired text.

## Verification

- `apps/api/tests/sprint5f`: 46 passed
- `apps/api/tests/sprint5e`: 11 passed
- `apps/api/tests/sprint5d`: 9 passed
- `apps/api/tests/sprint5c`: 13 passed
