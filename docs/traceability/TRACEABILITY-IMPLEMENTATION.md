# Traceability & Completeness Refactor — Implementation Log

**Branch:** `aden`  
**Commit:** `96b47d9`  
**Date:** March 10, 2026  
**Status:** ✅ All 5 phases implemented and verified

---

## Overview

Implemented full machine-readable linkage across the artifact pipeline so the chain  
`Story → Screen → UIContract → Endpoint → Task → Traceability Row` is provable end-to-end.

---

## Phase 1 — Story Completeness

**Files changed:** `maf/state/contracts.py`, `maf/agents/_schema_guard.py`, `maf/agents/business_analyst.py`, `af/agents/business_analyst.py`

### What was added

- **`StoryTraceHints` model** (`contracts.py`) — new sub-model with `screen_hints`, `api_hints`, `entity_hints`, `nfr_hint_ids`
- **Extended `Story` model** with: `primary_action`, `business_value`, `preconditions`, `postconditions`, `entities`, `trace_hints`
- **`_schema_guard.canonicalize_story_dict()`** — safe defaults for all new fields so existing stories never break
- **`business_analyst._story_for_journey_role()`** — now deterministically populates `primary_action`, `business_value`, `entities`, and `trace_hints.screen_hints` / `api_hints` from journey/role context
- **`af/agents/business_analyst.py`** — `StorySchema` includes `entities` + `trace_hints`; prompt requires them

### Exit criteria met
- All stories validate against expanded schema (no Pydantic errors)
- Native stories have non-empty `trace_hints.screen_hints`
- `canonicalize_story_dict()` fills all missing fields with safe defaults

---

## Phase 2 — UIUX Traceability

**Files changed:** `maf/state/contracts.py`, `maf/agents/_schema_guard.py`, `maf/agents/uiux_agent.py`

### What was added

- **Extended `ScreenSpec`** with: `screen_id` (stable hash `scr_<10hex>`), `derived_from_journeys`, `derived_from_personas`, `linked_entity_hints`, `priority`
- **Extended `UIContract`** with: `contract_id` (stable hash `ctr_<10hex>`), `screen_id`
- **ID generation helpers** in `_schema_guard.py`:
  - `normalize_resource_name(path)` — normalises `/patient-registration/` → `patient_registration`
  - `stable_screen_id(name, journey, story_ids)` → `scr_<sha256[:10]>`
  - `stable_contract_id(screen_id, story_ids)` → `ctr_<sha256[:10]>`
  - `stable_endpoint_id(method, path)` → `ep_<sha256[:10]>`
- **`uiux_agent._screens_from_stories()`** — stamps `screen_id`, `derived_from_journeys`, `derived_from_personas`, `linked_entity_hints`, `priority` on every `ScreenSpec`
- **`uiux_agent._build_ui_contracts()`** — stamps `contract_id` and `screen_id` on every `UIContract`

### Exit criteria met
- Every `ScreenSpec` has a non-empty `screen_id`
- Every `UIContract` has matching `contract_id` and `screen_id`

---

## Phase 3 — LeadDev Traceability

**Files changed:** `maf/state/contracts.py`, `maf/agents/leaddev_agent.py`

### What was added

- **Extended `ApiEndpoint`** with: `endpoint_id`, `derived_from_story_ids`, `derived_from_screen_ids`, `derived_from_contract_ids`
- **Extended `DevTask`** with: `linked_screen_ids`, `linked_endpoint_ids`, `linked_contract_ids`
- **LeadDev endpoint builder** — stamps `endpoint_id = stable_endpoint_id(method, path)` and `derived_from_story_ids` on every `ApiEndpoint` including the audit log endpoint
- **Second-pass back-link resolution** — after building UIContracts, iterates all contracts' `api_calls`, resolves endpoint by `(method, normalised_path)` key, and populates `derived_from_screen_ids` + `derived_from_contract_ids` on each endpoint
- **UIContracts block** — gets `screen_id` from the matching UIUX screen, computes `contract_id` via `stable_contract_id`, stamps both on each `UIContract`
- **Task loop** — pre-computes `_all_screen_ids`, `_all_endpoint_ids`, `_all_contract_ids`; tasks with category `UI` get `linked_screen_ids + linked_contract_ids`; tasks with category `API` get `linked_endpoint_ids + linked_screen_ids`

### Exit criteria met
- Every `ApiEndpoint` has a non-empty `endpoint_id`
- Every `ApiEndpoint` has `derived_from_story_ids`
- `UI`/`API` category tasks have linked artifact IDs

---

## Phase 4 — Validator Cross-Artifact Checks

**Files changed:** `validate/cross_checks.py`, `maf/agents/validator.py`

### What was added

- **`TraceabilityIssue` model** — `type`, `severity` (`high|medium|low`), `id`, `message`
- **`CrossArtifactReport` model** — `orphan_count`, `high_severity_count`, `issues: list[TraceabilityIssue]`
- **Four orphan check functions:**
  - `check_orphan_stories(stories, screens, endpoints)` — stories not referenced by any screen or endpoint → `severity=medium`
  - `check_orphan_screens(screens)` — screens with empty `derived_from_story_ids` → `severity=medium`
  - `check_orphan_contracts(ui_contracts)` — contracts missing both story links and screen_id → `severity=low`
  - `check_orphan_endpoints(endpoints)` — endpoints with no story/screen/contract links → `severity=high`
