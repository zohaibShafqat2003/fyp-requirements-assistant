# AIMARES New Architecture (Code-Aligned)

Last updated: 2026-04-05

## 1. Purpose and Scope

This document captures the architecture of the current AIMARES codebase as implemented, not just planned. It maps the end-to-end system from UI intake to multi-agent execution, artifact generation, trace streaming, persistence, and downloads.

Primary repository boundaries:

- `apps/api`: FastAPI backend, deterministic MAF orchestration, AF runtime, persistence, integrations
- `apps/UI`: Next.js frontend, intake workflow, live pipeline status, visualization
- `packages/contracts`: shared TypeScript contracts and schemas
- `packages/client`: frontend API client wrappers using shared contracts
- `data`: run artifacts and trace logs
- `docs`: design and implementation references

## 2. High-Level System View

```text
User (Browser)
  -> Next.js UI (apps/UI)
  -> POST /maf/hello
  -> FastAPI Gateway (apps/api/main.py)
  -> MAF deterministic workflow (apps/api/maf)
      -> DDA (domain detection)
      -> RAG (context retrieval)
      -> AF agents (SA, BA, UIUX, LeadDev, Validator, Gap)
      -> Composer (artifact assembly)
  -> DB + storage + trace sinks
  -> SSE stream to UI (/trace/{id}/stream)
  -> Signed artifact URLs (/download/{id})
```

## 3. Backend Architecture (apps/api)

### 3.1 Runtime Entry and API Surface

Core app assembly lives in `apps/api/main.py`.

Key responsibilities:

- Load environment and configure logging
- Attach CORS + structured logging middleware + HTTP metrics middleware
- Register global validation/error handlers
- Register routers for all subsystems

Registered route groups include:

- `/sessions`, `/runs`, `/crew`, `/maf`, `/af`
- `/trace`, `/download`
- `/dda`, `/rag`, `/validate`
- `/integrations/jira`
- `/api/stitch`, `/api/v0`
- health endpoints and proxy routing

### 3.2 Orchestration Stack: MAF + AF

The deterministic orchestrator is implemented in `apps/api/maf/runner.py` and graph metadata in `apps/api/maf/workflow.py`.

Canonical workflow nodes (v6 graph descriptor):

1. NodeA
2. NodeB
3. DDA_Prepare
4. RAG_Search
5. System_Analyze
6. Business_Analyze
7. UIUX_Design
8. LeadDev_Plan
9. Validate
10. Gap_Apply (looped conditionally)
11. Compose

Agent execution model:

- MAF drives step order and checkpoint behavior
- AF (`apps/api/af/runner.py`) dispatches node-specific agents
- AF mode controls behavior (`native`, `shadow`, `active`)
- Replay guard prevents LLM calls in replay mode

Agent/tool ecosystem:

- AF agents in `apps/api/af/agents`
- Tools in `apps/api/af/tools` with role allowlists via policies
- RAG context injection provider in `apps/api/maf/providers/rag_provider.py`

### 3.3 State, Checkpointing, and Determinism

State contracts are in `apps/api/maf/state/contracts.py`.

Determinism and replay controls include:

- Fixed workflow descriptor versioning
- Run config and provenance pinning in state
- Checkpoint save/load in `apps/api/maf/state/checkpoints.py`
- Resume and replay paths exposed under `/maf/*`

### 3.4 Domain Detection and Grounding

DDA subsystem in `apps/api/dda`:

- domain detector/factory logic
- ontology and catalog YAML assets
- knowledge packs by domain and role

RAG subsystem in `apps/api/rag`:

- index/build/query path for retrieval grounding
- supports per-step context injection into agent nodes

### 3.5 Validation and Composer

Validation in `apps/api/validate`:

- ambiguity checks, dedupe, cross-checks, coverage and grounding checks
- quality and gap report generation inputs

Composer in `apps/api/composer`:

- assembles stories, SRS sections, API specs, dev plan, traceability artifacts
- packages output bundle and metadata

### 3.6 Persistence and Storage

Database models in `apps/api/db/models.py` include:

- sessions, runs
- trace_events, artifacts
- stories, nfrs, apis
- quality_reports, gap_reports

Trace persistence path:

- canonical write path in `apps/api/orchestrator/trace_sink.py`
- dual sink strategy: DB + append-only JSONL trace files

Artifact storage path:

- metadata and retrieval orchestration under `apps/api/orchestrator`
- signed download endpoint via `/download/{session_or_run}`

### 3.7 Observability and Operations

Observability modules in `apps/api/observability` provide:

- structured request logging middleware
- metrics collection
- health and correlation utilities

Operational support:

