# AIMARES Functionality Overview

Last updated: 2026-04-05

## 1. Purpose

AIMARES is an AI-assisted requirements engineering system that transforms a project brief into structured software requirements artifacts. It is designed to be deterministic, traceable, and operationally auditable.

## 2. Core Functional Outcomes

Given a brief, AIMARES can produce:

- User stories with acceptance criteria
- Structured SRS content
- Quality and gap analysis reports
- Traceability artifacts across pipeline stages
- Downloadable artifact bundle with metadata and checksums

## 3. User-Facing Functionality (UI)

Primary user interactions include:

1. Multi-step requirements intake wizard
2. Domain-aware defaults for quality and capability selection
3. Start pipeline execution from compiled rich brief
4. Real-time run progress via server-sent events (SSE)
5. Visualization of traceability, quality, and coverage results
6. Access to generated outputs and bundle download links

Key UI functional areas:

- Intake and brief compilation
- Run orchestration trigger
- Live status and node progress
- Result panels for stories, quality, and traceability
- Stitch/v0-related prototyping state management

## 4. Pipeline Functional Flow

End-to-end functional sequence:

1. User submits intake data.
2. System compiles a RichBrief payload.
3. Backend creates/starts run (`/maf/hello`).
4. Domain detection (DDA) prepares contextual framing.
5. RAG retrieves domain-grounded references (when enabled).
6. AF-driven agent stages execute in deterministic order:
   - System analysis
   - Business analysis
   - UI/UX design extraction
   - Lead developer planning
   - Validation
   - Gap application loop
   - Final composition
7. Artifacts, traces, and summaries are persisted.
8. UI consumes live trace stream and updates progress.
9. Signed URLs are generated for artifact retrieval.

## 5. Functional Modules (Backend)

### 5.1 Session and Run Management

- Create and retrieve sessions
- Create and monitor runs
- Resume/replay support for run continuity

### 5.2 Deterministic Orchestration

- Fixed workflow graph and checkpoint indexing
- Controlled AF execution modes (`native`, `shadow`, `active`)
- Replay guard behavior for non-LLM replay paths

### 5.3 Domain Detection (DDA)

- Detect likely domain from brief
- Select domain packs/ontologies/journeys
- Provide role and capability context

### 5.4 Retrieval-Augmented Grounding (RAG)

- Embed and index domain knowledge
- Inject retrieved context into agent steps
- Pin context provenance for reproducibility

### 5.5 Validation and Gap Handling

- Story quality evaluation and rule checks
- Coverage and consistency checks
- Gap detection and iterative patching path

### 5.6 Composer and Artifact Packaging

- Compose final requirement artifacts
- Build bundle metadata/checksum references
- Persist artifacts and expose download endpoints

### 5.7 Trace and Observability

- Emit ordered trace events per run
- Persist trace events to DB and JSONL
- Stream trace events via SSE to UI
- Record API metrics and structured logs

## 6. Integration Functionality

### 6.1 Jira Integration

Functional support includes:

- Jira sync routes under `/integrations/jira`
- Service/provider/contract implementation for planning and sync
- Test coverage for Jira provider and planning flows

Typical use:

- Convert generated outputs into Jira-ready planning structures (e.g., stories/epics/sprints depending on configured flow)

### 6.2 Stitch Integration

Functional support includes:

- Stitch API routes under `/api/stitch`
- UI store support for Stitch interaction state
- Related v0/proxy routes for design/prototyping workflows

Typical use:

- Use generated requirements and stories to drive prototype/screen generation workflows

## 7. Output Functionality

Generated outputs can include:

- Story artifact(s)
- SRS-related artifact(s)
- Quality report(s)
- Gap/coverage report(s)
- Trace artifact(s)
- Bundle ZIP and downloadable links

Output retrieval features:

- Download endpoint for signed links
- Run/session-oriented retrieval patterns

## 8. Data and Persistence Functionality

Functional persistence entities include:

- Sessions
- Runs
- Trace events
- Artifacts
- Stories
- NFRs
- API specs
- Quality reports
- Gap reports

Functional guarantees:

- Ordered trace indexing per run
- Checkpoint-backed run recovery
- Artifact metadata persistence for retrieval and auditing

## 9. Operational Functionality

Operational features currently supported:

- Health and readiness endpoints
- Environment-controlled feature toggles
- Migration support via Alembic
- Automated and phase-based test suites for pipeline components

## 10. Functional Strengths

- Deterministic multi-agent pipeline behavior
- Strong run traceability and replay/resume paths
- Domain and RAG-grounded generation behavior
- Integrated quality and gap improvement loop
- Practical integration extensions (Jira, Stitch, v0/proxy)

## 11. Functional Improvement Opportunities

1. Add one consolidated functional status endpoint that summarizes run state, checkpoints, and artifact readiness.
2. Expose a first-class integrations status endpoint (Jira/Stitch availability and config health).
3. Add contract-level CI checks to validate that UI/client/backend response envelopes remain aligned.
4. Add user-facing artifact integrity verification workflow after download.
5. Expand runtime safeguards for duplicate run submissions with idempotency keys.

## 12. Quick Functional Index

- API runtime: `apps/api/main.py`
- MAF run flow: `apps/api/maf/runner.py`
- Workflow graph: `apps/api/maf/workflow.py`
- AF node dispatch: `apps/api/af/runner.py`
- DDA: `apps/api/dda`
- RAG: `apps/api/rag`
- Validation: `apps/api/validate`
- Composer: `apps/api/composer`
- Jira integration: `apps/api/integrations/jira`
- Stitch routes: `apps/api/routers/stitch.py`
- UI intake: `apps/UI/src/components/intake/RequirementsIntakeWizard.tsx`
- UI SSE: `apps/UI/src/hooks/usePipelineSSE.ts`
- Shared contracts: `packages/contracts/src/index.ts`
- Shared client: `packages/client/src/api.ts`
