# Chapter 3: System Requirements

## 3.0 Introduction

This chapter defines the complete system requirements for AIMARES (AI-Assisted Multi-Agent Requirements Engineering System). The purpose is to translate project goals into clear and testable requirements that guide implementation, verification, and future enhancement.

AIMARES is designed to transform a high-level software brief into a structured and traceable requirements bundle using a deterministic multi-agent workflow. The requirements in this chapter are organized into functional behavior, interfaces, data and database needs, non-functional quality constraints, feasibility analysis, and system analysis models.

---

## 3.1 Use Case Diagram

### 3.1.1 Main Actors

1. User / Analyst
- Submits project brief
- Monitors processing status
- Reviews and downloads generated artifacts
- Triggers Jira export and Stitch mockup generation

2. Admin / Supervisor
- Reviews system health and run logs
- Audits traceability and quality reports
- Manages model and workflow configuration

3. LLM API Provider (External Actor)
- Processes model requests for analysis and content generation
- Returns grounded outputs for agent nodes

4. Stitch MCP Service (External Actor)
- Generates high-fidelity UI screen mockups from structured screen prompts
- Returns screenshot and HTML download URLs

5. Object Storage System (External Actor)
- Persist run state, checkpoints, traces, and output artifacts

6. Jira Cloud (External Actor)
- Receives exported stories/tasks created from generated requirements
- Returns issue keys and links for traceability

7. AI Workflow Engine (Internal Actor)
- Executes deterministic multi-agent pipeline
- Performs DDA, RAG, analysis, validation, and composition

8. Integration Layer (Internal Actor)
- Handles Jira mapping, idempotency, and pull reports
- Handles Stitch asynchronous job creation and status polling

### 3.1.2 Core Use Cases

1. Submit Project Brief
2. Run Multi-Agent Requirements Generation
3. View Generated User Stories
4. View Generated SRS
5. View Quality Report
6. View Traceability Matrix
7. Inspect Non-Functional Requirements (NFRs)
8. View Gap Report
9. Generate UI Screen via Stitch
10. Export Generated Artifacts
11. Export User Stories to Jira

### 3.1.3 Use Case Diagram (Detailed Mermaid)

```mermaid
flowchart LR
        U[User]
        LLM[LLM API Provider]
        ST[Stitch MCP Service]
        OS[Object Storage System]
        J[Jira Cloud]

        subgraph SYS[AIMARES System]
            UC1((Submit Project Brief))
            UC2((Run Multi-Agent Requirements Generation))
            UC3((View Generated User Stories))
            UC4((View Generated SRS))
            UC5((View Quality Report))
            UC6((View Traceability Matrix))
            UC7((Inspect NFRs))
            UC8((View Gap Report))
            UC9((Generate UI Screen via Stitch))
            UC10((Export Generated Artifacts))
            UC11((Export User Stories to Jira))
        end

        U --> UC1
        U --> UC2
        U --> UC3
        U --> UC4
        U --> UC5
        U --> UC6
        U --> UC8
        U --> UC9
        U --> UC10
        U --> UC11
        UC6 -. includes .-> UC7

        LLM --> UC2
        ST --> UC9
        OS --> UC10
        J --> UC11
```

### 3.1.4 Brief Use Case Narratives

1. Submit Project Brief
- Precondition: User is on intake interface.
- Main Flow: User fills objective, domain, roles, capabilities, constraints and submits.
- Postcondition: Run is created with unique identifier.

2. Run Multi-Agent Requirements Generation
- Precondition: Valid brief payload exists.
- Main Flow: System initializes state and executes workflow nodes in fixed order.
- Postcondition: Intermediate and final artifacts are generated or failure is logged.

3. Export Generated Artifacts
- Precondition: Compose node completed successfully.
- Main Flow: User selects run output and downloads package.
- Postcondition: User receives versioned and traceable output bundle.