- Alembic migrations in `apps/api/alembic`
- scripts in `apps/api/scripts`
- environment-driven feature flags in `apps/api/config.py`

## 4. Frontend Architecture (apps/UI)

### 4.1 App Skeleton

- App root and metadata: `apps/UI/src/app/layout.tsx`
- Main page entry: `apps/UI/src/app/page.tsx`
- Primary experience component: `apps/UI/src/components/intake/RequirementsIntakeWizard.tsx`

### 4.2 Data Flow and Runtime UX

The intake wizard compiles a rich brief and starts backend execution through shared client contracts:

- compile: `apps/UI/src/lib/intake/compilerV2.ts`
- API call: `packages/client/src/api.ts` (`startMafRun`)

Live pipeline updates are consumed by SSE:

- `apps/UI/src/hooks/usePipelineSSE.ts`
- event mapping updates step state, progress, and completion status

### 4.3 State and Visualization

Local state/stores:

- `apps/UI/src/stores/useV0Store.ts`
- `apps/UI/src/stores/useStitchStore.ts`

Traceability and graph logic:

- `apps/UI/src/lib/buildTraceGraph.ts`
- `apps/UI/src/lib/buildCoverageUniverse.ts`
- related types under `apps/UI/src/types`

## 5. Shared Packages

### 5.1 Contracts (packages/contracts)

`packages/contracts/src/index.ts` defines shared Zod-validated contracts:

- Brief, Session, TraceEvent, BundleLinks envelopes
- RichBrief V2 schema used by current pipeline

### 5.2 Client (packages/client)

`packages/client/src/api.ts` provides typed API wrappers used by UI:

- `startMafRun` and legacy start method
- `getSession`
- `getBundleLinks`

## 6. End-to-End Runtime Sequence

1. User fills intake in UI.
2. UI compiles RichBrief V2 and calls `POST /maf/hello`.
3. Backend creates/updates run state and starts deterministic MAF flow.
4. DDA and RAG context are prepared and injected.
5. AF-enabled agent nodes execute per workflow order.
6. Validator and GapApply loop until route-to-compose condition is met or limits reached.
7. Composer generates bundle artifacts and summary outputs.
8. Trace events are persisted to DB + JSONL and streamed through SSE.
9. UI listens to `/trace/{id}/stream` and updates progress graph.
10. Download endpoints provide signed URLs for final artifacts.

## 7. Testing and Verification Surface

Backend tests in `apps/api/tests` cover:

- MAF orchestration, determinism, replay/resume behavior
- DDA detection/factory behavior
- validation routing and coverage checks
- composer outputs and bundle consistency
- Jira integration and trace/manifest consistency checks

## 8. Current Strengths

- Clear layered architecture (L0 to L6) with strong documentation footprint
- Deterministic workflow design with replay and checkpoint support
- Strong traceability via event indexing, JSONL forensic logs, and SSE UX
- Shared contracts package reduces schema drift between UI and API
- Feature-flagged AF integration allows native/shadow/active rollout strategy

## 9. Architecture Risks / Debt

1. `apps/api/main.py` contains duplicated import/bootstrap sections and broad responsibilities.
2. Multiple orchestration namespaces (`orchestrator`, `maf`, `af`) increase mental overhead.
3. Some docs/spec artifacts can drift from active implementation naming.
4. Dynamic run/session identity assumptions in UI hooks should remain explicitly documented.
5. Test and phase files are extensive; enforcement of a single source of truth for architecture docs is needed.

## 10. Recommended Next Architecture Steps

P0

- Split backend bootstrap from route registration and middleware wiring into dedicated modules.
- Add architecture decision records (ADRs) for AF mode strategy, replay guard policy, and trace sink design.

P1

- Consolidate orchestration boundaries with explicit package-level interfaces between `maf`, `af`, and `orchestrator`.
- Add generated route map and contract conformance checks in CI.

P2

- Introduce automated architecture drift checks (docs vs router map vs workflow descriptor).
- Add periodic trace retention/archival policy documentation and job automation.

## 11. Canonical Paths (Quick Index)

- Backend entry: `apps/api/main.py`
- Workflow runner: `apps/api/maf/runner.py`
- Workflow graph: `apps/api/maf/workflow.py`
- AF dispatcher: `apps/api/af/runner.py`
- DB models: `apps/api/db/models.py`
- Trace sink: `apps/api/orchestrator/trace_sink.py`
- UI entry: `apps/UI/src/app/page.tsx`
- Intake wizard: `apps/UI/src/components/intake/RequirementsIntakeWizard.tsx`
- SSE hook: `apps/UI/src/hooks/usePipelineSSE.ts`
- Shared contracts: `packages/contracts/src/index.ts`
- Shared client: `packages/client/src/api.ts`
