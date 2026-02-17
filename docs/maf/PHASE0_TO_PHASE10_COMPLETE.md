# MAF Integration — Complete Phase 0 → Phase 10 Report

**Project**: AIMARES / fyp-requirements-assistant  
**Scope**: This document consolidates what was implemented for **MAF integration phases 0–10**, including design decisions, code locations, and verification evidence.

> If you need deeper detail for a single phase, each phase also has its own document in `docs/maf/` (linked throughout).

---

## Table of contents

1. Overview (what MAF is in this repo)
2. Cross-phase invariants (determinism + audit)
3. Phase-by-phase implementation (Phase 0 → Phase 10)
4. End-to-end viva demo flow (recommended)
5. Where to look in code (quick index)

---

## 1) Overview — what “MAF integration” means here

This repo already contains a full layered requirements-engineering system (L0–L6). The **MAF integration** is an additional execution mode that introduces:

- A **deterministic workflow runner** (`apps/api/maf/runner.py`) that executes a graph of steps.
- A strict, explicit **RunState** contract (Pydantic, `extra="forbid"`) that accumulates outputs.
- **Checkpointing** into Postgres after each step (`run_checkpoints`).
- **Audit-grade tracing** (SSE stream + DB + JSONL trace files).
- **Provenance pinning**: `rag_manifest_hash`, `workflow_version`, `prompts_version`, `rules_version`, plus `run_config`.
- A **tamper-evident export bundle** (`manifest.json` + `checksums.txt`).

MAF is toggled via the feature flag `USE_MAF=1` so the UI/API contracts remain stable.

**How the flag is used in code (important for viva)**
- Main “run a brief” path: `apps/api/routers/crew.py` calls `maf.runner.run_with_maf(...)` when `settings.USE_MAF` is true.
- Test/audit endpoints (only enabled when `USE_MAF=1`): `apps/api/routers/maf.py`.

---

## 2) Cross-phase invariants (the rules that stayed true)

These are the “non-negotiables” established early (Phase 0) and maintained through Phase 10:

### Identity and traceability
- `run_id` is the primary correlation key across DB tables, storage keys, trace events, and bundle manifests.
- Storage layout is deterministic: `exports/{run_id}/*`.

### Determinism policy
- Canonical JSON (sorted keys, compact separators, UTF-8) is used for all hashes.
- **Excluded-from-hashing** fields include timestamps and performance metrics.
- Lists that affect meaning must be deterministically ordered (e.g., stories by stable keys, trace events by `idx`).

### Audit
- Every run can be explained post-hoc using:
  - Checkpoints (state snapshots per node)
  - Trace events (step lifecycle, tool lifecycle, guard decisions)
  - Export bundle (manifest + checksums + zipped artifacts)

See:
- `docs/maf/PHASE0_RUNCONTEXT.md`
- `docs/maf/PHASE0_HASHING_RULES.md`
- `docs/maf/DECISIONS.md`

---

## 3) Phase-by-phase implementation

### Phase 0 — Foundations Freeze (contracts, hashing, prompts)

**Status**: Complete  
**Docs**: `docs/maf/PHASE0_SUMMARY.md`

**Goal**
- Lock immutable contracts and deterministic hashing rules before building the workflow engine.

**Key deliverables**
- RunContext spec (identity, pins, run config): `docs/maf/PHASE0_RUNCONTEXT.md`
- Hashing rules: `docs/maf/PHASE0_HASHING_RULES.md`
- Prompts versioning plan: `docs/maf/PHASE0_PROMPTS_PLAN.md`
- Decision log: `docs/maf/DECISIONS.md`
- Canonical state contracts + hashing utilities:
  - `apps/api/maf/state/contracts.py`
  - `apps/api/maf/state/hashing.py`

**Outcome / proof**
- Same logical content → same hash across runs (excluding timestamps/metrics).
- Prompts live in `apps/api/prompts/v1/` and produce a stable `prompts_version`.

#### Phase 0 (pre-Phase 1) — schema fixes

**Doc**: `docs/maf/PHASE0_SCHEMA_FIXES.md`

Fixed mismatches discovered before Phase 1:
- `TraceEvent.ts` added (optional; excluded from hashing).
- `Story.flow` changed to `list[str]` (breaking but aligns with system output).
- `compute_prompts_version()` made recursive.

---

### Phase 1 — Skeleton wiring behind `USE_MAF`

**Status**: Complete  
**Doc**: `docs/maf/PHASE1_SUMMARY.md`

**Goal**
- Add MAF as an optional execution path without changing UI/API contracts.

