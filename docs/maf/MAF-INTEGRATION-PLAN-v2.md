# MAF Integration Plan & Implementation (AIMARES)

**Project:** AIMARES — AI‑Assisted Multi‑Agent Requirements Engineering System  
**Goal:** Integrate **Microsoft Agentic Framework (MAF)** as the workflow engine while preserving your current **L0–L6** architecture, determinism, traceability, and storage model.  
**Status:** Plan + implementation-ready checklist  
**Owner assumptions:** You own backend + DB + persistence; teammate(s) can help with tooling wrappers / RAG corpora later.

---

## 0) Locked Decisions (Non‑Negotiables)

### ✅ Decision A — Workflow‑first
- Implement the pipeline as a **deterministic workflow graph** (fixed step order + explicit guards).  
- Avoid “handoff-first” chat routing for the first integration.

### ✅ Decision B — Tool protocol
- Start with **`@ai_function` wrappers** for speed (tools run inside your backend/runtime).
- Optionally upgrade to **MCP** later for portability and stricter separation.

### ✅ Decision C — State as source of truth
- State must live in **DB + checkpoints + threads**.
- No hidden in-memory-only state for correctness, replay, and audit.

### ✅ Deployment decision
- Run MAF **with your backend** (same FastAPI deployment).  
- Optional future: move execution to a worker service if you need scaling.

---

## 1) What You Have Today (Baseline)

Your repo already has these integration anchors:

### L0 (UI + Gateway)
- Next.js UI + FastAPI Gateway
- SSE trace streaming
- Download endpoints returning signed URLs

### L1 (DDA)
- `DomainPack` + `AgentKit` generation (rules-first domain/journey detection)
- Ontology + Knowledge Packs + Agent Factory

### L2 (RAG)
- FAISS index + deterministic manifest
- `/rag/search`, `/rag/glossary/{domain}`, `/rag/ready`

### L3–L5 (Pipeline + Quality + Composer)
- Agents and deterministic runner logic
- Quality scoring (INVEST/ISO, coverage, dedupe)
- Composer artifacts: stories, SRS, traceability, API spec, trace.jsonl, manifest + checksums

### L6 (Storage & Ops)
- Postgres tables (sessions/runs/trace_events/artifacts + structured outputs)
- Supabase Storage adapter + signed URLs
- Golden run / acceptance tests approach

---

## 2) Target Architecture After MAF

### 2.0 Shared Run State Contract (MAF-style “Context” / KernelContext equivalent) ✅

**Why:** In MAF-style workflows, nodes pass a **shared state object** (like a KernelContext / shared state). This prevents “missing contract” bugs between agents (e.g., SA outputs ContextPack, BA expects ContextPack).

**Rule:** Every workflow node reads + writes a single `RunState`. DB checkpoints store this canonical object.

```python
from pydantic import BaseModel, Field
from typing import Optional, List

class RunState(BaseModel):
    # Inputs / identity
    run_id: str
    session_id: str
    brief: "Brief"

    # L1/L2
    domain_pack: Optional["DomainPack"] = None
    agent_kit: Optional["AgentKit"] = None
    rag_hits: List["StoryChunk"] = Field(default_factory=list)

    # L3 outputs
    context_pack: Optional["ContextPack"] = None
    stories: List["Story"] = Field(default_factory=list)

    # L4 outputs
    quality_report: Optional["QualityReport"] = None
    gap_report: Optional["GapReport"] = None

    # L5 outputs (artifact pointers/metadata)
    artifacts: dict = Field(default_factory=dict)

    # Determinism fingerprints (pin instructions + data)
    rag_manifest_hash: Optional[str] = None
    workflow_version: Optional[str] = None
    prompts_version: Optional[str] = None
    rules_version: Optional[str] = None
```

**Operational notes**
- `workflow_version` = hash of the workflow graph definition + routing guards.
- `prompts_version` = hash of agent prompt templates + system policies.
- `rules_version` = version/hash of quality rules + dedupe thresholds.
- Agent conversation history is stored separately (`agent_messages`) to keep RunState clean.


MAF replaces the “custom orchestrator runner” **as the execution engine**, but:
- **FastAPI remains** the public API.
- **DB remains** the source of truth.
- **Your subsystems (DDA, RAG, Validate, Composer)** remain as tools called by the workflow.