4. Generate UI Screen via Stitch
- Precondition: UI/UX specs and screen contracts are available in run output.
- Main Flow: User clicks generate mockup, system creates Stitch job, frontend polls status, image is streamed by proxy endpoint.
- Postcondition: High-fidelity mockup URL and preview are available to user.

5. Export User Stories to Jira
- Precondition: Run is in export-eligible state and story artifacts exist.
- Main Flow: User triggers Jira pull, system maps stories to Jira payload, creates issues, and stores issue mapping report.
- Postcondition: Jira issues are created and linked to run metadata.

---

## 3.2 Functional Requirements

This section defines what AIMARES must do.

### 3.2.1 Intake and Run Management

FR-01: System shall provide guided and expert modes for brief intake.

FR-02: System shall validate required fields (objective, domain, and key constraints) before run creation.

FR-03: System shall create a unique run ID and session ID for every submitted brief.

FR-04: System shall allow users to monitor run progress by workflow node.

FR-05: System shall support run replay without requiring fresh model calls when cached state is available.

FR-06: System shall support resume after interruption using stored checkpoints.

### 3.2.2 Domain and Retrieval Processing

FR-07: System shall perform Domain-Driven Analysis (DDA) to identify domain profile, roles, and journey hints.

FR-08: System shall execute Retrieval-Augmented Generation (RAG) search for relevant evidence before downstream analysis.

FR-09: System shall preserve RAG manifest/hash metadata for reproducibility.

FR-10: System shall pass grounded context to downstream analyst nodes.

### 3.2.3 Multi-Agent Analysis and Generation

FR-11: System shall generate context pack containing goals, personas, journeys, risks, assumptions, and grounding references.

FR-12: System shall generate role-aware business stories with acceptance criteria.

FR-13: System shall generate UI/UX planning artifacts linked to story intent.

FR-14: System shall generate lead developer planning artifacts (architecture, APIs, implementation steps, dependencies).

FR-15: System shall validate generated outputs for quality, ambiguity, and coverage.

FR-16: System shall perform gap repair when validator detects missing or weak content.

FR-17: System shall compose final artifacts into a downloadable package.

### 3.2.4 Traceability and Debugging

FR-18: System shall store node-wise state snapshots and diffs.

FR-19: System shall expose debug visibility for state, diff, and RAG evidence.

FR-20: System shall include provenance details (workflow version, prompt version, manifest hash, checksum references) in output metadata.

### 3.2.5 Integration Requirements (Jira and Stitch)

FR-21: System shall support user-initiated export of generated stories to Jira through integration routes under /integrations/jira.

FR-22: System shall provide Jira dry-run capability to preview create/skip behavior without writing issues.

FR-23: System shall enforce one-time/idempotent Jira pull control per run_id to prevent duplicate issue creation.

FR-24: System shall persist Jira pull artifacts, including jira_pull_report and jira_issue_mapping, for traceability.

FR-25: System shall map story title to Jira summary, story body to description, and acceptance criteria to description/checklist section.

FR-26: System shall include run_id and story_id (or external sync key) in Jira mapping metadata.

FR-27: System shall support Stitch mockup generation endpoints under /api/stitch using asynchronous background processing.

FR-28: System shall return a job_id immediately for Stitch generation requests and expose status polling endpoint.

FR-29: System shall provide a proxy-image endpoint to stream Stitch signed image URLs to browser clients.

FR-30: System shall track Stitch generation states: IN_PROGRESS, COMPLETE, and FAILED.

### 3.2.6 Functional Requirement Prioritization (MoSCoW)

- Must: FR-01 to FR-30
- Should: Auto-suggest domain clarifications during intake
- Could: Multi-language report generation
- Won't (Current Scope): Full autonomous requirement approval without human review

---

## 3.3 Interface Requirements

### 3.3.1 User Interface Requirements (Frontend)

IR-01: The frontend shall provide a multi-step intake wizard.

IR-02: The UI shall show current node progress and run status in near real-time.

IR-03: The UI shall present generated artifacts in readable sections before download.

IR-04: The UI shall support draft persistence to prevent data loss during form completion.

