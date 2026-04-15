# RAG Subsystem Guide

Last updated: 2026-04-14
Status: Source-of-truth guide for current implementation

## 1) What this component does

The RAG subsystem injects grounded context into workflow nodes while preserving replay determinism and provenance.

It covers:
- query construction per node
- retrieval policy per node
- pinned manifest hash continuity
- rollout/domain guard behavior
- state injection and reuse across steps/phases

## 2) Where it lives

MAF tool and provider/query logic:
- apps/api/maf/tools/rag.py
- apps/api/maf/providers/rag_provider.py
- apps/api/maf/providers/rag_query.py

RAG index and search backend:
- apps/api/rag/index.py
- apps/api/rag/models.py

AF wrapper tool:
- apps/api/af/tools/rag_tools.py

Runner integration:
- apps/api/maf/runner.py

## 3) Pipeline position

There are two RAG paths:
1. Explicit RAG_Search node step.
2. Automatic per-node injection for selected agent nodes (System_Analyze, Business_Analyze, UIUX_Design, LeadDev_Plan, Validate, Gap_Apply).

Both paths honor pinned manifest behavior.

## 4) Tool contract (explicit RAG_Search)

tool_rag_search input:
- domain: str
- query: str
- k: int
- pinned_manifest_hash: str | None

Output:
- hits: slim list of {id, score, source, title}
- pins.rag_manifest_hash: validated 64-char sha256
- counts.hits

Important validation:
- if manifest hash missing/invalid format, tool raises RuntimeError.

## 5) Provider-level injection contract

inject_rag in apps/api/maf/providers/rag_provider.py:
- takes current state and node id
- builds deterministic query
- executes search via injected rag_search_fn
- stores RagHits into state.rag_hits
- stores audit entries in state.rag_by_step

Mode behavior (MAF_RAG_MODE):
- disabled/off: no injection
- per_step: distinct key per node
- per_phase: grouped key for core phase nodes

Reuse behavior:
- if key already exists in rag_by_step, provider reuses stored hits for deterministic replay.

## 6) Query construction

build_query_for_step in apps/api/maf/providers/rag_query.py:
- combines stable subset of brief text + domain label + node-specific hint
- normalizes whitespace
- lowercases with normalize_query
- caps query length via MAF_RAG_QUERY_CAP

This avoids nondeterminism from volatile/generated fields.

## 7) Retrieval policy

Default node policy map includes node-specific:
- k
- min_score
- preferences

Policy can be overridden by:
- MAF_RAG_NODE_POLICY_JSON or MAF_RAG_NODE_POLICY

Base settings:
- MAF_RAG_K
- MAF_RAG_MIN_SCORE

Provider resolves final policy per node by merging defaults with override payload.

## 8) Rollout and domain guards

Provider checks rollout policy:
- MAF_RAG_ENFORCE_ROLLOUT
- MAF_RAG_ALLOWED_DOMAINS

If rollout enforcement blocks domain:
- raises RuntimeError (hard guard).

Unsupported-domain behavior:
- provider currently fails open for unsupported-domain search errors
- appends warning to state.run_warnings
- emits rag_search trace with skipped reason
- writes empty hits for that key

This is why some runs can continue with RAG_Search-like warnings instead of full pipeline failure.

## 9) State fields and persistence

RAG-relevant RunState fields:
- state.rag_hits (latest injected set)
- state.rag_by_step (audit map keyed by node/phase)
- state.pins.rag_manifest_hash

In explicit RAG_Search node, runner also maps tool hits to RagHitMaf objects and updates state.pins.

## 10) Traces and observability

Tool-level tracing:
- tool name: tool_rag_search
- input summary: domain, k, query length
- output summary: hit count, top ids, rag manifest hash

Provider-level tracing:
- rag_search events include mode, key, and skip/reuse context
- no raw document payloads emitted

Debug endpoints for inspection:
- GET /maf/debug/rag/{run_id}/{node_id}
- GET /maf/debug/state/{run_id}/{node_id}

## 11) AF path

When AF tools are enabled:
- runner dispatches to apps/api/af/tools/rag_tools.py

AF wrapper:
- checks allowlist
- calls same MAF core _rag_search_impl
- emits AF tool trace envelope

Like DDA, this keeps retrieval semantics centralized in one implementation.

## 12) Determinism and provenance

Determinism is preserved by:
- stable query builder
- normalized query text
- pinned manifest hash continuity
- reuse of existing rag_by_step entries
- sorted/stable slim hit shape

Provenance is preserved by:
- state pins
- trace events
- bundle artifacts including rag_hits and rag_by_step in compose stage

## 13) Common failure modes

1. Manifest hash invalid/missing
- Symptom: RuntimeError from _rag_search_impl.
- Fix: validate index load and ensure search returns hash.

2. Rollout guard block
- Symptom: RuntimeError mentioning allowed domains.
- Fix: update MAF_RAG_ALLOWED_DOMAINS or disable enforcement for test runs.

3. No hits on unsupported domains
- Symptom: warnings + empty hits + continued run.
- Fix: ensure domain has indexed corpus or adjust rollout/domain policy.

## 14) Useful files for debugging

- apps/api/maf/tools/rag.py
- apps/api/maf/providers/rag_provider.py
- apps/api/maf/providers/rag_query.py
- apps/api/rag/index.py
- apps/api/af/tools/rag_tools.py
- apps/api/maf/runner.py
- docs/debug/SPRINT1_NODE_REVIEW.generated.json
