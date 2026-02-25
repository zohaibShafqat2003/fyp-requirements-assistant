# Phase 8 — RAG as Context Provider (Implementation)

## Goal
Phase 8 changes RAG from a standalone workflow node (`RAG_Search`) into a deterministic **context provider** that is injected by the runner before selected agent steps.

Key outcomes:
- Deterministic, audit-friendly RAG usage per step (or per phase).
- Manifest hash pinning for repeatability.
- RAG hits stored in run state for traceability.
- Compact trace emission for “RAG happened” without persisting full document text.

## High-level behavior
Instead of forcing a checkpoint sequence like:

`... → DDA_Prepare → RAG_Search → System_Analyze → ...`

Phase 8 defaults to:

`... → DDA_Prepare → System_Analyze → ...`

…and the runner injects RAG results into the agent calls **before**:
- `System_Analyze`
- `Business_Analyze`
- `UIUX_Design`
- `LeadDev_Plan`
- `Validate`
- `Gap_Apply`

The legacy `RAG_Search` checkpoint path remains available (primarily for compatibility), but is no longer the default.

## Configuration knobs
Phase 8 adds/uses the following settings (env-backed):

- `MAF_RAG_MODE`
  - `per_step` (default): query and store hits per node_id
  - `per_phase`: compute once and reuse across steps in the phase
  - `disabled` / `off` / `false` / `0`: skip Phase 8 injection; runner may fall back to legacy `RAG_Search` behavior depending on routing logic

- `MAF_RAG_K` (existing): number of hits to request
- `MAF_RAG_MIN_SCORE`: score threshold for filtering hits
- `MAF_RAG_QUERY_CAP`: max query length (characters) to keep the query deterministic and bounded

## Data model / state changes
Run state is extended to retain both the most recent injected hits and a step-indexed snapshot.

Location:
- `apps/api/maf/state/contracts.py`

Changes:
- `RunState.rag_hits`: the latest RAG hits used
- `RunState.rag_by_step`: `dict[str, RagHits]` keyed by `node_id` for audit/replay
- `RunState.pins.rag_manifest_hash`: pinned manifest hash (enforced)

### Manifest pinning rules
- If there is **no pinned hash** yet, the first successful RAG call pins `pins.rag_manifest_hash`.
- If there **is a pinned hash**, subsequent RAG calls must match it or the run errors (prevents silent index drift).

## Provider implementation
Phase 8 is implemented as a provider + query builder:

- `apps/api/maf/providers/rag_query.py`
  - Normalizes and bounds query construction deterministically.
  - Builds query text based on the run state and current step.

- `apps/api/maf/providers/rag_provider.py`
  - `inject_rag(...)`:
    - Chooses whether to run RAG based on `MAF_RAG_MODE`.
    - Calls the RAG search tool function.
    - Pins/validates `rag_manifest_hash`.
    - Stores hits into `state.rag_hits` and `state.rag_by_step[node_id]`.
    - Emits a compact `rag_search` trace event.

### Trace emission
RAG injection emits a `rag_search` trace event with a compact payload (hit IDs/scores and metadata), intentionally avoiding storage of raw document text.

To keep unit tests DB-independent, the provider supports an injectable trace emitter (so tests can patch tracing to a noop).

## Runner wiring
Location:
- `apps/api/maf/runner.py`

Behavior:
- Before executing the relevant agent step, the runner calls `inject_rag(...)`.
- The runner passes `rag_hits` and `rag_manifest_hash` through to agents.
- Default flow no longer requires a standalone `RAG_Search` checkpoint.

### Agent signature updates
The following agent entry points accept the new injected context:
- `apps/api/maf/agents/business_analyst.py`
- `apps/api/maf/agents/uiux_agent.py`
- `apps/api/maf/agents/leaddev_agent.py`
- `apps/api/maf/agents/validator.py`
- `apps/api/maf/agents/gap_agent.py`

They accept (optional) parameters:
- `rag_hits`
- `rag_manifest_hash`

## Determinism and resume semantics
- RAG queries are normalized and capped.
- Manifest hash pinning ensures that resume/replay uses the same index version.
- `rag_by_step` provides an audit trail showing which hits informed each node.

Note: Some unit tests that seed checkpoints without a `domain_pack` explicitly disable injection via `MAF_RAG_MODE=disabled` to avoid invoking real RAG.

## Tests and smoke coverage
- Unit tests: `apps/api/tests/test_maf_phase8_rag_provider.py`
  - Pin/store behavior, reuse semantics, mismatch detection

- Updated integration tests to accept new injected kwargs:
  - `apps/api/tests/test_maf_phase3_hello_world.py`
  - `apps/api/tests/test_maf_phase7_db_truth.py`
  - `apps/api/tests/test_maf_flag_switch.py`
  - `apps/api/tests/test_maf_hello_endpoint.py`

- Smoke script validated for Phase 8 default and legacy flows:
  - `apps/api/scripts/maf_phase3_smoke.py`

## Operational notes
- Ensure `USE_MAF=1` and `DATABASE_URL` are set when running the full pipeline against Postgres.
- If you see repeated “Loaded pinned index …” logs during a run: the runtime now caches pinned index loaders in-process (keyed by `pins.rag_manifest_hash`) so multi-step injection reuses the already-loaded FAISS/parquet artifacts. The cache resets on API restart.
- Supabase storage client creation normalizes `SUPABASE_URL` to include a trailing `/` to avoid noisy SDK warnings about the storage endpoint base URL.
- When running locally, start the API and then run the smoke script:

```powershell
cd apps/api
.\.venv\Scripts\python -m uvicorn main:app --reload --port 8000
.\.venv\Scripts\python scripts\maf_phase3_smoke.py
```