IR-05: The UI shall support responsive behavior for desktop and laptop screens used in student/project environments.

### 3.3.2 API Interface Requirements (Backend)

IR-06: Backend shall expose HTTP APIs for run creation, status, debug retrieval, replay/resume, and artifact download.

IR-07: Request and response contracts shall use structured JSON schemas.

IR-08: API shall return appropriate status codes and machine-readable error envelopes.

IR-09: API endpoints shall support deterministic processing with stable payload contracts.

### 3.3.3 Inter-Module Interface Requirements

IR-10: Internal nodes shall exchange data through typed contracts (RunState and node-specific packs).

IR-11: Interfaces between DDA, RAG, Analyst, Validator, and Composer modules shall remain schema-safe.

IR-12: Version and hash metadata shall flow from upstream nodes to final composer output.

### 3.3.4 External Integration Interface Requirements

IR-13: Jira integration shall expose endpoint patterns for pull, dry-run, status, and mapping under /integrations/jira.

IR-14: Jira pull request payload shall include run identity, project context, and optional export filters.

IR-15: Jira response payload shall include counts (created/skipped/failed), issue keys, and error details.

IR-16: Stitch integration shall expose POST /api/stitch/generate-screen, GET /api/stitch/screen-status, and GET /api/stitch/proxy-image.

IR-17: Stitch generate-screen response shall return job_id and initial status synchronously.

IR-18: Stitch status endpoint shall return job state and generated URLs when complete.

IR-19: Proxy endpoint shall return image bytes with safe cache headers and no client-side API key exposure.

IR-20: Integration interfaces shall use JSON contracts and machine-readable error responses.

IR-21: Integration endpoints shall redact secrets from logs and traces.

---

## 3.4 Database Requirements

### 3.4.1 Data Entities

The system requires storage for the following logical entities:

1. Sessions
2. Runs
3. Workflow Checkpoints
4. Trace Events
5. Artifacts
6. Agent Thread Logs
7. Quality Reports
8. Gap Reports
9. Jira Pull Report
10. Jira Issue Mapping
11. Stitch Jobs

### 3.4.2 Required Fields (High-Level)

1. Run
- run_id (PK)
- session_id (FK)
- status
- created_at, updated_at
- domain
- workflow_version

2. Checkpoint
- checkpoint_id (PK)
- run_id (FK)
- node_name
- state_hash
- payload_json
- created_at

3. Artifact
- artifact_id (PK)
- run_id (FK)
- type
- filename
- content_type
- checksum
- size
- storage_path

4. TraceEvent
- event_id (PK)
- run_id (FK)
- node_name
- level
- message
- created_at

5. JiraIssueMapping
- mapping_id (PK)
- run_id (FK)
- story_id
- external_sync_key
- jira_issue_key
- jira_issue_url
- created_at

6. StitchJob
- job_id (PK)
- run_id (FK, nullable for ad-hoc screen generation)
- screen_name
- status
- screenshot_url
- html_url
- created_at
- completed_at

Note: In the current release, Stitch job state is held in an in-memory registry and resets on API restart. Persistent Stitch job storage is a recommended enhancement.

### 3.4.3 Database Constraints

DBR-01: Each run must belong to one valid session.

DBR-02: Each checkpoint must map to one run and one node.

DBR-03: Artifact checksums must be stored to verify integrity.

DBR-04: Deleting a run shall follow defined policy (soft delete preferred for auditability).

DBR-05: Timestamp fields shall be mandatory for all traceable entities.

DBR-06: Jira mapping shall enforce uniqueness for external_sync_key to prevent duplicate story export.

DBR-07: Stitch jobs shall preserve IN_PROGRESS, COMPLETE, and FAILED states during active API runtime.

DBR-08: System shall document that in-memory Stitch jobs reset on server restart.

### 3.4.4 Data Retention and Integrity

DBR-09: System shall maintain traceability data for reproducibility and audit.

DBR-10: System shall protect against partial-write corruption during artifact generation.

