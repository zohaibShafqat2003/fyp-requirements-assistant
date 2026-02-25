# Phase B — AF Tools Migration (Implemented)

**Scope**: Introduces **AF tool wrappers** (thin, behavior-preserving) around existing deterministic tool logic, adds an explicit allowlist policy, emits **AF-prefixed trace events**, and adds an environment switch to route MAF runner tool calls through AF wrappers.

**Default behavior**: unchanged unless `AF_TOOLS_ENABLED=1`.

**Locked constraints (must remain true)**

- `workflow.py` remains the outer workflow authority.
- DB tables remain the source of truth.
- Bundle pipeline remains canonical (`manifest.json`, `checksums.txt`, `bundle.zip`).
- Naming: project orchestrator is **MAF**, Microsoft framework is **AF**.

---

## What changed (Phase B)

### 1) Extracted shared “core impl” from existing MAF tools

To avoid double-tracing (MAF tool traces + AF tool traces) while still reusing the exact same deterministic behavior, the underlying logic was extracted into helper functions that do **not** emit MAF tool traces:

- `maf.tools.dda._dda_prepare_impl(brief)`
- `maf.tools.rag._rag_search_impl(domain, query, k, pinned_manifest_hash)`
- `maf.tools.compose._compose_bundle_impl(db, session_id, run_id, node_id, state)`

MAF tools continue to call these helpers and still emit their existing `tool_trace` events.

### 2) Added AF tool wrappers with AF-prefixed tracing

Created `apps/api/af/tools/*` wrappers that:

- preserve the exact call signatures of the corresponding MAF tools
- enforce an allowlist policy
- emit only `af.*` trace events with stable SHA256 hashes

Wrappers:

- `af.tools.dda_tools.tool_dda_prepare(...)`
- `af.tools.rag_tools.tool_rag_search(...)`
- `af.tools.compose_tools.tool_compose_bundle(...)`

Additional (not wired into MAF runner yet, for future AF agents):

- `af.tools.validate_tools.tool_validate_quality(...)`

### 3) AF tool allowlist policy

Added a Phase B allowlist in `apps/api/af/tools/policies.py`.

- `assert_tool_allowed(tool_name)` raises if the tool name is not explicitly permitted.
- The allowlist is intentionally small and explicit.

### 4) AF tool tracing format (`af.tool_*`)

AF tool wrappers emit trace events via `apps/api/af/tools/_trace.py`:

- `type="af.tool_started"`
- `type="af.tool_completed"`
- `type="af.tool_failed"`

Each event includes stable hashes:

- `args_sha256 = sha256(canonical_json(tool_args))`
- `result_sha256 = sha256(canonical_json(tool_result))` (completed only)

### 5) Runtime switch: `AF_TOOLS_ENABLED`

Added `AF_TOOLS_ENABLED` to `apps/api/af/config.py` and wired it into the MAF runner.

When enabled:

- DDA / RAG / Compose tool calls from the MAF runner route through AF wrappers.

When disabled (default):

- Tool calls remain the existing MAF ones.

Implementation location:

- `apps/api/maf/runner.py` selects tool function references at runtime inside `run_with_maf()`.

---

## Verification

### Enable AF tool routing

Set env var:

- `AF_TOOLS_ENABLED=1`

### Run targeted Phase B tests

From repo root:

- `python -m pytest apps/api/tests/test_af_phase_b_tools.py -q`

These tests validate:

- parity between AF wrappers and MAF tools (using stubbed core impl)
- allowlist enforcement
- presence + correctness of `args_sha256` / `result_sha256` in `af.*` tool trace events

---

## Implementation locations

- AF tools: `apps/api/af/tools/`
- Shared core implementations: `apps/api/maf/tools/{dda.py,rag.py,compose.py}`
- Runner switch: `apps/api/maf/runner.py`
- Tests: `apps/api/tests/test_af_phase_b_tools.py`
