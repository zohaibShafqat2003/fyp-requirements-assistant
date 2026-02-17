# Phase 7 — Implementation Audit (DB Truth: Threads + Checkpoints)

Date: 2026-02-10

This document maps the Phase 7 checklist in `docs/maf/PHASE7_IMPLEMENTATION.md` to the actual implementation in the repo.

## 0) Preconditions

- `run_id` used end-to-end: runner + checkpoints + threads use `run_id` as the primary correlation key.
- Canonical JSON + deterministic hashing: implemented via `maf/state/canonical.py` + `maf/state/checkpoints.py`.
- Trace emission exists and is used for routing (`guard_decision`) and step lifecycle events.

## 1) DB Design

### 1.1 `agent_messages` (threads)

- Table + indexes: created by Alembic migration `apps/api/alembic/versions/phase7a_db_truth_threads_and_checkpoints.py`.
- API used by code:
  - `maf/state/threads.py`: `append_message`, `load_thread`, `list_agents_for_run`

### 1.2 `run_checkpoints`

- Columns `idx` + `state_sha256` and indexes: added/backfilled by Alembic migration `apps/api/alembic/versions/phase7a_db_truth_threads_and_checkpoints.py`.
- Persistence API:
  - `maf/state/checkpoints.py`: `save_checkpoint`, `get_latest_checkpoint`, `load_state_from_checkpoint`

## 2) Migrations

- Migration exists: `apps/api/alembic/versions/phase7a_db_truth_threads_and_checkpoints.py`
- Apply with:

```bash
cd apps/api
alembic upgrade head
```

## 3) Checkpoints implementation

- Canonical JSON bytes: `maf/state/canonical.py` removes volatile fields and uses sorted keys.
- Checkpoint hashing: `maf/state/checkpoints.py: compute_state_sha256()`
- Idempotency rule: `save_checkpoint()` returns an existing row when `(run_id, node_id, state_hash)` already exists.

## 4) Threads implementation

- Monotonic per `(run_id, agent_name)`: `maf/state/threads.py: next_agent_idx()`
- Append + load ordered: `append_message()` + `load_thread()`.

## 5) Runner wiring (checkpoint per node)

- Deterministic node ordering: `maf/runner.py` uses `_next_step_after(...)` and `maf/workflow.py` provides canonical node ids.
- Checkpoint after each node: `maf/runner.py` calls `save_checkpoint(...)` after `emit_step_completed`.
- Minimal resume: `maf/runner.py` loads `get_latest_checkpoint()` and continues from next node.

### Failure behavior (Phase 7 requirement)

- On node exception:
  - Emits `step_failed` trace event (`maf/trace/emit.py`)
  - Emits `run_failed` run event (`maf/runner.py`)
  - Does not create a new checkpoint for the failing node

## 6) Resume behavior

- Minimal resume (required): implemented.
- Full resume / thread-to-agent rehydration (recommended): not implemented (threads are loaded for audit only).

## 7) Tests

- Threads append/load ordering: `apps/api/tests/test_maf_phase7_db_truth.py`
- Checkpoint idx + idempotency + latest: `apps/api/tests/test_maf_phase7_db_truth.py`
- Crash/resume behavior: `apps/api/tests/test_maf_phase7_db_truth.py`
- Failure audit: `apps/api/tests/test_maf_phase7_db_truth.py` asserts `step_failed` + `run_failed` and no new checkpoint on failure.

Run:

```bash
python -m pytest apps/api/tests/test_maf_phase7_db_truth.py -q
```

## 8) Phase 7 exit criteria status

- Tables exist + populated: yes.
- Checkpoint after every node: yes.
- Hard-stop mid-run and resume: yes.
- Replay possible from DB (state + deterministic steps): yes for “resume and continue”; full “replay-only compose from stored state” can be layered later.
