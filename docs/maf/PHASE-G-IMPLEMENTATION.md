# Phase G — Verification Upgrades Implementation Report

**Date**: 2026-02-22  
**Branch**: `maf`  
**Test Result**: 57 passed, 3 skipped (live-server skips, expected)  
**Previous baseline**: 40 passed, 3 skipped (end of Phase F)

---

## Overview

Phase G adds **production-grade run provenance** to every bundle emitted by the MAF pipeline.  
Three guarantees are now enforced at emit time:

1. **G1 — Run provenance is complete and verified.** Every bundle's `manifest.json` must carry a `run_config` with all six fields populated. Construction fails fast (raises before any artifact is uploaded) if any field is missing or empty.

2. **G2 — Manifest ↔ checksums.txt consistency is enforced.** A strict symmetric-diff check runs immediately after checksums are built and before they are uploaded. Any mismatch (file in manifest but not in checksums, or vice versa) raises `RuntimeError` with a diagnostic message.

3. **G3 — Integration test verifies the new guarantees end-to-end.** The golden-run integration test now asserts all six `run_config` fields are present and that the manifest/checksums sets are identical.

---

## Files Changed

### `apps/api/maf/state/contracts.py`

**What changed**: Extended the existing `RunConfig` Pydantic model with two optional Phase G provenance fields, backwards-compatible with pre-G bundles.

```python
# Phase G provenance fields (optional for legacy compatibility)
agent_framework_version: str | None = Field(
    None,
    description="agent-framework package version (e.g. 1.0.0b260212)",
)
middleware_version: str | None = Field(
    None,
    description="16-char SHA-256 prefix of AF middleware source files",
)
```

Also removed a duplicate `RunConfig` class (Phase G stub) that had been added above the canonical definition — the canonical definition at line 254 is the single source of truth.

---

### `apps/api/maf/tools/compose.py`

**What changed**: Three additions to `_compose_bundle_impl`:

**1. Helper utilities (module-level)**

```python
def _get_env_with_fallback(*names: str) -> str | None:
    """Return first non-empty value from the given env var names."""
    ...

def _compute_middleware_version() -> str:
    """SHA-256 fingerprint (16-char prefix) of AF middleware source files."""
    # Hashes: af/middleware/quality_gate.py + af/middleware/__init__.py
    ...

def build_run_config() -> dict:
    """
    Build run_config dict from environment variables.

    Env var lookup order (first non-empty wins):
      provider     : AF_MODEL_PROVIDER  → MODEL_PROVIDER
      model_id     : AF_MODEL_ID        → GEMINI_MODEL_ID → OPENAI_MODEL_ID
      seed         : AF_SEED            → ORCHESTRATOR_SEED
      temperature  : AF_TEMPERATURE     → LLM_TEMPERATURE

    Raises RuntimeError if any required field cannot be resolved.
    """
    ...
```

**2. Fail-fast guard (G1.3)**

```python
run_config = build_run_config()
if not run_config:
    raise RuntimeError(
        "build_run_config() returned empty — cannot emit bundle without run provenance"
    )
```

**3. Consistency check (G2.3)**

```python
checksums_bytes = build_checksums_txt(uploaded)
assert_manifest_checksums_consistent(_manifest_dict, checksums_bytes.decode("utf-8"))
checksums_meta = _try_store(...)
```

---

### `apps/api/orchestrator/bundle_manifest.py`

**What changed**: Added `assert_manifest_checksums_consistent(manifest, checksums_txt)`.

```python
def assert_manifest_checksums_consistent(manifest: dict, checksums_txt: str) -> None:
    """
    Enforce three invariants:
      1. checksums.txt must NOT list itself.
      2. manifest['files'] must include 'checksums.txt' as a self_excluded placeholder.
      3. Symmetric diff of non-self-excluded manifest names vs checksums.txt names must be empty.

    manifest.json is excluded from the diff (meta file, cannot list itself in files[]).

    Raises RuntimeError with a descriptive message on any violation.
    """
```

---

### `apps/api/tests/phase10/test_golden_run_integration.py`

**What changed**: Extended `test_phase10_golden_run_integration_download_hashes_and_pinned_run_config` with Phase G assertions after the existing `seed`/`temperature` checks:

```python
# Phase G: agent_framework_version + middleware_version must be in run_config.
assert run_config.get("agent_framework_version"), "run_config.agent_framework_version is missing or empty"
assert run_config.get("middleware_version"), "run_config.middleware_version is missing or empty"

# Phase G G2.3: strict manifest.files[] vs checksums.txt consistency.
manifest_names_non_excluded = {
    f["name"] for f in manifest.get("files", [])
    if isinstance(f, dict) and f.get("name") and not f.get("self_excluded")
}
assert set(checksums.keys()) == manifest_names_non_excluded, (...)
assert "checksums.txt" not in checksums, "checksums.txt must not contain itself"
```