**Key deliverables**
- Feature flag settings: `apps/api/config.py`
- Runner entrypoint emitting run + step events: `apps/api/maf/runner.py`
- Feature-flag routing in the main pipeline route: `apps/api/routers/crew.py`
- Smoke test for the flag switch: `apps/api/tests/test_maf_flag_switch.py`

**Code-truth note**
- `apps/api/routers/crew.py` still contains comments describing a “Phase 1 empty skeleton”, but `run_with_maf(...)` is now the full Phase 6+ workflow runner.

**Outcome / proof**
- `USE_MAF=0` keeps old pipeline unchanged.
- `USE_MAF=1` executes MAF runner and emits the expected trace events.

---

### Phase 2 — Shared RunState + deterministic patching + checkpoint hashing

**Status**: Complete  
**Doc**: `docs/maf/PHASE2_SUMMARY.md`

**Goal**
- Make data flow explicit and replayable by introducing strict `RunState`, patch semantics, and canonical hashing.

**Key deliverables**
- `RunState` + `RunStatePatch` (strict schema): `apps/api/maf/state/contracts.py`
- Deterministic patch application: `apps/api/maf/state/patch.py`
- Canonical JSON for hashing: `apps/api/maf/state/canonical.py`
- State hashing helper for checkpoints: `apps/api/maf/state/hashing.py`
- Stateflow test: `apps/api/maf/state/_test_phase2_stateflow.py`

**Outcome / proof**
- Applying the same patch to the same state always yields the same new state.
- Checkpoint hashes are stable and insensitive to excluded fields.

**Code-truth note**
- The Phase 2 patch helper exists and is deterministic, but the current `run_with_maf(...)` implementation mostly updates state via `RunState.model_copy(update={...})` for each step.

---

### Phase 3 — “Hello World” workflow (2 nodes, DB checkpoints, resume)

**Status**: Complete  
**Doc**: `docs/maf/PHASE3_SUMMARY.md`

**Goal**
- Prove workflow execution, checkpoint persistence, and resume logic using a deterministic 2-node chain.

**Key deliverables**
- Workflow: `apps/api/maf/workflow.py` (NodeA → NodeB)
- Checkpoints: `apps/api/maf/state/checkpoints.py`
- Step trace helpers: `apps/api/maf/trace/emit.py`
- Runner resume logic: `apps/api/maf/runner.py`
- Endpoint: `POST /maf/hello` in `apps/api/routers/maf.py`
- Tests: `apps/api/tests/test_maf_phase3_hello_world.py`
- Smoke script: `apps/api/scripts/maf_phase3_smoke.py`

**Outcome / proof**
- Fresh run: NodeA appends `"hello"`, NodeB appends `"hello world"`.
- Resume runs only the remaining nodes based on the latest checkpoint.

---

### Phase 4 — Additive tools + strict RunState runtime + pinned RAG

**Status**: Complete  
**Doc**: `docs/maf/PHASE4_SUMMARY.md`

**Goal**
- Extend the workflow chain to include real tools after NodeB while preserving the Phase 3 notes invariant.

**Key deliverables**
- Tool trace bridge (DB + JSONL): `apps/api/maf/tools/trace_bridge.py`
- DDA tool wrapper: `apps/api/maf/tools/dda.py`
- RAG tool wrapper (pinned): `apps/api/maf/tools/rag.py`
- Workflow extended to 4 nodes: `apps/api/maf/workflow.py`
- Runner executes 4 nodes + resume mapping: `apps/api/maf/runner.py`

**Outcome / proof**
- `/maf/hello` still returns notes: `["hello", "hello world"]`.
- New state is populated (`domain_pack`, `agent_kit`, `rag_hits`).
- `pins.rag_manifest_hash` is set and replayable.

---

### Phase 5 — Core Agents MVP + composition/export bundle

**Status**: Complete  
**Doc**: `docs/maf/PHASE5_SUMMARY.md`

**Goal**
- Add deterministic core agent steps and produce a composed artifact bundle, while keeping strict state + checkpoints.

**Workflow shape (code truth: Phase 6 graph nodes already present in `maf/workflow.py`)**
- NodeA → NodeB → DDA_Prepare → RAG_Search → System_Analyze → Business_Analyze → UIUX_Design → LeadDev_Plan → Validate → (Gap_Apply loop) → Compose