### 2.1 High‑level flow

```
UI (Next.js)
  → FastAPI /sessions
  → FastAPI /crew/run/{session_id}  (creates run_id)
  → MAF WorkflowRunner.execute(run_id, session_id)
       ↳ calls tools (dda/rag/validate/compose)
       ↳ emits trace events (SSE + DB)
       ↳ writes checkpoints + threads (DB)
       ↳ persists artifacts (L6 storage)
  → UI downloads artifacts via /download/{run_id}
```

### 2.2 Key principles
- Determinism preserved via:
  - seed + temperature + stable ordering + JSON-only outputs
- Traceability preserved via:
  - `trace_events` table + exported `trace.jsonl`
- Replay enabled via:
  - checkpoints + stored threads + artifacts checksums

---

## 3) Integration Strategy (Safe Rollout)

### 3.1 Feature flag approach (recommended)
Add env flags:
- `USE_MAF=1|0` (default 0 initially)
- `MAF_STRICT_JSON=1`
- `MAF_MAX_ITERS=2` (loop guard)
- `MAF_CHECKPOINT_EVERY_STEP=1`

**Result:** You can run old runner and MAF runner side-by-side for verification.

### 3.2 Compatibility strategy
- Reuse existing Pydantic models and output contracts.
- Do not change public endpoints or UI contracts.
- Only swap the internal implementation of “run pipeline” behind `/crew/run`.

---

## 4) Repo Changes (Concrete File Plan)

### 4.1 New module: `apps/api/maf/`
Create a dedicated MAF integration package:

```
apps/api/maf/
  __init__.py
  runner.py              # entry: run_with_maf(run_id, session_id, brief)
  workflow.py            # graph definition + routing guards
  agents/
    __init__.py
    system_analyst.py
    business_analyst.py
    uiux.py
    lead_dev.py
    validator.py
    gap.py
  tools/
    __init__.py
    dda_tools.py
    rag_tools.py
    validate_tools.py
    compose_tools.py
    storage_tools.py      # optional helper wrappers
  state/
    __init__.py
    threads.py            # DB-backed agent threads/messages
    checkpoints.py        # DB-backed checkpoint store
    contracts.py          # RunContext, canonical state objects
  middleware/
    __init__.py
    trace_bridge.py       # MAF → your TraceEvent emitter + DB
    timing.py             # latency metrics
```

### 4.2 Minimal changes to existing routers
- `apps/api/routers/crew.py`
  - After creating run record, call:
    - `run_with_maf(...)` if `USE_MAF=1`
    - else call current runner

### 4.3 Minimal DB migrations (L6)
Add 2 tables for deterministic resumability:

#### A) `agent_messages` (threads)
Purpose: store per-agent thread messages for audit + resume.

Suggested schema:
- `id` (serial/bigint)
- `run_id` (uuid/str)
- `agent` (text)
- `role` (text: system/user/assistant/tool)
- `content` (text or jsonb)
- `ts` (timestamp)
- `idx` (int, monotonic per (run_id, agent))

Indexes:
- `(run_id, agent, idx)` unique
- `(run_id)`

#### B) `run_checkpoints`
Purpose: store step snapshots to resume or replay.

Suggested schema:
- `id` (serial/bigint)
- `run_id` (uuid/str)
- `step` (text)  # e.g. "dda", "rag", "system_analyst", ...
- `state_json` (jsonb)
- `sha256` (text)
- `created_at` (timestamp)

Indexes:
- `(run_id, step, created_at)`
- Optional unique for latest checkpoint per step

---

## 5) MAF Workflow Graph (Your Deterministic Pipeline)

### 5.1 Nodes (first integration)
1) `bootstrap` — load run context/config + restore from DB if exists  
2) `dda_prepare` — domain detection + agent kit  
3) `rag_search` — retrieve top-k domain hits  
4) `system_analyst` — generate ContextPack  
5) `business_analyst` — generate StorySet  
6) `uiux` — UX requirements & flows  
7) `lead_dev` — API + schema hints  
8) `validator` — quality scoring, dedupe, coverage  
9) `gap` — gap story proposals + refinements  
10) `compose` — produce artifacts + manifest + checksums + bundle

