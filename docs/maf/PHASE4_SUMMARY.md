# Phase 4 — Additive Tools + Strict RunState (Complete)

**Date**: 2026-02-10  
**Status**: ✅ **COMPLETE**

---

## Objective

Extend the Phase 3 deterministic workflow into a Phase 4 **additive** workflow that runs real tools after `NodeB`, while keeping Phase 3 behavior stable:

- ✅ Notes semantics remain unchanged (`["hello", "hello world"]`)
- ✅ Workflow extends to: `NodeA → NodeB → DDA_Prepare → RAG_Search`
- ✅ Runtime uses strict `maf.state.contracts.RunState` (Pydantic, `extra="forbid"`)
- ✅ Tool calls are traced to **DB + JSONL** via `await orchestrator.trace.emit_trace(db=..., session_id=..., ...)`
- ✅ RAG index is **pinned**: `state.pins.rag_manifest_hash` is populated and replayable

**Exit Criteria**:
- ✅ `/maf/hello` returns the same notes output as Phase 3
- ✅ Checkpoints exist for 4 nodes with deterministic hashing
- ✅ Trace events include `tool_started`/`tool_completed` for both tools
- ✅ `state.domain_pack`, `state.agent_kit`, `state.rag_hits` populated
- ✅ `state.pins.rag_manifest_hash` always set to a 64-hex SHA-256
- ✅ Resume works from NodeB (runs only remaining 2 nodes)

---

## What Was Created / Updated

### 📁 File Structure

```
apps/api/maf/tools/
  __init__.py
  trace_bridge.py
  dda.py
  rag.py
```

### 💻 Code Changes

| File | Purpose | Status |
|------|---------|--------|
| `apps/api/maf/tools/trace_bridge.py` | Async trace bridge wrapping `emit_trace` | ✅ New |
| `apps/api/maf/tools/dda.py` | DDA tool wrapper calling `dda.factory.prepare_agentkit(BriefInput)` | ✅ New |
| `apps/api/maf/tools/rag.py` | RAG tool wrapper calling `rag.index.search_with_pinned_index(...)` | ✅ New |
| `apps/api/maf/workflow.py` | Workflow graph extended to 4 nodes; state switched to strict `RunState` | ✅ Updated |
| `apps/api/maf/runner.py` | Executes 4 nodes, persists checkpoints, supports resume, pins RAG manifest hash | ✅ Updated |
| `apps/api/maf/state/contracts.py` | `RunConfig` configured to avoid Pydantic protected namespace warning for `model_id` | ✅ Updated |

---

## Implementation Details

### 1) Tool Trace Bridge (DB + JSONL)

**File**: `apps/api/maf/tools/trace_bridge.py`

Key requirements implemented:
- `emit_trace(...)` is async and is always awaited
- `db` and `session_id` are required and are passed through
- tool metadata is stored in both:
  - `tool_calls=[...]` (DB column)
  - `data={...}` (mirrors essentials because trace endpoint returns `data_json`)

Events:
- `tool_started`
- `tool_completed` (includes `latency_ms`)
- `tool_failed`

### 2) DDA Tool Wrapper

**File**: `apps/api/maf/tools/dda.py`

Repo-correct behavior:
- Converts `brief: dict` → `BriefInput(**brief)`
- Calls `prepare_agentkit(brief_obj)` (sync function)
- Returns a JSON-friendly dict:
  - `domain_pack: dict`
  - `agent_kit: dict`
  - `counts.agents`

### 3) RAG Tool Wrapper (Pinned)

**File**: `apps/api/maf/tools/rag.py`

Repo-correct behavior:
- Uses `RagSearchFilters(domain=domain)`
- Calls `search_with_pinned_index(query, filters, k, pinned_manifest_hash)`
- Converts hit models → slim dict hits (`id`, `score`, `source`, `title`)
- Enforces a valid 64-hex manifest hash and returns:
  - `pins.rag_manifest_hash`
  - `hits` list

### 4) Strict RunState Runtime + Additive Nodes

**File**: `apps/api/maf/workflow.py`

- Replaced Phase 3 dataclass state with strict `maf.state.contracts.RunState`
- Kept `node_a` / `node_b` semantics identical (notes only)
- Added new node ids:
  - `DDA_PREPARE = "DDA_Prepare"`
  - `RAG_SEARCH = "RAG_Search"`
- Updated workflow descriptor version to 4

### 5) Runner Execution + Resume (4 nodes)

**File**: `apps/api/maf/runner.py`

Behavior:
- Fresh run executes: `NodeA`, `NodeB`, `DDA_Prepare`, `RAG_Search`
- Resume logic:
  - latest `NodeA` → start from `NodeB`
  - latest `NodeB` → start from `DDA_Prepare`
  - latest `DDA_Prepare` → start from `RAG_Search`
  - latest `RAG_Search` → stop

State updates are strictly constrained:
- NodeA/NodeB: update `notes` only
- DDA_Prepare: updates `domain_pack`, `agent_kit`
- RAG_Search:
  - sets `rag_hits: RagHits`
  - sets `pins.rag_manifest_hash`

---

## Tests & Verification

### ✅ Pytest

Updated and added tests to match the 4-node flow and tool tracing:

- `apps/api/tests/test_maf_phase3_hello_world.py`
  - Now expects final checkpoint node `RAG_Search`
  - Expects 4 checkpoints in order
  - Stubs tools for determinism

- `apps/api/tests/test_maf_hello_endpoint.py`
  - Still asserts notes unchanged
  - Updates expected `latest_checkpoint_node_id`

- `apps/api/tests/test_maf_flag_switch.py`
  - Now expects 4 step events
  - Stubs tools to keep it trace-focused

- `apps/api/tests/test_maf_tool_trace_bridge.py`
  - Verifies tool bridge emits started/completed and includes both `tool_calls` and mirrored `data`

Run:

```powershell
cd apps/api
.\.venv\Scripts\python.exe -m pytest -q
```

Expected: ✅ all tests pass.

### ✅ Smoke Script

**File**: `apps/api/scripts/maf_phase3_smoke.py` (kept name for continuity)

- Calls `POST /maf/hello`
- Queries Postgres checkpoints for the run
- Validates checkpoint chain is exactly 4 nodes
- Loads final `state_json` from DB and validates:
  - `domain_pack` present
  - `agent_kit` present
  - `rag_hits` present
  - `pins.rag_manifest_hash` set

Run (with server on 8000):

```powershell
cd apps/api
$env:USE_MAF="1"
.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000

# In another terminal:
.\.venv\Scripts\python.exe scripts\maf_phase3_smoke.py --base-url http://127.0.0.1:8000
```

---

## Notes / Constraints

- `/maf/hello` response shape remains minimal and unchanged (still returns ids + `final_notes`).
  - Phase 4 state fields are validated via DB checkpoints (and fully present in `RunState`).

---

## Phase 4 “Done” Checklist

- ✅ `/maf/hello` returns notes unchanged
- ✅ checkpoints exist for `NodeA`, `NodeB`, `DDA_Prepare`, `RAG_Search`
- ✅ trace_events contain `tool_started` and `tool_completed` for both tools
- ✅ `state.pins.rag_manifest_hash` populated and 64-hex
- ✅ resume works from NodeB (runs only remaining two nodes)