**RAG node vs injected provider (important)**
- The workflow descriptor still includes `RAG_Search`, but the runner can skip it depending on `MAF_RAG_MODE`:
  - If `MAF_RAG_MODE` is disabled (`0|false|off|disabled`), runner executes the explicit `RAG_Search` tool node after `DDA_Prepare`.
  - Otherwise, runner jumps directly to `System_Analyze` and injects RAG hits before selected steps (see Phase 8).

**Key deliverables**
- Extended workflow + resume mapping: `apps/api/maf/workflow.py`, `apps/api/maf/runner.py`
- Deterministic agent outputs:
  - `context_pack` (System Analyst)
  - `stories` (Business Analyst, stable IDs)
  - `quality_report` + `gap_report` (Validator)
- Composer integration + artifact bundle generation:
  - `apps/api/maf/tools/compose.py`
  - Composer rendering compatibility fix: `apps/api/composer/srs.py`

**Outcome / proof**
- Artifacts are produced (manifest/checksums/zip + documents).
- Trace is persisted and mirrored to JSONL (`data/traces/<run_id>.trace.jsonl`).

---

### Phase 6 — Full workflow graph + routing loop + guardrails

**Status**: Complete  
**Doc**: `docs/maf/PHASE6_SUMMARY.md`

**Goal**
- Upgrade from a fixed chain to a deterministic **graph with routing**, including a Validate ↔ Gap_Apply loop.

**Workflow shape (high level)**
- Prefix: NodeA → NodeB → DDA_Prepare → RAG_Search → System_Analyze → Business_Analyze → UIUX_Design → LeadDev_Plan
- Routing: Validate → (Compose | Gap_Apply → Validate …)
- Terminal: Compose

**Key deliverables**
- New deterministic packs:
  - UIUX pack: `apps/api/maf/agents/uiux_agent.py`
  - Dev plan: `apps/api/maf/agents/leaddev_agent.py`
  - Gap patch: `apps/api/maf/agents/gap_agent.py`
- Runner state-machine routing + guard decisions:
  - `apps/api/maf/runner.py`
  - emits `guard_decision` trace events
- Strict state extensions: `apps/api/maf/state/contracts.py`
- Manifest enriched with MAF metadata: `apps/api/orchestrator/bundle_manifest.py`, `apps/api/maf/tools/compose.py`

**Outcome / proof**
- Loop is deterministic and terminates due to guardrails:
  - `MAF_MAX_ITERS`
  - `MAF_MIN_QUALITY_DELTA`
  - optional `MAF_STOP_ON_REGRESSION`
- Best-effort stops are recorded as warnings and exported into the manifest.

**Code-truth details (guard + warnings)**
- The routing decision is computed after `Validate` by `_decide_after_validate(...)` in `apps/api/maf/runner.py`.
- Guard labels used in code:
  - `pass` (quality pass + no gaps) → compose
  - `max_iters` → compose + warning `best_effort_stop:max_iters`
  - `regression` (if `MAF_STOP_ON_REGRESSION`) → compose + warning `best_effort_stop:regression`
  - `poison_pill` (delta < `MAF_MIN_QUALITY_DELTA`) → compose + warning `best_effort_stop:poison_pill`
- Warnings are appended into `RunState.run_warnings` and `RunState.best_effort` is set true when a guarded compose is forced.

---

### Phase 7 — DB Truth (threads + ordered checkpoints + audit endpoints)

**Status**: Complete  
**Docs**:
- Plan/spec: `docs/maf/PHASE7_IMPLEMENTATION.md`
- Audit mapping: `docs/maf/PHASE7_AUDIT.md`
- Implementation report: `docs/maf/PHASE7_IMPLEMENTATION_REPORT.md`

**Goal**
- Make the database the source of truth for audit/resume by persisting:
  - ordered checkpoints (`run_checkpoints`)
  - per-agent message threads (`agent_messages`)

**Key deliverables**
- Alembic migration:
  - `apps/api/alembic/versions/phase7a_db_truth_threads_and_checkpoints.py`
- Ordered checkpoints (monotonic `idx`, deterministic “latest”):
  - `apps/api/maf/state/checkpoints.py`
- Agent threads (monotonic `idx` per agent):
  - `apps/api/maf/state/threads.py`
- Audit endpoints:
  - `GET /maf/checkpoints/{run_id}`
  - `GET /maf/threads/{run_id}`
  - `GET /maf/threads/{run_id}/{agent_name}`
  implemented in `apps/api/routers/maf.py`

**Outcome / proof**
- Resume is deterministic: runner continues from the latest checkpoint by `idx`.
- Failure auditing is explicit:
  - `step_failed` trace + `run_failed` event
  - no checkpoint is written for the failing node

---