---

### `apps/api/tests/phase10/test_phaseG_run_config_manifest.py` *(new)*

**17 new unit tests** across three test classes:

| Class | Tests | Covers |
|---|---|---|
| `TestBuildRunConfig` | 6 | `build_run_config()` env fallback, AF prefix precedence, fail-fast, AF version non-empty, middleware version is 16-char hex |
| `TestRunConfigModel` | 5 | Pydantic validation — valid construction, Phase G fields optional, rejects invalid provider, rejects missing model_id, rejects negative temperature |
| `TestAssertManifestChecksumsConsistent` | 6 | Passes for consistent manifest, passes with multiple files, raises when checksums.txt lists itself, raises when self_excluded placeholder missing, raises on file in manifest but not checksums, raises on file in checksums but not manifest |

---

### `apps/api/.env`

**What added**: Phase G AF-specific env vars so `build_run_config()` resolves from the explicit AF namespace (takes precedence over generic fallbacks):

```
AF_MODEL_PROVIDER=gemini
AF_MODEL_ID=gemini-2.5-flash-lite
AF_SEED=42
AF_TEMPERATURE=0.0
```

---

## Environment Variable Fallback Chain

`build_run_config()` resolves each field from the first non-empty env var:

| Field | Primary | Fallback 1 | Fallback 2 |
|---|---|---|---|
| `provider` | `AF_MODEL_PROVIDER` | `MODEL_PROVIDER` | — |
| `model_id` | `AF_MODEL_ID` | `GEMINI_MODEL_ID` | `OPENAI_MODEL_ID` |
| `seed` | `AF_SEED` | `ORCHESTRATOR_SEED` | — |
| `temperature` | `AF_TEMPERATURE` | `LLM_TEMPERATURE` | — |
| `agent_framework_version` | `importlib.metadata.version("agent-framework")` | `"unknown"` | — |
| `middleware_version` | SHA-256 of `af/middleware/` source files (16-char prefix) | — | — |

---

## Test Count Delta

| Suite | Before Phase G | After Phase G |
|---|---|---|
| phase10/ | 40 passed, 3 skipped | 57 passed, 3 skipped |
| New tests added | — | +17 (test_phaseG_run_config_manifest.py) |

The 3 permanently-skipped tests require a live Supabase-connected server and are intentionally skipped in local dev.

---

## Design Decisions

**Why `manifest.json` is excluded from the consistency check**  
`checksums.txt` covers `manifest.json`'s hash (so you can verify manifest integrity independently), but `manifest.json` cannot list itself inside its own `files[]` array. The consistency check therefore discards `manifest.json` from the checksums side before computing the symmetric diff.

**Why `agent_framework_version` and `middleware_version` are optional in `RunConfig`**  
Pre-Phase-G bundles stored in the database do not have these fields. Making them optional preserves backwards compatibility when reading old manifests. `build_run_config()` always populates them for new runs.

**Why middleware fingerprint uses SHA-256 of source files rather than a package version**  
The AF middleware (`af/middleware/`) is project-local code — not a versioned PyPI package. A content hash proves the exact code used, which matters for audit and reproducibility.

---

## Post-Phase-G Fixes & Enhancements (2026-02-25)

> The following bugs were discovered and fixed during live Postman verification of the Phase F + G test protocol. Additionally, one new capability (AF message history cap) was implemented to prevent token-limit failures in production.

---

### Fix 1 — Replay / Resume `UniqueViolation` on Trace `idx=0`

**Symptom**: `POST /maf/replay/{run_id}` and `POST /maf/resume/{run_id}` both returned HTTP 500 with:
```
psycopg2.errors.UniqueViolation: duplicate key value violates unique constraint "uq_trace_run_idx"
DETAIL: Key (run_id, idx)=(d5c4..., 0) already exists.
```

**Root cause**: The in-memory `TRACE_IDX` dict in `orchestrator/store.py` resets to `{}` on every server restart. After a restart (e.g., switching `REPLAY_MODE`), `next_trace_idx(run_id)` returns `0` for an existing run — but `idx=0` already exists in Postgres from the original run.

**Fix — `apps/api/orchestrator/store.py`**  
Added `seed_trace_idx_from_db(run_id, db)`:
```python
def seed_trace_idx_from_db(run_id: str, db: Any) -> int:
    """Query MAX(idx) from trace_events for this run_id and seed TRACE_IDX to max+1."""
    row = db.execute(
        "SELECT COALESCE(MAX(idx), -1) AS max_idx FROM trace_events WHERE run_id = :run_id",
        {"run_id": run_id},
    ).mappings().first()
    next_idx = int(row["max_idx"]) + 1
    TRACE_IDX[run_id] = next_idx
    return next_idx
```