### 5.2 Routing/guards

**Poison-pill “Progress Check” guard (prevents correction loops):**
- Track a scalar `quality_score` (e.g., `avg_invest` or composite quality).
- Use a **normalized 0–1** scale for this scalar.
- If after a loop the score does **not improve by ≥ 0.05**, exit and proceed to Composer with:
  - `run_status = "completed_best_effort"`
  - `warning = "Quality did not improve after correction loop; exporting best-effort artifacts."`
- Keep `MAF_MAX_ITERS` as the hard cap as well.

- Stop loop if:
  - validator says pass and `gap_items == 0`
  - or no actionable deltas detected
- Hard limits:
  - `MAF_MAX_ITERS` (default 2)
  - `MAX_STORIES` (e.g., 10)
  - `MAX_AC_PER_STORY` (≤ 6)
- Deterministic ordering:
  - sort stories by `(journey, title)`
  - stable IDs

---

## 6) Tools Layer (Decision B: `@ai_function` wrappers)

### 6.1 Rule
Tools should NOT re-implement logic. They should call your existing subsystems:

- DDA tools call `apps/api/dda/*`
- RAG tools call `apps/api/rag/*`
- Validate tools call `apps/api/validate/*`
- Compose tools call `apps/api/composer/*`
- Storage tools call your L6 storage adapter + DB repo

### 6.2 Tool list (minimum)
- `tool_dda_prepare(brief) -> AgentKit`
- `tool_rag_search(domain, query, k) -> RagHits`
- `tool_validate_requirements(stories, context) -> QualityReport`
- `tool_validate_coverage(stories, ontology) -> GapReport`
- `tool_compose_bundle(run_id, storyset, reports, trace) -> BundleMeta`
- `tool_store_artifact(run_id, kind, bytes, content_type) -> ArtifactDB`
- `tool_emit_trace(run_id, event) -> None`

### 6.3 Deterministic tool outputs
- Always return JSON with stable keys.
- No non-deterministic fields except timestamps (and those must be excluded from hashing).

---

## 7) RAG in MAF (Context Provider Pattern)

### 7.0 Manifest pinning: RAG + Prompts + Workflow ✅

Pinning only RAG is not enough for full reproducibility. Your `manifest.json` should include:

- `rag_manifest_hash` (data/context)
- `workflow_version` (graph + guards)
- `prompts_version` (agent instructions)
- `rules_version` (validation rules)

This proves both **retrieved knowledge** and **agent instructions** were constant for the run.


### 7.1 Why this is important
Instead of manually stuffing RAG text into prompts everywhere,
you provide a **ContextProvider** that runs before each agent call.

### 7.2 Implementation spec
- Provider calls your L2 `rag.search` with:
  - `query = brief.scope` (or agent-specific query)
  - `domain = domain_pack.domain_id`
  - `k = 8` (configurable)
- Provider returns:
  - `rag_hits[]` plus `rag_manifest_hash` + `glossary_version`
- You log the retrieval as a trace event:
  - type: `rag_search`
  - includes `k`, `hit_ids`, `manifest_hash`

### 7.3 Determinism rules for RAG
- Must use deterministic FAISS index + pinned manifest
- The manifest hash is included in the run fingerprint:
  - `runs.rag_manifest_hash`

---

## 8) State & Replay (Decision C)

### 8.1 Threads (per agent)
Store thread messages per agent in DB:
- Great for audit (“what did the agent see and say?”)
- Enables resume (rebuild thread state deterministically)

### 8.2 Checkpoints (per workflow step)
After every node, write a checkpoint:
- `state_json` includes the current canonical state objects:
  - DomainPack, AgentKit, RagHits, ContextPack, StorySet, Reports, etc.
- Compute `sha256` of canonical JSON (sorted keys)
- Store hash in DB for verification

### 8.3 Replay modes
- **Soft replay**: re-render artifacts from stored checkpoint state (no model calls)
- **Full replay**: re-run workflow with same seed/config and compare hashes

---

## 9) Trace & Observability (Keep Your Strength)

### 9.1 Trace bridge middleware
All workflow steps and tool calls must emit events:
- SSE to UI
- DB `trace_events` for persistence
- `trace.jsonl` export for bundles

