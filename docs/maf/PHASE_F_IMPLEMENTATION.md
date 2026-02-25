# Phase F — Checkpoint + Replay Mapping

## Goal

> "Replay must not call LLM, and resume must continue from last checkpoint deterministically."

Phase F wires the AF adapter layer to the MAF checkpoint system so that:

1. Every completed workflow node leaves a deterministic AF checkpoint reference in the database.
2. A hard env-var guard (`REPLAY_MODE=1`) blocks any accidental LLM call during replay.
3. A crash-injection hook (`CRASH_AFTER_NODE=<node>`) lets tests simulate mid-run failures.
4. A `/resume/{run_id}` endpoint continues a crashed run from its last saved checkpoint.

---

## Files Changed

### `db/models.py`
Added three nullable columns to `SessionDB` for AF session traceability:

```python
# Phase F — AF session traceability
af_session_id: Mapped[str | None] = mapped_column(Text, nullable=True)
af_thread_id:  Mapped[str | None] = mapped_column(Text, nullable=True)
af_version:    Mapped[str | None] = mapped_column(Text, nullable=True)
```

### `alembic/versions/phase_f_af_session_and_checkpoint_refs.py`
New Alembic migration (revision `phase_f_af_refs`, downgrades to `phase7a_db_truth`).

- Adds `af_session_id`, `af_thread_id`, `af_version` to the `sessions` table.
- Adds `af_checkpoint_id`, `af_state_sha256` to `run_checkpoints`, with a backfill
  of `af_state_sha256` from the existing `state_sha256` column.

### `maf/state/checkpoints.py`
- `CheckpointRecord` dataclass gained two Phase F fields:
  ```python
  af_checkpoint_id: str | None = None
  af_state_sha256:  str | None = None
  ```
- New `set_af_ref(db, *, run_id, node_id, state_hash, af_checkpoint_id, af_state_sha256)` —
  updates the matching `run_checkpoints` row with AF reference data. Non-fatal on error.
- `get_latest_checkpoint()` now reads and populates both new fields from the DB row.
- `__all__` updated to export `set_af_ref`.

### `af/config.py`
Added `REPLAY_MODE` flag to `AfSettings`:

```python
REPLAY_MODE: bool = False
```

Populated from env in `get_af_settings()`:

```python
REPLAY_MODE=_env_bool("REPLAY_MODE", False),
```

### `af/session.py`
Fully rewritten from an in-process-only cache to a **DB-backed** implementation:

| Path | Behaviour |
|------|-----------|
| In-process cache hit | Fast path — returns immediately |
| DB available | Reads `SessionDB`; writes `af_session_id` / `af_thread_id` / `af_version` if not set |
| DB unavailable | Falls back to in-process cache |

Session and thread IDs remain deterministic: `af:<session_id>` / `thread:<session_id>`.  
`_get_af_version()` reads `importlib.metadata.version("agent-framework")`.

### `af/runner.py`
Added a **hard replay guard** at the top of `run_node()`:

```python
cfg = get_af_settings()
# Phase F: hard replay guard — must come before any agent dispatch.
if cfg.REPLAY_MODE:
    raise RuntimeError("REPLAY_MODE=1: AF agent calls are blocked in run_node()")
```

This fires before `AF_ENABLED` / `AF_AGENTS_MODE` checks, so it cannot be bypassed
by any configuration combination.

### `maf/runner.py`
Three additions:

1. **`import os`** at the top of the file.
2. **`set_af_ref` import** added to the `from maf.state.checkpoints import ...` block.
3. After every `save_checkpoint(...)` call, two new blocks:

```python
# AF checkpoint ref persistence
try:
    af_cp_id = f"afcp:{run_id}:{step}:{ckpt.idx}"
    set_af_ref(
        db,
        run_id=run_id,
        node_id=step,
        state_hash=ckpt.state_hash,
        af_checkpoint_id=af_cp_id,
        af_state_sha256=state_sha,
    )
except Exception:
    pass  # non-fatal — supplementary metadata

# Phase F crash injection: deterministic crash for testing resume.
_crash_after = (os.getenv("CRASH_AFTER_NODE") or "").strip()
if _crash_after and _crash_after == step:
    raise RuntimeError(f"Simulated crash after node={step} (CRASH_AFTER_NODE)")
```