### Phase 8 — RAG as a Context Provider (runner-injected)

**Status**: Complete  
**Doc**: `docs/maf/PHASE8_IMPLEMENTATION.md`

**Goal**
- Convert RAG from a standalone node (`RAG_Search`) into a deterministic **context provider** injected before selected agent steps.

**Key deliverables**
- Provider + query builder:
  - `apps/api/maf/providers/rag_query.py`
  - `apps/api/maf/providers/rag_provider.py`
- State extensions:
  - `rag_hits` (latest)
  - `rag_by_step` (audit snapshot per node)
  in `apps/api/maf/state/contracts.py`
- Runner wiring: `apps/api/maf/runner.py`
- Agent signatures updated to accept injected RAG context.

**Code-truth behavior**
- Injection happens before steps in `{System_Analyze, Business_Analyze, UIUX_Design, LeadDev_Plan, Validate, Gap_Apply}`.
- `MAF_RAG_MODE` values:
  - disabled: `0|false|off|disabled` → do not inject; runner executes the explicit `RAG_Search` step after `DDA_Prepare`.
  - `per_step` (default): `rag_by_step[node_id]` caches hits per node.
  - `per_phase`: uses a grouping key; core agents share `phase:core_agents` while other steps use `phase:{node_id}`.
- Query building (`rag_query.build_query_for_step`) is deterministic:
  - stable subset of brief fields + a domain label + per-step hints.
- Hit normalization:
  - hits are filtered by `MAF_RAG_MIN_SCORE`, then sorted by `(-score, id)`.
- Trace:
  - emits `type="rag_search"` with `query_hash`, `hits_count`, and `rag_manifest_hash` (no raw docs).
- Safety:
  - if a pinned manifest hash exists and the provider returns a different hash, the run errors with “RAG manifest hash mismatch”.

**Operational notes delivered in Phase 8**
- Supabase URL normalization (trailing slash) to avoid noisy SDK behavior.
- In-process caching for pinned index loaders to avoid repeated heavy loads.

---

### Phase 9 — Manifest v2 + checksums + provenance pinning

**Status**: Complete  
**Doc**: `docs/maf/PHASE9_IMPLEMENTATION.md`

**Goal**
- Make exports tamper-evident and provenance-rich, suitable for a formal viva.

**Key deliverables**
- Bundle manifest schema upgrade:
  - `apps/api/orchestrator/bundle_manifest.py` → `bundle-manifest/v2`
- Provenance fields included:
  - `rag_manifest_hash`, `workflow_version`, `prompts_version`, `rules_version`, `run_config`
- Deterministic `checksums.txt` generation covering exported artifacts.
- Tests:
  - `apps/api/tests/test_phase9_manifest_checksums.py`

**Outcome / proof**
- A third party can download artifacts and independently verify SHA-256 checksums and provenance pins.

**Code-truth: artifact kinds produced by `tool_compose_bundle(...)`**
The compose step stores many artifacts with specific `kind` values (these are the DB keys and what the manifest/checksums refer to):
- Core JSON inputs/outputs: `brief_json`, `domain_pack_json`, `rag_hits_json`, `context_pack_json`, `quality_report_json`, `gap_report_json`
- Documents: `stories_json`, `stories_md`, `srs_md`, `traceability_csv`, `api_spec_md`
- Trace + bundle: `trace_jsonl`, `bundle_zip`
- Integrity/provenance: `manifest_json` (filename `manifest.json`), `checksums_txt` (filename `checksums.txt`)

Also:
- `manifest.json` is uploaded before `checksums.txt` so checksums can include the manifest.
- `run_config` in the manifest is always pinned and non-null: `provider`, `model_id`, `temperature`, `seed`.
  - If no model/provider is used, explicit strings are recorded (e.g., `provider: "local"`, `model_id: "local-stub"`).
  - This satisfies determinism + configuration provenance requirements even when LLM is disabled.

**Manifest self-describing rule**
- `manifest.json -> files[]` includes entries for both `manifest.json` and `checksums.txt`.
- Those entries are marked `self_excluded: true` to avoid circular integrity dependencies.
  - `checksums.txt` does not include itself.
  - `checksums.txt` does include `manifest.json`.

---

### Phase 10 — Proof suite (parity • determinism • resilience • replay)

**Status**: Complete  
**Doc**: `docs/maf/PHASE10_IMPLEMENTATION.md`

**Goal**
- Provide repeatable tests and a golden demo flow proving key properties:
  1) parity (bounded comparison to legacy)
  2) determinism (stable digest across runs)
  3) storage resilience (continue + evidence)
  4) replay from checkpoint (compose without agent/model)
  5) retry idempotency (no duplicate artifact rows)

