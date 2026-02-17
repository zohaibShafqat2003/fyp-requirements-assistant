# Phase 6 — Full Workflow Graph + Routing (MAF) Implementation Summary

Date: 2026-02-10

## Goal
Upgrade MAF from the Phase 5 fixed 8-step chain to a **deterministic workflow graph with routing**, introducing new deterministic “agent packs” and a **Validate ↔ Gap_Apply loop** that can iterate (with strict guards) before composing final artifacts.

Phase 6 preserves prior invariants:
- Strict `RunState` schema (`extra="forbid"`).
- Postgres checkpoints after each node for resumability.
- Trace events persisted to Postgres + JSONL.
- Deterministic hashing and stable ordering.
- Phase 3 notes semantics preserved end-to-end.

## Scope (What Phase 6 Adds)
### Workflow graph + routing
Phase 6 extends the workflow to include new nodes and a routing loop:

Prefix (always executed in order):
1. `NodeA`
2. `NodeB`
3. `DDA_Prepare`
4. `RAG_Search`
5. `System_Analyze`
6. `Business_Analyze`
7. `UIUX_Design`
8. `LeadDev_Plan`

Routing segment:
- `Validate` decides whether to:
  - go to `Compose`, or
  - go to `Gap_Apply`, then back to `Validate` (repeat until exit).

Terminal:
- `Compose`

The loop is deterministic and stateful, with guardrails to ensure it terminates and is resumable.

### New deterministic packs/agents
Phase 6 introduces deterministic outputs beyond Phase 5:

- **UI/UX Design Pack** (`UIUX_Design`)
  - Produces `state.uiux_pack` (structured UI/UX recommendations derived from stories + constraints).

- **Lead Dev Plan** (`LeadDev_Plan`)
  - Produces `state.dev_plan` (implementation plan structure derived deterministically from the current state).

- **Gap Patch** (`Gap_Apply`)
  - Produces `state.gap_patch` (the chosen patch actions) and updates state (e.g., stories/requirements) deterministically.

### Loop tracking + guard logic
Phase 6 adds loop bookkeeping and guard stops:

- Loop counters and history:
  - `state.iter_no`
  - `state.loop_history` (records decisions and quality metrics per iteration)

- Guard configuration (environment-driven):
  - `MAF_MAX_ITERS` — hard cap on `Gap_Apply` iterations.
  - `MAF_MIN_QUALITY_DELTA` — stagnation threshold (“poison pill” stop when improvements stall).
  - `MAF_STOP_ON_REGRESSION` — optional early stop if quality gets worse.

- Best-effort semantics:
  - If a guard triggers, the run proceeds to `Compose` with:
    - `state.best_effort = True`
    - a `state.run_warnings` entry describing why the loop exited.

### Observability: `guard_decision` trace events
Phase 6 adds explicit trace events describing the routing decision made at `Validate`:

- Event type: `guard_decision`
- Includes decision details (e.g., compose vs gap, guard triggers, and/or deltas) so routing is explainable from traces.

### Composer manifest provenance improvements
The composer manifest is enriched with `maf` metadata so produced bundles carry provenance about:
- loop iterations executed
- final routing decision
- quality score progression
- quality score semantics (scale + formula)
- best-effort outcome + warnings

## Implementation Notes
### Runner: deterministic state-machine execution + resume
Phase 6 runner behavior is intentionally different from Phase 5’s fixed list:
- Executes a deterministic “next step” state machine.
- Persists routing decisions so resume is deterministic.
- Maintains `quality_score` and `quality_score_prev` to evaluate guard conditions.

Quality score semantics (Phase 6):
- `quality_score` is stored and compared as **normalized 0–1**.
- Formula: `(avg_invest[0..6] + avg_iso[0..5]) / 11`.
- Backward compatibility: older checkpoints that stored the raw 0–11 sum are auto-normalized on resume.

Resume behavior:
- Checkpoint resume from `Validate` reuses the persisted routing decision (no re-decision drift).

### State contracts: strict schemas for new packs
`RunState` is extended with Phase 6 fields, and new typed models were added for:
- `UIUXPack`
- `DevPlan`
- `GapPatch`
- `LoopRecord`
- `RoutingState`

All remain strict (`extra="forbid"`) to preserve auditability and prevent silent schema drift.

## Code Locations (Where Changes Landed)
- State contracts / strict schemas:
  - `apps/api/maf/state/contracts.py`

- New deterministic agents:
  - `apps/api/maf/agents/uiux_agent.py`
  - `apps/api/maf/agents/leaddev_agent.py`
  - `apps/api/maf/agents/gap_agent.py`
  - Exports: `apps/api/maf/agents/__init__.py`

- Workflow graph (Phase 6 node/edge descriptor + version bump):
  - `apps/api/maf/workflow.py`

- Runner routing loop + guards + `guard_decision` tracing:
  - `apps/api/maf/runner.py`

- Composer manifest metadata (`maf` field) and population:
  - `apps/api/orchestrator/bundle_manifest.py`
  - `apps/api/maf/tools/compose.py`

- Tests updated/added for routing, guards, and resume determinism:
  - `apps/api/tests/test_maf_phase3_hello_world.py`

- Smoke/integration script updated to accept Validate↔Gap_Apply loops:
  - `apps/api/scripts/maf_phase3_smoke.py`

## End-to-End Verification (What Was Proven)
A real local Phase 6 run was executed and verified through the API + Postgres checkpoints:
- The run reached `Compose` successfully.
- The checkpoint chain matched the Phase 6 routing shape (including at least one `Validate → Gap_Apply → Validate` loop in the validated run).
- Phase 6 final state fields were present (`uiux_pack`, `dev_plan`, `routing`, `iter_no`, `loop_history`, `quality_score`, etc.).
- Notes semantics remained unchanged from Phase 3 (final notes are still `["hello", "hello world"]`).

Example run ID from verification:
- `1350b973-9fb5-4fe9-b853-efc03d1bed5a`

## How To Re-Run Locally
### 1) Start the API (port 8000)
From `apps/api`:

```powershell
$env:USE_MAF = "1"
# Optional: tune loop behavior
# $env:MAF_MAX_ITERS = "3"
# $env:MAF_MIN_QUALITY_DELTA = "0.01"
# $env:MAF_STOP_ON_REGRESSION = "1"

.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
```

### 2) Run the smoke script
From `apps/api`:

```powershell
.\.venv\Scripts\python.exe scripts\maf_phase3_smoke.py --base-url http://127.0.0.1:8000
```

The script validates:
- workflow shape (including the routing loop)
- Postgres checkpoints determinism constraints
- final `RunState` Phase 6 fields

## Definition of Done (Phase 6)
Phase 6 is considered complete when:

- [x] Workflow graph includes `UIUX_Design`, `LeadDev_Plan`, and `Gap_Apply`
- [x] `Validate` can route deterministically to `Compose` or loop via `Gap_Apply`
- [x] Loop guards prevent runaway iterations and set best-effort warnings when stopping early
- [x] `guard_decision` trace events are emitted and persisted
- [x] `RunState` includes strict schemas for all new Phase 6 packs and routing metadata
- [x] Composer bundle manifest includes `maf` metadata
- [x] Tests cover routing/guards and resume determinism
- [x] Integration smoke script validates Phase 6 end-to-end via API + DB