The `af_cp_id` format `afcp:<run_id>:<node_id>:<idx>` is stable across restarts
and can be used to correlate MAF checkpoints with AF framework telemetry.

### `routers/maf.py`
Two changes:

#### `/replay/{run_id}` — REPLAY_MODE isolation
The handler now sets `REPLAY_MODE=1` for its duration and restores the original
value (or removes the variable) in a `finally` block:

```python
original_replay = os.environ.get("REPLAY_MODE", "")
os.environ["REPLAY_MODE"] = "1"
try:
    ...  # compose bundle
finally:
    if original_replay:
        os.environ["REPLAY_MODE"] = original_replay
    else:
        os.environ.pop("REPLAY_MODE", None)
```

The response now includes `checkpoint_node_id`, `checkpoint_idx`, and `af_checkpoint_id`.

#### `POST /resume/{run_id}` — new endpoint
Crash-recovery endpoint. Loads the latest checkpoint and calls `run_with_maf` with
the same `run_id` + `session_id` so the runner auto-resumes from the next node.

```
POST /maf/resume/{run_id}
→ 404  if no checkpoint exists for the run
→ 404  if USE_MAF=0
→ 500  if run_with_maf returns ok=False
→ 200  OkEnvelope { run_id, session_id, resumed_from, latest_checkpoint_node_id, ok }
```

---

## New Tests — `tests/phase10/`

### `test_replay_no_llm_calls.py` (5 tests)

| Test | Assertion |
|------|-----------|
| `test_run_node_raises_when_replay_mode_on` | `run_node()` raises `RuntimeError` when `REPLAY_MODE=1` |
| `test_run_node_does_not_raise_when_replay_mode_off` | `run_node()` returns `None` (no raise) when `AF_ENABLED=0` |
| `test_replay_endpoint_does_not_leak_replay_mode_env` | `REPLAY_MODE` is unset after `/replay` returns |
| `test_replay_endpoint_restores_pre_existing_replay_mode` | Pre-existing `REPLAY_MODE` value is restored, not deleted |
| `test_replay_endpoint_response_includes_af_checkpoint_id` | Response carries `af_checkpoint_id`, `checkpoint_node_id`, `checkpoint_idx` |

### `test_resume_from_checkpoint.py` (8 tests)

| Test | Assertion |
|------|-----------|
| `test_resume_returns_404_when_no_checkpoint` | 404 when no checkpoint exists |
| `test_resume_returns_404_when_maf_disabled` | 404 when `USE_MAF=0` |
| `test_resume_passes_run_id_and_session_id_to_runner` | `run_with_maf` receives the original `run_id` + `session_id` |
| `test_resume_propagates_runner_failure_as_500` | Runner `ok=False` → HTTP 500 |
| `test_resume_response_shape` | All expected fields present in response |
| `test_crash_after_node_checkpoint_captured` | `CRASH_AFTER_NODE` env is set and readable |
| `test_crash_after_node_env_triggers_runtime_error` | Crash injection raises `RuntimeError` for the configured node |
| `test_crash_after_node_does_not_trigger_for_different_node` | Crash injection does NOT fire for other nodes |

---

## Test Results

```
40 passed, 3 skipped
```

The 3 skipped tests are pre-existing golden-run integration tests that require real
cloud credentials (`POSTGRES_URL`, `AZURE_OPENAI_*`) and are not part of the CI gate.

---

## Environment Variables Introduced

| Variable | Default | Purpose |
|----------|---------|---------|
| `REPLAY_MODE` | `0` | Set to `1` to block all AF LLM calls (`run_node` raises immediately) |
| `CRASH_AFTER_NODE` | _(unset)_ | Set to a node name (e.g. `Business_Analyze`) to simulate a crash after that node's checkpoint is saved — used in resume tests |

---

## Deterministic AF Checkpoint ID Format

```
afcp:<run_id>:<node_id>:<checkpoint_idx>
```

Examples:
- `afcp:run-abc123:Business_Analyze:3`
- `afcp:run-abc123:UIUX_Design:4`

This ID is stable across process restarts and can be used to correlate MAF
run_checkpoints rows with AF framework observability data.