**Fix — `apps/api/routers/maf.py`**  
Called `seed_trace_idx_from_db(run_id, db)` at the top of both:
- `maf_replay_compose()` — before `tool_compose_bundle()`
- `maf_resume_run()` — before `run_with_maf()`

---

### Fix 2 — `/maf/hello` Discarded `run_id` on Simulated Crash

**Symptom**: With `CRASH_AFTER_NODE=Business_Analyze` set, `POST /maf/hello` returned a generic `{"ok": false, "error": {...}}` with no `run_id` in the body — making it impossible to call `/maf/resume` without querying the DB manually.

**Root cause**: The endpoint raised `HTTPException(500)` which went through FastAPI's generic error handler, discarding the locally-generated `run_id`.

**Fix — `apps/api/routers/maf.py`**  
Wrapped `run_with_maf()` in a `try/except RuntimeError` and returned a `JSONResponse(500)` that always includes `run_id` and `session_id`:
```python
except RuntimeError as exc:
    return JSONResponse(
        status_code=500,
        content={
            "ok": False,
            "run_id": run_id,
            "session_id": session_id,
            "error": str(exc),
        },
    )
```
Now `run_id` is always present in the response body, even on crash. The Postman post-request script `pm.environment.set("run_id_crash", body.run_id)` now works as specified.

---

### Fix 3 — `run_config.agent_framework_version` Was `"unknown"` in Manifest

**Symptom**: The manifest `run_config` field contained `"agent_framework_version": "unknown"` even though the top-level manifest field `agent_framework_version` correctly showed `"1.0.0b260130"`.

**Root cause**: `build_run_config()` in `compose.py` only tried one package distribution name:
```python
# BEFORE — fails if package is installed as "agent-framework-core"
try:
    af_ver = _pkg_version("agent-framework")
except Exception:
    af_ver = "unknown"
```
`bundle_manifest.py`'s `_agent_framework_version()` already iterated through multiple dist names (`"agent-framework"` → `"agent-framework-core"`), but `build_run_config()` did not.

**Fix — `apps/api/maf/tools/compose.py`**  
Replaced single-dist lookup with the same multi-dist loop:
```python
af_ver = "unknown"
for _dist in ("agent-framework", "agent-framework-core", "agent-framework-runtime"):
    try:
        _v = _pkg_version(_dist)
        if _v:
            af_ver = str(_v)
            break
    except Exception:
        continue
```
`run_config.agent_framework_version` now matches the top-level manifest field.

---

### Enhancement — AF Message History Hard Cap

**Motivation**: With multiple validation loop iterations, the `msgs` list passed to `agent.run()` can grow unboundedly across repeated calls within a run. This risks hitting Gemini's context-window token limit and inflating latency on long runs.

**Implementation — `apps/api/af/runtime.py`**  
Added `_cap_message_history()` above `run_agent()`:

| Pin priority | What is kept |
|---|---|
| **Highest** | All `system` messages (instructions + JSON contract) |
| **High** | Last `user` message (current brief) |
| **High** | Last `assistant` message (previous agent output) |
| **Medium** | Last `keep_tail` messages (recent context) |
| **Fill** | Most-recent remaining messages up to `max_messages` |

**Wired into `run_agent()`** immediately after `msgs_in = list(messages or [])`:
```python
max_hist  = int(os.getenv("AF_MAX_HISTORY_MESSAGES", "18"))
keep_tail = int(os.getenv("AF_HISTORY_KEEP_TAIL",    "8"))
msgs_in   = _cap_message_history(msgs_in, max_messages=max_hist, keep_tail=keep_tail)
if _orig_len != len(msgs_in):
    logger.info("AF history capped: before=%s after=%s ...", _orig_len, len(msgs_in))
```

Applies automatically to **all 6 AF agents** and any schema retry loops that call `run_agent()`.

**Env vars added to `.env`**:
```
AF_MAX_HISTORY_MESSAGES=18   # hard cap (reduce to 12 for heavy JSON prompts)
AF_HISTORY_KEEP_TAIL=8       # always keep last N messages as recent context
```

**Design guarantees**:
- ✅ Deterministic — same input → same truncation every time
- ✅ Never removes system messages or the latest brief
- ✅ Disabled when `AF_MAX_HISTORY_MESSAGES=0`
- ✅ No summarisation (avoids nondeterminism)

---

### Updated File Change Summary

| File | Change |
|---|---|
| `orchestrator/store.py` | Added `seed_trace_idx_from_db()` |
| `routers/maf.py` | Replay + resume call `seed_trace_idx_from_db()`; `/maf/hello` returns `run_id` on crash |
| `maf/tools/compose.py` | Multi-dist AF version lookup in `build_run_config()` |
| `af/runtime.py` | Added `_cap_message_history()` + wired into `run_agent()` |
| `apps/api/.env` | Added `AF_MAX_HISTORY_MESSAGES=18`, `AF_HISTORY_KEEP_TAIL=8` |

