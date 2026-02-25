# Phase D — Replace One Agent With AF Agent (Safe Pilot)

**Target node**: `System_Analyze`

**Goal**: Keep canonical RunState + artifacts identical while running AF inside a single node.

**Done =** canonical outputs and artifacts unchanged; only extra AF trace events appear.

---

## What changed

### 1) JSON-only instruction (pilot-safe)

In the shared AF runner, we now pass a JSON-only `instructions` string into `af.runtime.get_agent(...)`.

- File: [apps/api/af/agents/base.py](../../apps/api/af/agents/base.py)
- Default instructions: `Return JSON only. Do not include markdown, code fences, comments, or extra text.`

This does not change determinism, but makes provider-backed runs less likely to include non-JSON text.

### 2) SystemAnalyst AF wrapper: schema validation + deterministic retries

- File: [apps/api/af/agents/system_analyst.py](../../apps/api/af/agents/system_analyst.py)

Added Phase D contract behavior:

- Enforces the **existing schema** via `ContextPackMaf` (unchanged output contract).
- Implements deterministic retry-on-parse/validation-fail:
  - Max attempts: 3 (initial + 2 retries)
  - Repair prompt is deterministic and contains only schema + error.
- Tool allowlist applied for this agent: **RAG only** (`tool_rag_search`).

New trace events:

- `af.schema_valid`
- `af.schema_invalid`
- `af.retry_attempted`
- `af.retry_exhausted`

### 3) System_Analyze node wiring: shadow compare + active fail-hard

- File: [apps/api/maf/runner.py](../../apps/api/maf/runner.py)

Behavior:

- `AF_AGENTS_MODE=native`: unchanged
- `AF_AGENTS_MODE=shadow`:
  - runs native + AF
  - canonical state remains native
  - emits `af.shadow_compare` with canonical SHA256 hashes and `equal` boolean
- `AF_AGENTS_MODE=active`:
  - runs AF and uses AF output as canonical **only for this node**
  - if AF schema validation fails after retries, the run fails (no silent fallback)

New trace event:

- `af.shadow_compare`

---

## Verification

### Phase 10 tests

Added Phase 10 tests:

- [apps/api/tests/phase10/test_phaseD_system_shadow_compare.py](../../apps/api/tests/phase10/test_phaseD_system_shadow_compare.py)
  - asserts canonical output unchanged in shadow
  - asserts `af.shadow_compare` exists and `equal == True`
  - asserts `af.schema_valid` exists

- [apps/api/tests/phase10/test_phaseD_system_schema_retry_exhausted.py](../../apps/api/tests/phase10/test_phaseD_system_schema_retry_exhausted.py)
  - injects invalid schema output
  - asserts `af.schema_invalid` and `af.retry_exhausted` traces
  - asserts the wrapper raises after retries

Run:

- `python -m pytest apps/api/tests/phase10 -q`