DBR-11: System shall preserve historical metadata needed for replay and comparative analysis.

DBR-12: Jira integration reports shall be retained with the parent run artifacts.

DBR-13: Stitch generated outputs (mockup links and/or proxied images) should be retained as run-linked artifacts when available.

---

## 3.5 Non-Functional Requirements

### 3.5.1 Performance

NFR-01: The system should provide acceptable end-to-end generation latency for medium briefs.

NFR-02: Retrieval stage should respond quickly enough to avoid workflow bottlenecks.

NFR-03: UI progress updates should remain responsive during long-running jobs.

### 3.5.2 Reliability and Availability

NFR-04: System shall support crash recovery through checkpoint-based resume.

NFR-05: System shall avoid data loss for completed nodes.

NFR-06: Replay mode shall reproduce outputs from persisted state where applicable.

### 3.5.3 Determinism and Consistency

NFR-07: Pipeline order shall remain fixed and deterministic.

NFR-08: System shall enforce schema-safe outputs at node boundaries.

NFR-09: Provenance metadata shall be preserved in final artifacts.

### 3.5.4 Security and Privacy

NFR-10: System shall enforce secure API access patterns.

NFR-11: System shall preserve privacy-sensitive handling for healthcare-like domains.

NFR-12: Audit logs shall capture meaningful operational actions.

### 3.5.5 Maintainability and Scalability

NFR-13: Architecture shall remain modular with clear component boundaries.

NFR-14: New domains should be onboarded without redesigning core orchestration.

NFR-15: System should support growth in runs and artifacts with manageable performance.

### 3.5.6 Integration Quality Attributes

NFR-16: Jira export operations shall provide deterministic mapping behavior for identical inputs.

NFR-17: Jira pull endpoints should fail safely with explicit reasons for auth, field mapping, and rate-limit errors.

NFR-18: Stitch generation shall use asynchronous processing to avoid request timeout for long-running jobs.

NFR-19: Stitch polling interval shall balance responsiveness and backend load.

NFR-20: Integration routes shall not expose provider secrets in UI payloads, trace logs, or error messages.

NFR-21: The UI shall clearly communicate that active Stitch jobs may be lost after API restart in the current implementation.

---

## 3.6 Project Feasibility

### 3.6.1 Technical Feasibility

The project is technically feasible because the stack is already implemented and integrated:

- Frontend: Next.js
- Backend: FastAPI
- AI Orchestration: Deterministic MAF + agentic execution path
- Retrieval: FAISS-based RAG
- Data Layer: Database-backed runs, traces, and artifacts

The architecture has already demonstrated practical generation of requirements artifacts and debugging visibility.

### 3.6.2 Operational Feasibility

The system solves a clear operational problem: converting incomplete ideas into structured requirements artifacts. This is useful for students, analysts, and early-stage software teams that need requirements acceleration with traceability.

### 3.6.3 Economic Feasibility

The solution uses mostly open-source or commonly available tooling, reducing startup cost. Main operational costs are model calls, storage, and compute; these are controllable via deterministic run controls and replay.

### 3.6.4 Schedule Feasibility

A phased sprint model (baseline, hardening, quality improvement, downstream validation) supports realistic academic project delivery. Existing sprint structure indicates work can be completed incrementally with measurable progress.

### 3.6.5 Risk Feasibility

Key risks and mitigations:

1. Risk: Generic or weak intermediate context.
- Mitigation: Improve system analyst grounding and schema guards.

2. Risk: Domain drift in generated outputs.
- Mitigation: DDA + RAG grounding + validator coverage checks.

3. Risk: Non-reproducible outputs.
- Mitigation: Deterministic settings, pinned manifests, and replay.

4. Risk: Pipeline failure mid-run.
- Mitigation: Checkpoints and resume workflow.

5. Risk: Duplicate Jira issue creation.
- Mitigation: one-time pull guards and external sync key uniqueness.

6. Risk: Stitch generation delays and timeout at UI level.
- Mitigation: background task execution plus job polling design.

