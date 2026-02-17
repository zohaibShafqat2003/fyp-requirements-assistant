# Phase 3 — MAF “Hello World” Workflow (No LLM)

**Date**: 2026-02-10  
**Status**: ✅ **COMPLETE**

> Note: This document captures the **Phase 3 proof-of-life scope** (2-node deterministic workflow) as originally implemented. The repo later advanced to Phase 4 (additive nodes + strict RunState + tools). For the Phase 4 implementation, see `docs/maf/PHASE4_SUMMARY.md`.

---

## Phase 3 minimal requirements (deliverable)

This section is the **Phase 3 proof-of-life** scope only.

- Deterministic 2-node workflow: `NodeA → NodeB`
- Node outputs match the plan **exactly**:
  - NodeA appends: `"hello"`
  - NodeB appends: `"hello world"`
- Postgres checkpoints after each node
- Resume behavior from latest checkpoint
- Minimal trace events: `step_started` and `step_completed` (with `state_sha256`)
- Minimal endpoint: `POST /maf/hello` (behind `USE_MAF=1`)

## Goal (Phase 3 proof)

Prove that the backend can:

1. Run a deterministic workflow with **two nodes**: `NodeA → NodeB`.
2. Persist state checkpoints into Postgres after each node.
3. Resume correctly based on the latest checkpoint:
   - No checkpoint → run `NodeA`, then `NodeB`
   - Latest checkpoint is `NodeA` → run only `NodeB`
   - Latest checkpoint is `NodeB` → do nothing and complete
4. Emit minimal trace events during execution:
   - `step_started`
   - `step_completed` (includes `state_sha256`)

## What was implemented

### 1) Deterministic workflow and minimal state

File: `apps/api/maf/workflow.py`

- Defines constants:
  - `NODE_A = "NodeA"`
  - `NODE_B = "NodeB"`
- Defines minimal Phase 3 state:
  - `RunState(run_id: str, notes: List[str])`
- Implements deterministic node transitions:
  - `node_a(state)` appends `"hello"`
  - `node_b(state)` appends `"hello world"`
- Exposes `get_workflow_descriptor()` for graph hashing/audit.

### 2) Postgres checkpoint persistence

File: `apps/api/maf/state/checkpoints.py`

- Uses the existing DB table `run_checkpoints`.
- Core functions:
  - `save_checkpoint(db, run_id, session_id, node_id, state)`
  - `get_latest_checkpoint(db, run_id)`
  - `load_state_from_checkpoint(record)`
  - `compute_state_sha256(state)`

#### Deterministic hashing

- Hashing uses:
  - `maf.state.canonical.canonical_json_bytes()`
  - `maf.state.hashing.sha256_hex()`
- The resulting SHA-256 is stored as `state_hash` (and also emitted as `state_sha256` in trace events).

#### JSONB binding note (important)

Because `save_checkpoint()` uses a raw `text()` SQL query, it serializes the state to JSON text and does:

- `CAST(:state_json AS JSONB)`

This avoids psycopg2 errors like `can't adapt type 'dict'`.

#### Real Postgres constraints

When running against a real Postgres database (not mocked), these constraints matter:

- `run_checkpoints.id` is a NOT NULL primary key. `save_checkpoint()` inserts an explicit UUID `id`.
- `run_checkpoints.run_id` and `run_checkpoints.session_id` are foreign keys to `runs.id` and `sessions.id`.
  That means checkpoints can only be inserted after the parent `runs` + `sessions` rows exist.

How Phase 3 satisfies this:

- `apps/api/maf/state/checkpoints.py` generates a UUID `id` per checkpoint insert.
- `apps/api/maf/runner.py` ensures minimal `sessions` and `runs` rows exist before saving checkpoints.

### 3) Minimal step trace events

File: `apps/api/maf/trace/emit.py`

- Emits events via the existing SSE helper `orchestrator.store.emit_run_event()`.
- Functions:
  - `emit_step_started(session_id, run_id, step_name)`
  - `emit_step_completed(session_id, run_id, step_name, state_sha256, extra=None)`