### 9.2 Event types (suggested)
- `run_started`, `run_completed`, `run_failed`
- `step_started`, `step_completed`
- `tool_called`, `tool_result`
- `rag_search`
- `quality_report`
- `gap_report`
- `artifact_stored`
- `checkpoint_saved`

---

## 10) Testing & Verification

### 10.1 Golden run parity test
- Run the same brief through:
  - old runner
  - MAF runner
- Compare:
  - story IDs/titles/AC (allow minor phrasing diffs only if unavoidable)
  - quality scores trends
  - artifact checksum structure

### 10.2 Determinism tests
- Same input x 3 → identical output hashes
- RAG manifest pinned → retrieval stable

### 10.3 Failure & idempotency tests
- Storage failure resilience:
  - run completes even if artifact upload fails (non-fatal) (your existing approach)
- Retry idempotency:
  - rerun same run_id does not duplicate artifacts (checksums + storage_key uniqueness)

---

## 11) Implementation Steps (Day-by-day Checklist)

### Day 1 — Skeleton + Flag

- [ ] Build a **Hello World workflow** (no LLM):
  - NodeA writes `RunState.notes = "hello"`
  - NodeB reads it and appends `" world"`
  - Persist checkpoint + emit trace
  - This validates MAF wiring before touching complex logic.

- [ ] Add `apps/api/maf/` skeleton
- [ ] Add `USE_MAF` flag
- [ ] Wire `/crew/run` to call `maf.runner.run_with_maf`

### Day 2 — Tool wrappers
- [ ] Add `tools/dda_tools.py`, `tools/rag_tools.py`, ...
- [ ] Wrap existing internal calls

### Day 3 — Agents
- [ ] Implement SystemAnalyst + BusinessAnalyst nodes (minimum)
- [ ] Enforce JSON-only outputs

### Day 4 — Workflow graph + guards
- [ ] Add workflow routing + loop guard
- [ ] Add deterministic sorting

### Day 5 — DB threads + checkpoints
- [ ] Alembic migrations for `agent_messages`, `run_checkpoints`
- [ ] Implement state restore + resume

### Day 6 — Trace bridge
- [ ] middleware emits SSE + DB events per step/tool

### Day 7 — Composer integration + bundle verification
- [ ] Call composer tools
- [ ] Generate manifest + checksums
- [ ] Verify stored checksum equals computed

### Day 8 — Golden run tests
- [ ] Add tests + baseline comparisons
- [ ] Document demo script for viva

---

## 12) Acceptance Criteria (What “Done” Means)

A run is “MAF-integrated complete” when:

- ✅ UI can start a run and see live trace (SSE)
- ✅ Run persists `DomainPack`, `RagHits`, `StorySet`, reports in DB
- ✅ Artifacts stored with SHA-256 checksums + signed URLs
- ✅ `trace.jsonl` included in bundle and matches DB ordering (`idx`)
- ✅ Replay possible from checkpoints (at least soft replay)
- ✅ Golden run passes (deterministic outputs within allowed fields)

---

## 13) Common Pitfalls (Avoid These)

- ❌ Storing agent state only in memory (breaks replay + concurrency)
- ❌ Letting RAG retrieval vary (must pin manifest hash)
- ❌ Mixing “handoff” patterns early (can break determinism)
- ❌ Tool outputs not versioned (breaks traceability)
- ❌ Non-deterministic JSON ordering affecting hashing
- ❌ No loop guards (infinite cycles when validator requests improvements)

---

## 14) Future Upgrade Path (After FYP)

- Upgrade tools from wrappers → MCP servers (portable tool ecosystem)
- Split MAF execution into a worker service for scaling
- Add HITL checkpoints (approve stories/SRS) if needed
- Add more domains (extend DDA + RAG corpora per domain)

---

## Appendix A — Suggested Filenames to Add in Repo

- `docs/MAF-INTEGRATION-PLAN.md` (this file)
- `docs/layers/L3-MAF-ORCHESTRATOR.md` (MAF mapping + graph)
- `apps/api/maf/README.md` (dev run instructions)
- `apps/api/alembic/versions/*_add_threads_and_checkpoints.py`