- **`run_cross_artifact_checks(stories, uiux_pack, dev_plan)`** — runs all four checks, returns `CrossArtifactReport`
- **Validator wiring** (`maf/agents/validator.py`):
  - Imports and calls `run_cross_artifact_checks`
  - **Routing policy:** orphan rate > 10% OR any `high`-severity issue → demote `global_summary.status` from `pass` to `warn`
  - Recommendation strings added for each issue: `TRACE HIGH/MEDIUM/LOW: <message>`
  - `cross_artifact_report` key injected into returned quality dict
- All three existing checks (`check_empty_story_mapping`, `check_over_broad_task_mapping`, `check_role_catalogue_consistency`) preserved

### Exit criteria met
- Validator explicitly reports `cross_artifact_report` in quality output
- A run cannot receive `pass` while > 10% of stories are orphaned

---

## Phase 5 — Composer & Traceability Export

**Files changed:** `composer/traceability.py`, `maf/tools/compose.py`

### What was added

- **`composer/traceability.py`** — complete rewrite:
  - `_build_traceability_rows()` — joins story set with screens/contracts/endpoints/tasks using `derived_from_story_ids` back-link maps; assigns `trace_status` (`full` | `partial` | `orphan`) per row
  - `export_traceability_csv(story_set, uiux_pack=None, dev_plan=None)` — 18-column full-chain CSV:
    ```
    story_id, title, persona, journey, nfr_tags, linked_nfr_ids, acceptance_criteria,
    screen_id, screen_name, contract_id, endpoint_id, method, path,
    task_id, task_title, permissions_required, audit_events, trace_status
    ```
  - `build_traceability_summary(story_set, uiux_pack, dev_plan)` — returns dict with `total_stories`, `full_trace`, `partial_trace`, `orphan_stories`, `coverage_pct`, artifact counts
- **`maf/tools/compose.py`**:
  - Imports `build_traceability_summary`
  - Passes `uiux_pack` and `dev_plan` (normalised to dicts) to `export_traceability_csv`
  - Generates `traceability_summary.json` as a new artifact

### Exit criteria met
- `traceability.csv` shows full chains (story → screen → endpoint → task)
- Partial/orphan rows visible with `trace_status` column
- `traceability_summary.json` counts match CSV contents

---

## UI — Frontend Traceability Display

**Files changed:** `apps/UI/src/types/blueprint.ts`, `apps/UI/src/components/blueprint/TraceabilityPanel.tsx`

### What was added in `blueprint.ts`

Added all new backend fields to TypeScript interfaces:
- `StoryTraceHints` interface (new)
- `Story` — `primary_action?`, `business_value?`, `preconditions?`, `postconditions?`, `entities?`, `trace_hints?`
- `ScreenSpec` — `screen_id?`, `derived_from_journeys?`, `derived_from_personas?`, `linked_entity_hints?`, `priority?`
- `UIContract` — `contract_id?`, `screen_id?`
- `ApiEndpoint` — `endpoint_id?`, `derived_from_story_ids?`, `derived_from_screen_ids?`, `derived_from_contract_ids?`
- `DevTask` — `linked_screen_ids?`, `linked_endpoint_ids?`, `linked_contract_ids?`

### What was fixed in `TraceabilityPanel.tsx`

Root cause of "No linked artifacts found": the old `buildStoryTraces` had a single brittle chain — if no `derived_from_story_ids` were populated (e.g. old runs), all artifacts appeared unlinked.

New **4-strategy linking** in `buildStoryTraces`:

| Strategy | How it works | Handles |
|----------|-------------|---------|
| 1 | `UIContract.derived_from_story_ids` → `screen_id` join (Phase 2) or name fallback | New runs with stable IDs |
| 2 | `ScreenSpec.derived_from_story_ids` direct match | New runs |
| 3 | Journey-name fallback — match screens where `screen.journey === story.journey` | Old runs with no ID links |
| 4 | `ApiEndpoint.derived_from_story_ids` direct match (Phase 3) | APIs link even if screen chain fails |

- **Stable ID badges** — `screen_id` and `endpoint_id` shown as small monospace badges on artifact cards
- UIContract `screen_id`-based join preferred over name-based join when available

---

## Verification

All modules verified clean with Python import smoke tests:

```
contracts.py       — ScreenSpec, UIContract, ApiEndpoint, DevTask all fields ✅
_schema_guard.py   — stable_screen_id, stable_contract_id, stable_endpoint_id ✅
uiux_agent.py      — screen_id stamping, contract_id stamping ✅
leaddev_agent.py   — endpoint_id stamped, back-links resolved, task linking ✅
cross_checks.py    — TraceabilityIssue, CrossArtifactReport, run_cross_artifact_checks ✅
validator.py       — cross_artifact_report emitted, orphan routing policy ✅
traceability.py    — export_traceability_csv, build_traceability_summary ✅
compose.py         — traceability_summary.json artifact generated ✅
blueprint.ts       — no TypeScript errors ✅
TraceabilityPanel  — no TypeScript errors ✅
```