Event payload keys:

- `ts`
- `run_id`
- `step_name`
- `state_sha256` (for `step_completed`)

### 4) Runner with resume logic

File: `apps/api/maf/runner.py`

- Entry point: `run_with_maf(run_id, session_id, brief, settings, db=None)`
- Behavior:
  1. Emits `runner_selected` + `run_started`.
  2. Loads latest checkpoint via `get_latest_checkpoint()`.
  3. Runs the remaining node(s) based on `latest.node_id`.
  4. After each node:
     - emits `step_started`
     - computes `state_sha256`
     - emits `step_completed`
     - persists checkpoint with `save_checkpoint()`
  5. Emits `run_completed` with `latest_checkpoint_node_id`.

Return object: `MafRunResult(ok, note, run_id, latest_checkpoint_node_id, final_state)`

### 5) API endpoint to run the Phase 3 workflow

File: `apps/api/routers/maf.py`

- Endpoint: `POST /maf/hello`
- If `USE_MAF=0`, returns `404`.
- Request body is optional.

Accepts:

```json
{
  "run_id": "optional",
  "session_id": "optional",
  "brief": {"any": "json"}
}
```

Returns (OkEnvelope):

```json
{
  "ok": true,
  "data": {
    "run_id": "...",
    "session_id": "...",
    "latest_checkpoint_node_id": "NodeB",
    "final_notes": ["hello", "hello world"]
  }
}
```

### 6) Feature-flag integration path

File: `apps/api/routers/crew.py`

- If `settings.USE_MAF` is enabled, the background run uses `maf.runner.run_with_maf(...)`.

> Phase 3 specifically implements the “Hello World workflow”. It does not replace the full pipeline logic.

## Database schema (checkpoints)

Alembic migration:

- `apps/api/alembic/versions/494c9713a428_add_run_checkpoints_table_for_maf_phase_.py`

It creates table `run_checkpoints`:

- `id` (PK)
- `run_id` (FK → `runs.id`, cascade delete)
- `session_id` (FK → `sessions.id`, cascade delete)
- `node_id`
- `state_hash`
- `state_json` (JSONB)
- `created_at` (default `now()`)

Indexes:

- `ix_checkpoints_run_id`
- `ix_checkpoints_run_id_node_id`
- `ix_checkpoints_session_id`
- `ix_checkpoints_state_hash`

## Tests added/updated

### Phase 3 tests (workflow + resume + determinism)

File: `apps/api/tests/test_maf_phase3_hello_world.py`

- `test_phase3_fresh_run_executes_node_a_then_b`
- `test_phase3_resume_from_node_a_runs_only_node_b`
- `test_phase3_deterministic_state_hash_for_final_checkpoint`

These tests mock checkpoint persistence (in-memory) to avoid depending on a real Postgres instance.

### Trace smoke test

File: `apps/api/tests/test_maf_flag_switch.py`

- Verifies runner emits `runner_selected`, `run_started`, step events, and `run_completed`.

## How to run

### Run only the Phase 3 test

From `apps/api/`:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_maf_phase3_hello_world.py -v -s
```

### Start the API (MAF enabled)

From `apps/api/`:

```powershell
cd apps/api
# Ensure USE_MAF=1 in apps/api/.env
.\.venv\Scripts\python.exe -m uvicorn main:app --reload
```

### Run the integration smoke script

File: `apps/api/scripts/maf_phase3_smoke.py`

Prereqs:
- API running locally (default: `http://127.0.0.1:8000`)
- API started with `USE_MAF=1`
- `DATABASE_URL` configured so `SessionLocal` connects to the same Postgres DB as the API
- Migrations applied (`run_checkpoints` exists)

Run:

```powershell
cd apps/api
.\.venv\Scripts\python.exe scripts/maf_phase3_smoke.py
```

## Known limitations (by design in Phase 3)

- This workflow is intentionally minimal (no LLM, no tools, no agent graph beyond 2 nodes).
- Unit tests mock persistence; real DB checkpointing requires correct `DATABASE_URL` and migrations.