**Key deliverables**
- Test suite: `apps/api/tests/phase10/`
- Golden run script: `apps/api/scripts/phase10/test_maf_golden_run.py`
- Integration-grade proof test (live endpoints + signed URL hashing): `apps/api/tests/phase10/test_golden_run_integration.py` (opt-in via `PHASE10_INTEGRATION=1`).

**Enabling code added/updated**
- Best-effort storage upload + `storage_errors`: `apps/api/maf/tools/compose.py`
- Runner converts storage errors → warnings + trace evidence: `apps/api/maf/runner.py`
- Replay endpoint:
  - `POST /maf/replay/{run_id}` in `apps/api/routers/maf.py`
- Download verification accepts MAF manifest kind:
  - `apps/api/routers/download.py`
- Artifact insert idempotency (upsert on `(run_id, kind)`):
  - `apps/api/db/repo.py`

---

**Code-truth note (download/verify compatibility)**
- `GET /download/{session_id}/verify` currently performs a DB-level sanity check (e.g., “sha256 present in DB”), but does not parse/validate the bytes of `manifest.json` or `checksums.txt`.
- The function chooses `bundle_json` (legacy) or `manifest_json` (MAF) as the manifest artifact kind, but its skip-lists still only exclude `bundle_json` and `checksums_txt`.
- `GET /download/{session_id}` maps some legacy kinds (`quality_json`, etc.). MAF compose uses `quality_report_json` / `gap_report_json`, so those specific URLs may be `null` even when MAF artifacts exist.

## 4) End-to-end viva demo flow (recommended)

This is a stable flow that demonstrates Phase 0–10 outcomes clearly.

### A) Show provenance + determinism (Phase 9 + Phase 10)
1) Start API with `USE_MAF=1`.
2) Run the golden script:

```powershell
cd apps/api
.\.venv\Scripts\python.exe scripts/phase10/test_maf_golden_run.py
```

Explain:
- `manifest.json` contains pinned hashes (data + workflow + prompts + rules + run_config).
- `checksums.txt` proves artifact integrity.

### B) Show checkpoint-based replay (Phase 7 + Phase 10)
1) Run once to create checkpoints.
2) Call replay:

```powershell
# Replace <RUN_ID>
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/maf/replay/<RUN_ID>" -ContentType "application/json" -Body "{}"
```

Explain:
- Replay loads latest checkpoint and composes without agent/model steps.

### C) Show resilience evidence (Phase 10)
- Describe that storage failures are recorded as:
  - `run_warnings` entries
  - `storage_upload_failed` trace events

---

## 5) Quick index — where to look in code

**Runner + workflow**
- `apps/api/maf/runner.py`
- `apps/api/maf/workflow.py`

**State / determinism**
- `apps/api/maf/state/contracts.py`
- `apps/api/maf/state/canonical.py`
- `apps/api/maf/state/hashing.py`
- `apps/api/maf/state/patch.py`

**DB truth**
- `apps/api/maf/state/checkpoints.py`
- `apps/api/maf/state/threads.py`
- `apps/api/alembic/versions/phase7a_db_truth_threads_and_checkpoints.py`

**RAG provider**
- `apps/api/maf/providers/rag_provider.py`
- `apps/api/maf/providers/rag_query.py`

**Compose / manifest / checksums**
- `apps/api/maf/tools/compose.py`
- `apps/api/orchestrator/bundle_manifest.py`

**API routes**
- `apps/api/routers/maf.py`
- `apps/api/routers/download.py`
- `apps/api/routers/crew.py`

**Proof suite**
- `apps/api/tests/phase10/`
- `apps/api/scripts/phase10/test_maf_golden_run.py`

---

## Appendix — primary supporting docs

- `docs/maf/PHASE0_SUMMARY.md`
- `docs/maf/PHASE1_SUMMARY.md`
- `docs/maf/PHASE2_SUMMARY.md`
- `docs/maf/PHASE3_SUMMARY.md`
- `docs/maf/PHASE4_SUMMARY.md`
- `docs/maf/PHASE5_SUMMARY.md`
- `docs/maf/PHASE6_SUMMARY.md`
- `docs/maf/PHASE7_IMPLEMENTATION_REPORT.md`
- `docs/maf/PHASE8_IMPLEMENTATION.md`
- `docs/maf/PHASE9_IMPLEMENTATION.md`
- `docs/maf/PHASE10_IMPLEMENTATION.md`