7. Risk: Integration credential misconfiguration.
- Mitigation: startup/config validation and clear integration status errors.

### 3.6.6 Integration Feasibility (Jira and Stitch)

The project is integration-feasible because both connectors are already represented in the architecture and documentation:

- Jira integration path under apps/api/integrations/jira for provider, service, and contracts.
- Stitch integration path under apps/api/routers/stitch.py with async generation and status polling.

For Jira, the MVP model is user-initiated pull after successful run completion, which keeps complexity low and avoids uncontrolled synchronization. For Stitch, asynchronous background execution is feasible and necessary because generation can take multiple minutes.

Operationally, both integrations align with the system's traceability-first approach: export/generation actions can be recorded as run-linked artifacts and logs.

---

## 3.7 Analysis Models

### 3.7.1 Workflow Activity Model

```mermaid
flowchart TD
    A[Brief Intake] --> B[Run Initialization]
    B --> C[DDA Prepare]
    C --> D[RAG Search]
    D --> E[System Analyze]
    E --> F[Business Analyze]
    F --> G[UIUX Design]
    G --> H[LeadDev Plan]
    H --> I[Validate]
    I --> J{Quality Pass?}
    J -->|Yes| K[Compose]
    J -->|No| L[Gap Apply]
    L --> I
    K --> M[Bundle + Download]
```

### 3.7.2 Context and Data Flow Model

```mermaid
flowchart LR
    U[User Brief] --> RS[RunState]
    RS --> DP[DomainPack]
    DP --> RK[RAG Hits]
    RK --> CP[ContextPack]
    CP --> SS[StorySet]
    SS --> UX[UIUXPack]
    SS --> DV[DevPlan]
    UX --> QR[QualityReport]
    DV --> QR
    QR --> GR[GapReport]
    GR --> AR[Artifact Bundle]
```

### 3.7.3 Requirement Traceability Model (Conceptual)

Input Brief -> Domain Analysis -> Retrieved Evidence -> Context Pack -> User Stories -> Validation Report -> Final Bundle

This model ensures every major output can be traced to upstream evidence and transformation stage.

### 3.7.4 Decision Model (Validation Gate)

- If quality threshold met: proceed to Compose.
- If threshold not met: execute Gap Apply and re-validate.

This gate prevents low-quality outputs from being packaged as final results.

### 3.7.5 Stitch Integration Sequence Model

```mermaid
sequenceDiagram
    participant User
    participant UI as Frontend UI
    participant API as FastAPI Stitch Router
    participant MCP as Stitch MCP Service

    User->>UI: Click Generate High Fidelity Mockup
    UI->>API: POST /api/stitch/generate-screen
    API-->>UI: job_id, status=IN_PROGRESS
    API->>MCP: Background generate_screen_from_text
    loop every 10s
        UI->>API: GET /api/stitch/screen-status?job_id=...
        API-->>UI: IN_PROGRESS or COMPLETE
    end
    UI->>API: GET /api/stitch/proxy-image?url=...
    API-->>UI: image stream
```

### 3.7.6 Jira Export Sequence Model

```mermaid
sequenceDiagram
    participant User
    participant UI as Frontend UI
    participant API as Jira Integration API
    participant J as Jira Cloud
    participant DB as Run Storage

    User->>UI: Click Export User Stories to Jira
    UI->>API: POST /integrations/jira/pull/{run_id}
    API->>DB: Validate run eligibility and existing sync marker
    API->>J: Create issues for mapped stories
    J-->>API: issue keys and URLs
    API->>DB: Store jira_pull_report and jira_issue_mapping
    API-->>UI: created/skipped/failed summary
```

---

## 3.8 Conclusion

This chapter established the complete requirement baseline for AIMARES. The system requirements emphasize not only generation capability, but also determinism, traceability, quality control, and recoverability. The functional and non-functional requirements together define a production-like engineering discipline suitable for an academic FYP and future real-world extension.

The next chapter will use these requirements as design drivers for architecture, module interactions, data contracts, and implementation decisions.
