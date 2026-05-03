# Sprint 12.4 Implementation Plan

## Rich-Flow Journey Authority (Capability-Driven Journeys)

## Goal

When rich capabilities include selected/custom flows, make capability-derived journeys and flow-matrix journeys authoritative for BA generation and repair; keep default domain journeys as fallback-only behavior.

## Why

- Default hospital journeys can over-shape BA outputs into generic journey buckets.
- In rich flow briefs, flow-level intent should drive story generation and journey assignment.
- AF quality/selection degrades when prompts force default journey spread despite specialized capability groups.

## Implementation Scope

### 1) Rich flow mode detection (`runner.py`)

- Add `_is_rich_flow_mode(state)`:
  - true when any rich capability has `selected_flows` or `custom_flows`.

### 2) Capability-derived journey IDs (`runner.py`)

- Add `_slug_journey(value)` and `_rich_flow_journeys_from_capabilities(capabilities)`.
- Example:
  - `Advanced Triage and Trauma Flow` -> `advanced_triage_and_trauma_flow`.

### 3) Context journey override in BA step (`runner.py`)

- In `BUSINESS_ANALYZE` step:
  - if rich flow mode is true, replace `context_pack.core_journeys` with capability-derived journeys.
  - persist updated `context_pack` in state for BA execution.

### 4) Flow matrix rows include journey (`runner.py`)

- Update `_build_prompt_flow_matrix` rows with:
  - `journey = _slug_journey(capability_name)`.

### 5) Flow story generation uses matrix journey (`runner.py`)

- In `_story_for_flow`, use:
  - `journey = flow_meta["journey"]` when present; fallback to persona/flow inference only if missing.

### 6) Postprocess journey authority (`runner.py`)

- In `_postprocess_ba_candidate`, for single-flow stories:
  - force `story["journey"]` from flow-matrix row journey when available.

### 7) Prompt rule changes for rich flow mode (`business_analyst.py`)

- Replace unconditional “spread across all journeys” with conditional:
  - rich flow mode: use flow-assigned journeys; do not force default-domain journey spread.
  - fallback mode: keep existing spread-across-all rule.

## Tests

- Extend sprint12 grounding tests:
  - flow matrix includes capability-derived journey slug.
  - `_story_for_flow` uses matrix journey.
  - rich flow journey derivation helper returns expected unique slugs.

## Acceptance Criteria

- For rich flow prompts, BA journey distribution aligns to capability slugs (not default generic hospital buckets).
- Flow matrix contains `journey` per row.
- Postprocess preserves/repairs story journey from matrix for single-flow stories.
- Default journey behavior remains unchanged for non-rich prompts.
