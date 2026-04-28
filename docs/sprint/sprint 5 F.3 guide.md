# Sprint 5F.3 - Canonical AF Journey Source Enforcement

## Sprint Execution Status (Updated 2026-04-25)

- AF BA final journey contract gate: complete
- Dynamic weighted journey resolver scoring: complete
- Resolver candidate debug output: complete
- Ambiguous invalid journeys replaced inside AF output before runner selection: complete
- Capability fallback stories now require canonical `journey_id`: complete
- Runner remains final authority for AF candidate selection: unchanged

## Goal

Prevent AF Business Analyst output from leaking non-canonical journey IDs such as `appointments_management`, `consultation_management`, `diagnostics_management`, `emergency_management`, or ambiguous `patient_management`.

## Contract

- `journey` must be one exact ID from `context_pack.core_journeys`.
- Capability/module labels belong in `capability_name`.
- Flow labels belong in `selected_flow_refs`.
- Confident dynamic matches may be repaired.
- Low-confidence or ambiguous invalid labels are not guessed; AF replaces those stories with deterministic canonical-journey repair stories.
- Runner still performs the final clamp and fallback decision.

## Verification

- `apps/api/tests/sprint5f`: 31 passed
- `apps/api/tests/sprint5e`: 11 passed
- `apps/api/tests/sprint5d`: 9 passed
- `apps/api/tests/sprint5c`: 13 passed
