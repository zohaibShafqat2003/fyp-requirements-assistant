# Phase 5 — Core Agents MVP (MAF) Implementation Summary

Date: 2026-02-10

## Goal
Extend the MAF execution pipeline from Phase 4 (4 nodes) to a Phase 5 “Core Agents MVP” pipeline (8 nodes) by inserting deterministic core agent steps after RAG, then producing a composed artifact bundle (manifest + checksums + zip) while preserving the **Phase 3 notes semantics**.

## Scope (What Phase 5 Adds)
### Workflow
Phase 5 extends the workflow graph to the following 8-node chain:

1. `NodeA`
2. `NodeB`
3. `DDA_Prepare`
4. `RAG_Search`
5. `System_Analyze`
6. `Business_Analyze`
7. `Validate`
8. `Compose`

Key requirements preserved from earlier phases:
- Strict state schema (`RunState`) with `extra="forbid"`.
- Postgres checkpoints after each node for resumability.
- Tool tracing persisted to **Postgres + JSONL**, including hashes and latency.
- RAG retrieval uses a pinned manifest hash for auditability.
- Phase 3 notes invariant preserved end-to-end.

### Deterministic “Core Agents”
Phase 5 introduces deterministic agent modules that operate after RAG:

- **System Analyst** (`System_Analyze`)
  - Produces `state.context_pack` (a structured context pack derived from earlier state + RAG).

- **Business Analyst** (`Business_Analyze`)
  - Produces `state.stories` (deterministic story objects with stable IDs).
  - Applies clamps/limits to keep outputs deterministic and bounded.

- **Validator** (`Validate`)
  - Produces `state.quality_report` and `state.gap_report`.
  - Enforces schema rules and deterministic validation output.

### Composition (Bundle + Upload)
The final step **Compose** generates and records artifacts:

- Canonical JSON and derived documents (e.g., stories JSON/MD, SRS, traceability CSV, API spec)
- `trace.jsonl`
- `manifest.json` + `checksums.txt`
- `bundle.zip`

Artifacts are uploaded via the configured storage adapter, and the run state records validated artifact references (e.g., `ArtifactRef` list).

## Implementation Notes
### Runner + Resume
The runner executes each node in order and supports resuming from checkpoints:

- Resume mapping was extended to include all new nodes through `Compose`.
- Each new node writes deterministic outputs into `RunState`.
- Compose output is validated into artifact references and stored on state.

### Tracing (Audit-grade)
Phase 5 preserves and extends trace behavior:

- Tool traces emit:
  - `args_sha256`, `result_sha256`
  - `latency_ms`
  - Node linkage (`node_id`) so tool invocations can be attributed to workflow steps
- Agent traces emit started/completed events and summarize deterministic agent outputs.
- Trace events are persisted in:
  1) the API trace endpoint
  2) Postgres (`trace_events`)
  3) disk JSONL (`data/traces/<run_id>.trace.jsonl`)

### Robustness Fixes Made During Phase 5
Two practical issues were encountered during local verification and addressed safely:

1) **Import-time dependency failures in tests**
   - Postgres driver missing in some unit-test environments
   - FAISS missing in some environments

   Fixes:
   - Guard DB session factory import so import-time doesn’t require Postgres; fail at runtime only if DB is actually used.
   - Make FAISS-dependent import lazy inside the RAG tool call.

2) **Compose-time schema mismatch**
   - Composer SRS quality section expected `avg_score_global` on `GlobalQualitySummary`, but the model did not provide it.

   Fix:
   - Composer SRS now computes an “Average Score” fallback derived from available fields and only prints optional counters when present.

## Code Locations (Where Changes Landed)
- Workflow graph: `apps/api/maf/workflow.py`
  - Adds the new node constants and the 8-node descriptor.

- Runner execution + resume: `apps/api/maf/runner.py`
  - Executes `System_Analyze`, `Business_Analyze`, `Validate`, `Compose`.
  - Extends resume mapping for all 8 nodes.
  - Adds safe/lazy import behavior for DB dependencies.

- Agents module exports: `apps/api/maf/agents/__init__.py`

- RAG tool lazy import: `apps/api/maf/tools/rag.py`

- Composer quality rendering compatibility fix: `apps/api/composer/srs.py`

- Tests updated for 8 nodes and determinism constraints:
  - `apps/api/tests/test_maf_phase3_hello_world.py`

- Smoke test updated for Phase 5 end-to-end verification:
  - `apps/api/scripts/maf_phase3_smoke.py`

## End-to-End Verification (What Was Proven)
A real local run using the MAF endpoint was executed and verified:

- The pipeline reached `Compose` successfully.
- Phase 3 notes semantics remained unchanged (final notes are still `[
  "hello",
  "hello world"
]`).
- Artifacts were generated and recorded (e.g., `artifacts count=15`).
- Trace persistence was verified in three places:
  1) API trace endpoint returned `event_count=12`
  2) Postgres query returned `trace_events: 12`
  3) JSONL trace file existed at `data/traces/<run_id>.trace.jsonl`

Example run ID used during verification:
- `8deb75f7-3f5b-42f2-a9d0-9aa82482079a`

## How To Re-Run Locally
### 1) Start the API (port 8000)
From `apps/api`:

```powershell
$env:USE_MAF = "1"
.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

### 2) Run the smoke script
From `apps/api`:

```powershell
.\.venv\Scripts\python.exe scripts\maf_phase3_smoke.py --base-url http://127.0.0.1:8000
```

### 3) Check trace events in Postgres (optional)
From `apps/api` (requires DB configured):

```powershell
.\.venv\Scripts\python.exe -c "from db.session import SessionLocal; from db import repo; run_id='<RUN_ID>'; db=SessionLocal(); ev=repo.get_trace_events(db, run_id); print('trace_events:', len(ev)); print('types_sample:', [e.type for e in ev[:12]]); print('node_ids_sample:', [e.node_id for e in ev[:12]]); db.close()"
```

### 4) Confirm JSONL trace exists
Look for:

- `data/traces/<RUN_ID>.trace.jsonl`

## Definition of Done (Phase 5)
Phase 5 is considered complete when:

- [x] Workflow graph is 8 nodes and hashed/auditable
- [x] Runner executes all nodes and supports resume through `Compose`
- [x] New agents produce deterministic outputs (`context_pack`, `stories`, `quality_report`, `gap_report`)
- [x] Compose generates artifacts, uploads bundle, and records artifact refs
- [x] Notes semantics unchanged from Phase 3
- [x] Trace events available via API + persisted in DB + mirrored to JSONL

