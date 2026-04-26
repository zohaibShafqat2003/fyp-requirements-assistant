# Sprint 5F.2 - Dynamic AF Journey Resolution

## Sprint Execution Status (Updated 2026-04-24)

- Dynamic BA journey catalog from `context_pack.core_journeys`: complete
- Rich capability labels and selected flows added to catalog scoring: complete
- Shared resolver module for AF BA and runner: complete
- Runner final clamp now uses dynamic catalog resolution: complete
- AF capability fallback stories now use canonical journey IDs: complete
- AF prompt now includes canonical journey catalog and capability-vs-journey rules: complete
- `ba_af_journey_resolution_debug` persisted in state/debug output: complete
- Ambiguous journey labels remain fatal instead of being guessed: complete

## Goal

Replace growing hard-coded AF journey alias lists with deterministic resolution based on the current run's canonical journey catalog and rich capabilities.

## Contract

- `journey` must always be one exact ID from `context_pack.core_journeys`.
- Capability/module labels belong in `capability_name`.
- Flow labels belong in `selected_flow_refs`.
- Runner remains the final source of truth for AF candidate selection.

## Verification

- `apps/api/tests/sprint5f`: 28 passed
- `apps/api/tests/sprint5e`: 11 passed
- `apps/api/tests/sprint5d`: 9 passed
- `apps/api/tests/sprint5c`: 13 passed
