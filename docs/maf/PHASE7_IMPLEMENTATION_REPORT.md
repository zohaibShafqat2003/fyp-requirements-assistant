# Phase 7 — DB Truth (Threads + Checkpoints): Implementation Report

This document describes what is implemented in the codebase for **Phase 7** (DB as source of truth for audit/resume) and how to verify it.

> Note: The original Phase 7 implementation plan/spec is in `docs/maf/PHASE7_IMPLEMENTATION.md`.
> The checklist mapping is in `docs/maf/PHASE7_AUDIT.md`.

---

## Scope delivered

### Checkpoints (DB truth)
- Persist a checkpoint after each workflow node.
- Checkpoints are deterministic via `state_sha256` (SHA-256 of canonical JSON bytes).
- `idx` is monotonic per `run_id` and used for deterministic “latest checkpoint”.

### Threads (DB truth)
- Persist per-agent message threads into `agent_messages`.
- `idx` is monotonic per `(run_id, agent_name)` and used for deterministic ordering.
- Threads are loadable for audit and are loaded on resume (best-effort) to record “what we saw in DB” when resuming.

### Runner resume + failure auditing
- Resume starts from the latest checkpoint and continues to the next node.
- On resume, runner emits a `resumed_from_checkpoint` thread entry.
- On node exception, runner emits:
  - `step_failed` trace event
  - `run_failed` run event
  - (and it does **not** create a new checkpoint after the failing node)

### Audit endpoints (DB truth)
- `GET /maf/checkpoints/{run_id}`
- `GET /maf/threads/{run_id}`
- `GET /maf/threads/{run_id}/{agent_name}`

---

## Database schema (migration)

The Phase 7 migration creates/extends DB structures for:
- `agent_messages` (per-agent threads)
- `run_checkpoints` (per-run checkpoints)

Migration file (Alembic):
- `apps/api/alembic/versions/phase7a_db_truth_threads_and_checkpoints.py`

Key invariants:
- `run_checkpoints.idx` is monotonic per `run_id`
- `agent_messages.idx` is monotonic per `(run_id, agent_name)`

---

## Code map

### Checkpoints
- `apps/api/maf/state/checkpoints.py`
  - `compute_state_sha256(state)`
  - `save_checkpoint(db, run_id, session_id, node_id, state, idx=None)`
  - `get_latest_checkpoint(db, run_id)`
  - Handles Postgres vs non-Postgres (SQLite) behavior for `INSERT ... RETURNING`.

### Threads
- `apps/api/maf/state/threads.py`
  - `append_message(db, run_id, agent_name, role, ...)`
  - `load_thread(db, run_id, agent_name)`
  - `list_agents_for_run(db, run_id)`
  - Handles Postgres vs non-Postgres behavior for `INSERT ... RETURNING`.

### Runner
- `apps/api/maf/runner.py`
  - Loads latest checkpoint and resumes to next workflow node.
  - Loads threads on resume (best-effort) and logs `resumed_from_checkpoint`.
  - Emits failure events (`step_failed`, `run_failed`) when a node throws.

### Audit endpoints
- `apps/api/routers/maf.py`
  - `/maf/checkpoints/{run_id}`
  - `/maf/threads/{run_id}`
  - `/maf/threads/{run_id}/{agent_name}`

### Trace emission
- `apps/api/maf/trace/emit.py`
  - `emit_step_failed(...)` (trace event)

---

## Tests

Phase 7 focused tests:
- `apps/api/tests/test_maf_phase7_db_truth.py`
  - Checkpoint persistence and resume behavior
  - Thread audit endpoints
  - Failure auditing: `step_failed` + `run_failed` emitted, and checkpoint chain preserved

Full suite status (when run with `apps/api/.venv`):
- `pytest` is green in this environment.

---

## How to verify locally

### 1) Apply migrations
From `apps/api`:
```bash
.\.venv\Scripts\python.exe -m alembic upgrade head
```

### 2) Run the API
From repo root:
```bash
$env:USE_MAF="1"
.\apps\api\.venv\Scripts\python.exe -m uvicorn main:app --app-dir .\apps\api --host 127.0.0.1 --port 8000
```

### 3) Run the smoke script (Phase 6 + Phase 7 validation)
From `apps/api`:
```bash
.\.venv\Scripts\python.exe scripts\maf_phase3_smoke.py --base-url http://127.0.0.1:8000
```

The smoke script validates:
- DB checkpoint chain and final state invariants
- Phase 7 audit endpoints for checkpoints and for **all agent threads**

---

## Known limitations / explicitly out of scope

- “Full agent rehydration” from DB threads (reconstructing full in-memory chat state for every agent/tool) is not implemented as a strict requirement.
  - Current behavior loads threads on resume for audit and records what was loaded.

---

## Operational notes

- Two Python virtualenvs exist in this repo; backend tests and API run correctly using `apps/api/.venv`.
- Readiness endpoint uses SQLAlchemy and expects SQL to be wrapped with `sqlalchemy.text()` in SQLAlchemy 2.x.
