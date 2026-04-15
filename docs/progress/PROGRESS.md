# Project Progress & Current Structure

> **AIMARES** — AI-Assisted Multi-Agent Requirements Engineering System
>
> This document explains what has been built so far and how the pieces fit together.

---

## What is AIMARES?

AIMARES is a Final Year Project (FYP) that takes a high-level project brief (like "Hospital Management System") and automatically generates:

- **User Stories** (following INVEST criteria)
- **SRS Document** (IEEE-830 / ISO-29148 compliant)
- **NFRs** (Non-Functional Requirements)
- **API Specifications**
- **Traceability Matrix**
- **Quality Reports**

It uses **AI agents** working together in a **deterministic pipeline** to produce consistent, traceable outputs.

---

## 🚀 Current Status: ✅ L0-L6 + AF Integration Complete (Updated 2026-04-13)

**All Phases A → G DONE.** The full AF integration plan is implemented in code.

| Phase | Status | Description |
|-------|--------|-------------|
| **A** | ✅ Done | AF package, `GeminiChatClient`, runtime wrapper |
| **B** | ✅ Done | AF tools (rag, dda, validate, compose), role allowlists |
| **C** | ✅ Done | Quality gate middleware (vague language, token/latency metrics) |
| **D** | ✅ Done | SystemAnalyst pilot via AF ChatAgent (schema guard + retry) |
| **E** | ✅ Done | All 6 agents via AF (`AF_AGENTS_MODE=active`) |
| **F** | ✅ Done | Replay guard, crash recovery, AF session/thread DB persistence |
| **G** | ✅ Done | `run_config` fail-fast, manifest↔checksum consistency, 57 tests pass |
| **Post-G** | ✅ Done | Replay/Resume idx fix, crash run_id fix, AF ver fix, history cap |

### Key Metrics
- **57 tests passing** (40 base + 17 Phase G), 3 skipped (live-server only)
- **8-node deterministic workflow**: NodeA → NodeB → DDA → RAG → SA → BA → UIUX → LeadDev → Validate → GapApply → Compose
- **Run provenance**: every bundle carries provider, model, seed, temperature, AF version, middleware fingerprint
- **Crash recovery**: `CRASH_AFTER_NODE` + `/maf/resume/{run_id}` verified end-to-end
- **Replay**: `REPLAY_MODE=1` blocks AF/LLM calls, re-composes from checkpoint

See: [`docs/maf/PHASE-G-IMPLEMENTATION.md`](../maf/PHASE-G-IMPLEMENTATION.md)

---

## Phase 0 — Foundations Freeze ✅ COMPLETE (2026-02-01)

Before integrating Microsoft Agentic Framework (MAF), we locked all foundational contracts and hashing rules:

### ✅ Completed
- **Documentation** (5 files): RunContext spec, Hashing Rules, Prompts Plan, Decisions log, Summary
- **Code** (4 modules): Canonical contracts (21 schemas), Hashing utilities, MAF module structure
- **Prompts** (8 files, 39.8 KB): SystemAnalyst, BusinessAnalyst, Validator, Gap, UIUX, LeadDev, Policy, README
- **Decisions**: 8 architectural decisions locked and documented

### 📋 Key Decisions
- `run_id` as primary key everywhere (verified 325+ occurrences)
- Canonical JSON hashing with sorted keys
- Timestamps/metrics excluded from hashes
- 4 pinned versions per run (RAG, workflow, prompts, rules)
- Semantic story IDs (`story-001`, `story-002`, ...)
- Prompts in versioned directory (`apps/api/prompts/v1/`)
- **prompts_version (v1)**: `ed9a3d34...86de491c`

### 📊 By the Numbers
- **Documents**: 5 comprehensive specs (~6,000 words)
- **Code Lines**: 600+ lines
- **Contracts**: 21 Pydantic schemas
- **Hashing Functions**: 8 utilities
- **Agent Prompts**: 6 complete + 1 policy + 1 README

See: [`docs/maf/PHASE0_SUMMARY.md`](../maf/PHASE0_SUMMARY.md) for full details

---

## Current Project Structure

```
fyp-requirements-assistant/
│
├── 📁 apps/
│   │
│   ├── 📁 api/                              # Backend (FastAPI + Python)
│   │   ├── main.py                          # App entry + error handlers
│   │   ├── schemas.py                       # Pydantic models (Brief, Session, etc.)
│   │   ├── requirements.txt                 # Python dependencies
│   │   ├── Dockerfile                       # Container config
│   │   │
│   │   ├── 📁 routers/                      # API route handlers
│   │   │   ├── sessions.py                  # POST/GET /sessions + preview-dda
│   │   │   ├── dda.py                       # POST /dda/detect, /dda/prepare, GET /dda/ontology
│   │   │   ├── crew.py                      # POST /crew/run/{id}
│   │   │   ├── trace.py                     # GET /trace/{id}/stream (SSE)
│   │   │   └── download.py                  # GET /download/{id}
│   │   │
│   │   │   └── rag.py                       # GET /rag/ready, /rag/glossary/{domain}; POST /rag/search
│   │   │
│   │   ├── 📁 dda/                          # L1 — Domain-Driven Agent Subsystem
│   │   │   ├── __init__.py                  # Public exports
│   │   │   ├── models.py                    # BriefInput, DomainPack, AgentConfig, AgentKit
│   │   │   ├── detector.py                  # Rules-first domain & journey detection
│   │   │   ├── factory.py                   # Agent factory (builds DDAs from DomainPack)
│   │   │   ├── loaders.py                   # YAML/MD catalog & KP loaders
│   │   │   ├── trace.py                     # Trace event emission
│   │   │   ├── utils.py                     # Alias for loaders
│   │   │   │
│   │   │   ├── 📁 catalog/                  # Domain & journey YAML definitions
│   │   │   │   ├── domain_catalog.yaml      # Main domain definitions
│   │   │   │   ├── hospital_journeys.yaml   # Hospital journey mappings
│   │   │   │   ├── school_journeys.yaml     # School journey mappings
│   │   │   │   └── ecommerce_journeys.yaml  # E-commerce journey mappings
│   │   │   │
│   │   │   ├── 📁 ontology/                 # Domain ontology YAML files
│   │   │   │   ├── hospital-v1.yaml         # Hospital entities, roles, constraints
│   │   │   │   ├── school-v1.yaml           # School entities, roles, constraints
│   │   │   │   └── ecommerce-v1.yaml        # E-commerce entities, roles, constraints
│   │   │   │
│   │   │   └── 📁 kp/                       # Knowledge Packs (Markdown)
│   │   │       │
│   │   │       ├── hospital_kp_index.yaml   # Hospital KP index
│   │   │       ├── 📁 hospital/             # Hospital role KPs
│   │   │       │   ├── roles_patient.md     # Patient role knowledge
│   │   │       │   ├── roles_doctor.md      # Doctor role knowledge
│   │   │       │   ├── roles_clerk.md       # Clerk role knowledge
│   │   │       │   ├── roles_staff.md       # Staff role knowledge
│   │   │       │   ├── policies_privacy.md  # Privacy policies
│   │   │       │   └── policy_clinical_billing.md  # Clinical billing policies
│   │   │       │
│   │   │       ├── school_kp_index.yaml     # School KP index
│   │   │       ├── 📁 school/               # School role KPs
│   │   │       │   ├── roles_student.md     # Student role knowledge
│   │   │       │   ├── roles_teacher.md     # Teacher role knowledge
│   │   │       │   ├── roles_admin.md       # Admin role knowledge
│   │   │       │   └── policies_privacy.md  # Privacy policies
│   │   │       │
│   │   │       ├── ecommerce_kp_index.yaml  # E-commerce KP index
│   │   │       └── 📁 ecommerce/            # E-commerce role KPs
│   │   │           ├── roles_customer.md    # Customer role knowledge
│   │   │           ├── roles_seller.md      # Seller role knowledge
│   │   │           ├── roles_support.md     # Support role knowledge
│   │   │           └── policies_trust_safety.md  # Trust & safety policies
│   │   │
│   │   ├── 📁 rag/                          # L2 — RAG Subsystem
│   │   │   ├── __init__.py                  # Package init
│   │   │   ├── models.py                    # StoryDocRaw, StoryDocIndexed, search request/response
│   │   │   ├── glossary.py                  # Domain glossary loader + normalizer
│   │   │   ├── ingest.py                    # normalize → dedupe → embed → index → manifest
│   │   │   ├── index.py                     # FAISS loading + search
│   │   │   ├── manifest.py                  # Build deterministic manifest.json
│   │   │   │
│   │   │   ├── 📁 data/
│   │   │   │   └── 📁 hospital/
│   │   │   │       ├── stories.jsonl        # Domain stories corpus
│   │   │   │       └── domain-glossary.yaml # Terms, synonyms, stop-phrases
│   │   │   │
│   │   │   └── 📁 build/                    # RAG artifacts
│   │   │       ├── chunks.parquet           # Normalized chunks
│   │   │       ├── vectors.faiss            # FAISS FlatIP index
│   │   │       └── manifest.json            # Build manifest
│   │   │
│   │   ├── 📁 orchestrator/                 # L3 — Orchestrator Subsystem
│   │   │   ├── __init__.py                  # Package init
│   │   │   ├── client.py                    # ModelClient with GeminiBackend
│   │   │   ├── state.py                     # RunConfig, ContextPack, StorySet, SrsBundleLite
│   │   │   ├── runner.py                    # run_brief_pipeline (main L3+L4 pipeline)
│   │   │   ├── store.py                     # In-memory run state + trace queues
│   │   │   │
│   │   │   └── 📁 agents/
│   │   │       ├── __init__.py              # Agents package
│   │   │       ├── system_analyst.py        # SystemAnalystAgent
│   │   │       └── business_analyst.py      # BusinessAnalystAgent
│   │   │
│   │   ├── 📁 validate/                     # L4 — Quality & Governance Subsystem
│   │   │   ├── __init__.py                  # Package init
│   │   │   ├── models.py                    # StoryForValidation, QualityReport, GapReport, etc.
│   │   │   ├── rules.py                     # INVEST + ISO scoring engine
│   │   │   ├── ambiguity.py                 # Ambiguity detection
│   │   │   ├── dedupe.py                    # Story deduplication (embeddings + cosine)
│   │   │   └── coverage.py                  # Coverage auditing (journeys/roles/NFRs)
│   │   │
│   │   └── 📁 routers/                      # API route handlers
│   │       ├── sessions.py                  # POST/GET /sessions + preview-dda
│   │       ├── dda.py                       # POST /dda/detect, /dda/prepare, GET /dda/ontology
│   │       ├── crew.py                      # POST /crew/run/{id} (triggers L3+L4 pipeline)
│   │       ├── trace.py                     # GET /trace/{id}/stream (SSE)
│   │       ├── download.py                  # GET /download/{id} (bundle + quality/gap reports)
│   │       └── rag.py                       # GET /rag/ready, /rag/glossary/{domain}; POST /rag/search
│   │
│   │   └── 📁 tests/                        # L1 unit & integration tests
│   │       ├── __init__.py                  # Test package init
│   │       ├── test_dda_detector.py         # Domain/journey detector tests
│   │       ├── test_dda_factory.py          # Agent factory tests
│   │       └── test_dda_api.py              # API endpoint tests
│   │
│   └── 📁 ui/                               # Frontend (Next.js + React)
│       ├── package.json                     # Frontend dependencies
│       ├── tsconfig.json                    # TypeScript config
│       ├── next.config.ts                   # Next.js config
│       ├── postcss.config.mjs               # PostCSS config
│       ├── eslint.config.mjs                # ESLint config
│       ├── next-env.d.ts                    # Next.js type definitions
│       ├── Dockerfile                       # Container config
│       ├── README.md                        # Frontend readme
│       │
│       ├── 📁 public/                       # Static assets
│       │   ├── file.svg
│       │   ├── globe.svg
│       │   ├── next.svg
│       │   ├── vercel.svg
│       │   └── window.svg
│       │
│       └── 📁 src/
│           │
│           ├── 📁 app/                      # Next.js App Router
│           │   ├── favicon.ico              # Site favicon
│           │   ├── globals.css              # Global styles
│           │   ├── layout.tsx               # Root layout
│           │   ├── page.tsx                 # Brief form (enhanced UI with gradient, hero section)
│           │   │
│           │   ├── 📁 run/
│           │   │   └── 📁 [id]/
│           │   │       ├── page.tsx         # Run page (server component)
│           │   │       └── RunClient.tsx    # Live trace viewer with Quality/Gaps tabs
│           │   │
│           │   └── 📁 sessions/
│           │       └── 📁 [sessionId]/
│           │           ├── page.tsx         # Session detail page
│           │           └── DdaPreviewPanel.tsx  # DDA preview UI component
│           │
│           ├── 📁 components/
│           │   ├── QualityPanel.tsx         # L4 Quality report visualization (INVEST+ISO scores)
│           │   └── GapPanel.tsx             # L4 Gap report visualization (coverage+duplicates)
│           │
│           ├── 📁 hooks/
│           │   └── useEventSource.ts        # SSE hook with reconnect
│           │
│           ├── 📁 lib/
│           │   └── 📁 api/
│           │       └── dda.ts               # DDA API client functions
│           │
│           └── 📁 types/
│               ├── ddaPreview.ts            # DDA preview TypeScript types
│               ├── quality.ts               # Quality report types (L4)
│               └── gaps.ts                  # Gap report types (L4)
│   │   │   │       ├── stories.jsonl        # Domain stories corpus
│   │   │   │       └── domain-glossary.yaml # Terms, synonyms, stop-phrases
│   │   │   │
│   │   │   └── 📁 build/                    # RAG artifacts
│   │   │       ├── chunks.parquet           # Normalized chunks
│   │   │       ├── vectors.faiss            # FAISS FlatIP index
│   │   │       └── manifest.json            # Build manifest
│   │   └── 📁 tests/                        # L1 unit & integration tests
│   │       ├── __init__.py                  # Test package init
│   │       ├── test_dda_detector.py         # Domain/journey detector tests
│   │       ├── test_dda_factory.py          # Agent factory tests
│   │       └── test_dda_api.py              # API endpoint tests
│   │
│   └── 📁 ui/                               # Frontend (Next.js + React)
│       ├── package.json                     # Frontend dependencies
│       ├── tsconfig.json                    # TypeScript config
│       ├── next.config.ts                   # Next.js config
│       ├── postcss.config.mjs               # PostCSS config
│       ├── eslint.config.mjs                # ESLint config
│       ├── next-env.d.ts                    # Next.js type definitions
│       ├── Dockerfile                       # Container config
│       ├── README.md                        # Frontend readme
│       │
│       ├── 📁 public/                       # Static assets
│       │   ├── file.svg
│       │   ├── globe.svg
│       │   ├── next.svg
│       │   ├── vercel.svg
│       │   └── window.svg
│       │
│       └── 📁 src/
│           │
│           ├── 📁 app/                      # Next.js App Router
│           │   ├── favicon.ico              # Site favicon
│           │   ├── globals.css              # Global styles
│           │   ├── layout.tsx               # Root layout
│           │   ├── page.tsx                 # Brief form (domain, title, scope, constraints)
│           │   │
│           │   ├── 📁 run/
│           │   │   └── 📁 [id]/
│           │   │       ├── page.tsx         # Run page (server component)
│           │   │       └── RunClient.tsx    # Live trace viewer (client)
│           │   │
│           │   └── 📁 sessions/
│           │       └── 📁 [sessionId]/
│           │           ├── page.tsx         # Session detail page
│           │           └── DdaPreviewPanel.tsx  # DDA preview UI component
│           │
│           ├── 📁 hooks/
│           │   └── useEventSource.ts        # SSE hook with reconnect
│           │
│           ├── 📁 lib/
│           │   └── 📁 api/
│           │       └── dda.ts               # DDA API client functions
│           │
│           └── 📁 types/
│               └── ddaPreview.ts            # DDA preview TypeScript types
│
├── 📁 packages/
│   │
│   ├── 📁 contracts/                        # Shared types (Zod schemas)
│   │   ├── package.json                     # Package config
│   │   ├── tsconfig.json                    # TypeScript config
│   │   │
│   │   ├── 📁 src/
│   │   │   ├── index.ts                     # Re-exports all schemas
│   │   │   └── dda.ts                       # L1 contracts: BriefInput, DomainPack, AgentConfig, AgentKit
│   │   │
│   │   └── 📁 dist/                         # Compiled output
│   │       ├── index.js
│   │       ├── index.d.ts
│   │       ├── index.d.ts.map
│   │       ├── dda.js
│   │       ├── dda.d.ts
│   │       └── dda.d.ts.map
│   │
│   └── 📁 client/                           # Typed API client for UI
│       ├── package.json                     # Package config
│       ├── tsconfig.json                    # TypeScript config
│       │
│       ├── 📁 src/
│       │   ├── index.ts                     # Re-exports
│       │   └── api.ts                       # createSession, startRun, getBundleLinks, getSession
│       │
│       └── 📁 dist/                         # Compiled output
│           ├── index.js
│           ├── index.d.ts
│           ├── index.d.ts.map
│           ├── api.js
│           ├── api.d.ts
│           └── api.d.ts.map
│
├── 📁 docs/
│   ├── API.md                               # HTTP API specification
│   ├── L0-UI-GATEWAY.md                     # L0 implementation guide
│   │
│   └── 📁 layers/
│       ├── L1-DDA.md                        # L1 Domain-Driven Agent layer spec
│       ├── L1-domain-detection-refactor.md  # L1 dynamic domain detection refactor spec
│       └── L2-RAG.md                        # L2 RAG subsystem spec & implementation guide
│
├── 📄 README.md                             # Project overview
├── 📄 RULES.md                              # Engineering standards
├── 📁 docs/
│   ├── 📁 architecture/
│   │   └── ARCHITECTURE.md                  # Full system architecture (L0-L6)
│   ├── 📁 deployment/
│   │   └── DEPLOYMENT.md                    # Railway + Vercel deployment guide
│   └── 📁 progress/
│       └── PROGRESS.md                      # This file
├── 📄 docker-compose.yml                    # Multi-container orchestration
├── 📄 package.json                          # Root workspace config
├── 📄 tsconfig.json                         # Root TypeScript config
├── 📄 pnpm-workspace.yaml                   # pnpm monorepo config
└── 📄 pnpm-lock.yaml                        # Dependency lockfile
```

---

## What Has Been Built So Far

### ✅ Phase 1: Project Foundation (COMPLETE)

| Item | Status | Description |
|------|--------|-------------|
| Monorepo Setup | ✅ | pnpm workspaces with `apps/` and `packages/` |
| Documentation | ✅ | README, ARCHITECTURE, RULES, API spec |
| Docker Setup | ✅ | docker-compose.yml for API + UI |
| Data Contracts (v1) | ✅ | Canonical JSON schemas for Story, NFR, API, TraceEvent, etc. |
| Provider-Agnostic LLM | ✅ | ModelClient abstraction (Gemini default, OpenAI/DeepSeek future) |

### ✅ Phase 2: L0 — UI & API Gateway (COMPLETE)

| Item | Status | Description |
|------|--------|-------------|
| **Shared Contracts** | ✅ | `@aimares/contracts` — Zod schemas for Brief, Session, TraceEvent, BundleLinks, Error/Ok envelopes |
| **API Client** | ✅ | `@aimares/client` — createSession, startRun, getBundleLinks, getSession |
| **FastAPI Routers** | ✅ | `/sessions`, `/crew/run`, `/trace/stream`, `/download` |
| **Error Envelopes** | ✅ | Global exception handler + ValidationError → `VALIDATION_ERROR` |
| **Brief Screen** | ✅ | domain_hint select, title, scope, constraints chips, Zod validation |
| **Progress Screen** | ✅ | Live trace list, status banner (🟡/🟢), artifact links |
| **SSE Hook** | ✅ | `useEventSource` — simple event accumulator, closes on stream end |
| **CORS** | ✅ | Configured for localhost:3000 |

**L0 Definition of Done:**
- ✅ All endpoints return schema-valid payloads with `ok` envelope
- ✅ SSE trace streams 12 events then closes cleanly
- ✅ Brief → Trace → Downloads happy path functional
- ✅ Artifacts fetched automatically when stream completes

### ✅ Phase 3a: L1 — Domain-Driven Agent Layer (COMPLETE)

| Item | Status | Description |
|------|--------|-------------|
| **L1 Contracts** | ✅ | `BriefInput`, `DomainPack`, `AgentConfig`, `AgentKit` (Python + TypeScript) |
| **Domain Catalog** | ✅ | YAML definitions for Hospital, School, E-commerce domains |
| **Journey Catalogs** | ✅ | Verb-based journey detection (OPD, Labs, IPD, Billing, etc.) |
| **Ontology Store** | ✅ | Entities, roles, constraints per domain (v1) |
| **Knowledge Packs** | ✅ | Role-based markdown KPs for all 3 domains |
| **Domain Detector** | ✅ | Rules-first keyword matching, deterministic scoring |
| **Journey Detector** | ✅ | Verb matching for journey selection |
| **Agent Factory** | ✅ | Builds domain-specific DDAs with personas, goals, guardrails, KP bindings |
| **L1 API Endpoints** | ✅ | `POST /dda/detect`, `POST /dda/prepare`, `GET /dda/ontology` |
| **Session Preview** | ✅ | `POST /sessions/{id}/preview-dda` |
| **Trace Events** | ✅ | Lightweight trace emission for detection and factory |
| **Unit Tests** | ✅ | 24 tests covering detector, factory, API (determinism verified) |
| **UI Integration** | ✅ | DDA Preview panel at `/sessions/demo` |

**L1 Definition of Done:**
- ✅ Rules-first domain detection (no LLM in v1)
- ✅ Hospital → 4 DDAs (Patient, Doctor, Clerk, Staff)
- ✅ School → 3 DDAs (Student, Teacher, SchoolAdmin)
- ✅ E-commerce → 3 DDAs (Customer, Seller, Support)
- ✅ Same input → identical output (determinism verified)
- ✅ All outputs include `version` field
- ✅ Trace events emitted for key decisions

### ✅ Phase 3b: L3 Orchestrator MVP (COMPLETE)

| Item | Status | Description |
|------|--------|-------------|
| **LLM Client** | ✅ | ModelClient with GeminiBackend (gemini-2.5-flash, deterministic config) |
| **RAG System (L2)** | ✅ | FAISS + sentence-transformers for semantic search, domain-filtered retrieval |
| **Orchestrator (L3)** | ✅ | Two-agent pipeline (SystemAnalyst → BusinessAnalyst) with RAG integration |
| **State Models** | ✅ | RunConfig, ContextPack, StorySet, SrsBundleLite (Pydantic) |
| **Core Agents** | ✅ | SystemAnalystAgent (Brief→ContextPack), BusinessAnalystAgent (Context→Stories) |
| **Pipeline Runner** | ✅ | `run_brief_pipeline` integrating L1 (DDA) + L2 (RAG) + L3 (agents) |
| **Run Store** | ✅ | In-memory dictionaries with asyncio.Queue for trace events |
| **API Integration** | ✅ | `/crew/run/{id}` triggers background task, `/trace/{id}/stream` SSE, `/download/{id}/info` |
| **Trace Enrichment** | ✅ | All events include `message` field + structured data (DDA preview, RAG snippets, story samples) |
| **UI Enhancement** | ✅ | Card-based trace display with expandable details, color-coded agents, gradient backgrounds |
| Quality Engine (L4) | ✅ | INVEST scoring, dedupe, coverage (integrated into orchestrator pipeline) |
| Artifact Composer (L5) | ✅ | SRS, Stories, Traceability, API Spec, Manifest, Bundle ZIP generation |
| Storage (L6) | 🔲 | PostgreSQL, FAISS persistence |

---

## How the Current Code Works

### 1. Frontend Flow

```
User opens localhost:3000
        │
        ▼
┌─────────────────────────────┐
│  Brief Page (page.tsx)      │
│  - Domain hint (select)     │
│  - Title input              │
│  - Scope textarea           │
│  - Constraints (chips)      │
│  - "Run" button             │
└─────────────────────────────┘
        │
        │ User clicks "Run"
        ▼
POST /sessions → creates session_id
POST /crew/run/{id} → starts run
        │
        ▼
Redirect to /run/{session_id}
        │
        ▼
┌─────────────────────────────┐
│  Run Page (RunClient.tsx)   │
│  - Live trace viewer (SSE)  │
│  - Status: 🟡/🟢/🔴         │
│  - Artifact download links  │
└─────────────────────────────┘
```

### 2. Backend Endpoints (L0)

| Endpoint | Method | What It Does |
|----------|--------|--------------|
| `/health` | GET | Health check |
| `/sessions/` | POST | Creates a new session (returns session_id) |
| `/sessions/{id}` | GET | Get session status |
| `/crew/run/{id}` | POST | Start a run for session |
| `/trace/{id}/stream` | GET | SSE stream of trace events |
| `/download/{id}` | GET | Returns bundle download URLs |

### 3. SSE (Server-Sent Events) Explained

The backend sends real-time updates to the frontend:

```
Backend                          Frontend
   │                                │
   │  ──── SSE Connection ────►     │
   │                                │
   │  event: trace                  │
   │  data: {"agent": "SA", ...}    │
   │  ◄─────────────────────────    │
   │                                │
   │  event: trace                  │
   │  data: {"agent": "BA", ...}    │
   │  ◄─────────────────────────    │
   │                                │
```

**Current Implementation (L0 Stub):**

```python
# Backend sends 12 events then stops
while idx < 12:
    payload = {
        "idx": idx,
        "ts": datetime.now(timezone.utc).isoformat(),
        "agent": "SystemAnalyst" if idx < 6 else "BusinessAnalyst",
        "type": "info",
        "data": {"msg": f"step {idx}"}
    }
    yield f"event: trace\ndata: {json.dumps(payload)}\n\n"
    idx += 1
    await asyncio.sleep(0.5)
```

```typescript
// Frontend accumulates events, closes on stream end
const es = new EventSource(url);
es.addEventListener("trace", (e) => {
  setEvents(prev => [...prev, JSON.parse(e.data)]);
});
es.onerror = () => es.close(); // no reconnect for L0
```

---

## Architecture Layers (Quick Reference)

| Layer | Name | Purpose | Status |
|-------|------|---------|--------|
| L0 | Input & Presentation | UI + API Gateway | ✅ Complete |
| L1 | DDA Subsystem | Domain detection, agent building | ✅ Complete (v1: rules-only) |
| L2 | RAG Subsystem | Knowledge retrieval | ✅ Complete |
| L3 | Orchestration | Multi-agent pipeline | ✅ Complete |
| L4 | Quality & Governance | INVEST scoring, validation | ✅ Complete (Phase 4) |
| L5 | Artifact Composer | SRS, Stories, Matrix, API Spec, Bundle | ✅ Complete (Phase 6) |
| L6 | Storage & Ops | PostgreSQL, FAISS, exports | 🔲 |

---

## Key Concepts to Understand

### 1. Determinism

> Same input → Same output, every time.

We achieve this through:
- Fixed random `SEED`
- Low `temperature` (0.0-0.2) for LLM calls
- JSON-only outputs
- Strict agent execution order

### 2. Multi-Agent Pipeline

```
Brief → SystemAnalyst → BusinessAnalyst → UIUX → LeadDev → Validator → GapFinder → Composer → SRS Bundle
```

Each agent has:
- A specific role
- Input from previous agent
- JSON output schema
- Trace event logging

### 3. Trace Events

Every action is logged:

```json
{
  "event_id": "uuid",
  "agent": "BusinessAnalyst",
  "type": "stories_generated",
  "timestamp": "2025-12-04T21:03:10Z",
  "payload": { "story_count": 12 }
}
```

This makes the system:
- Debuggable
- Explainable
- Reproducible

### 4. RAG (Retrieval-Augmented Generation)

Instead of relying only on LLM knowledge, we:
1. Store domain documents (SRS templates, examples)
2. Embed them into vectors
3. Search for relevant context before generating

```
Brief: "Hospital system"
    │
    ▼
RAG Search → "Here are similar hospital SRS examples..."
    │
    ▼
LLM + Context → Better, grounded output
```

---

## Tech Stack Summary

| Component | Technology |
|-----------|------------|
| Frontend | Next.js 16, React 19, TypeScript, Tailwind CSS 4 |
| Backend | FastAPI, Python, Pydantic, Uvicorn |
| LLM | Gemini API (via abstracted client) |
| Vector DB | FAISS |
| Database | PostgreSQL (planned) |
| Package Manager | pnpm (monorepo) |
| Containers | Docker, Docker Compose |

---

## How to Run the Project

### Option 1: Docker (Recommended)

```bash
docker-compose up --build
```

- UI: http://localhost:3000
- API: http://localhost:8000

### Option 2: Local Development

**Terminal 1 — Backend:**
```bash
cd apps/api
.venv\Scripts\activate
pip install -r requirements.txt
.venv\Scripts\python.exe -m uvicorn main:app --reload --port 8000
```

**Terminal 2 — Frontend:**
```bash
pnpm install
pnpm dev
```

---

## Next Steps (Roadmap)

### Immediate (Week 1-2)
1. [x] ~~Set up Gemini API client wrapper~~ (deferred to L3)
2. [x] ~~Implement Domain Parser (L1)~~ ✅ Done
3. [x] ~~Create basic RAG with FAISS (L2)~~ ✅ Done
4. [x] ~~Build first agent: SystemAnalyst~~ ✅ Done

### Short-term (Week 3-4)
5. [x] ~~Implement remaining core agents (BA, UIUX, LeadDev)~~ ✅ Done (SA + BA)
6. [x] ~~Add Validator with INVEST scoring (L4)~~ ✅ Done
7. [x] ~~Build Artifact Composer (L5)~~ ✅ Done

### Medium-term (Week 5–6)
8. [x] ~~Add PostgreSQL storage (L6)~~ ✅ Done
9. [x] ~~Implement full SRS bundle generation~~ ✅ Done
10. [x] ~~AF Integration (Phases A–G)~~ ✅ Done (2026-02-25)

---


## Documentation Index

| File | Purpose |
|------|---------|
| `README.md` | Project overview, quick start |
| `docs/architecture/ARCHITECTURE.md` | Full system design (1200+ lines) |
| `RULES.md` | Engineering standards |
| `docs/deployment/DEPLOYMENT.md` | Railway + Vercel deployment guide |
| `docs/API.md` | HTTP API specification |
| `docs/L0-UI-GATEWAY.md` | Layer 0 implementation guide (UI & API Gateway) |
| `docs/layers/L1-DDA.md` | Layer 1 DDA subsystem spec & implementation guide |
| `docs/layers/L1-domain-detection-refactor.md` | L1 dynamic domain detection refactor spec |
| `docs/layers/L2-RAG.md` | Layer 2 RAG subsystem spec |
| `docs/layers/L3-MVP-Orchestrator.md` | Layer 3 orchestrator spec |
| `docs/layers/L4-QUALITY.md` | Layer 4 quality & governance spec |
| `docs/phases/phase4/PHASE4-IMPLEMENTATION.md` | L4 backend implementation guide |
| `docs/layers/L4-UI-INTEGRATION.md` | L4 frontend integration guide |
| `docs/layers/L5-COMPOSER.md` | Layer 5 artifact composer spec & implementation guide |
| `docs/progress/PROGRESS.md` | This file — current state |

---

## Questions for Teaching/Demo

1. **What problem does AIMARES solve?**
   - Manual requirements engineering is slow and error-prone
   - AI agents can help generate consistent, traceable requirements

2. **Why deterministic?**
   - Same brief should produce same SRS
   - Makes debugging possible
   - Enables snapshot testing

3. **Why multi-agent vs single LLM call?**
   - Separation of concerns
   - Each agent is an expert in one area
   - Traceable intermediate outputs

4. **What's the role of RAG?**
   - Grounds LLM outputs in real domain knowledge
   - Improves accuracy and relevance

5. **How does SSE work?**
   - Server pushes events to browser
   - No polling needed
   - Real-time trace visualization

---

## Decision Log

| Date | Task | Status | Blockers | Next Action | Decision |
|------|------|--------|----------|-------------|----------|
| 2025-12-04 | Monorepo setup | ✅ Done | — | — | pnpm workspaces chosen for simplicity |
| 2025-12-04 | Add canonical data contracts | ✅ Done | — | Update API.md | Pinned minimal schema v1 |
| 2025-12-04 | Provider-agnostic LLM | ✅ Done | — | Implement GeminiClient | ModelClient interface defined |
| 2025-12-04 | API response contracts | ✅ Done | — | — | Standardized `ok` envelope |
| 2025-12-04 | Determinism rules | ✅ Done | — | — | temp=0.0, seed=42, JSON-only |
| 2025-12-04 | Orchestrator failure modes | ✅ Done | — | — | Retry once then abort pattern |
| 2025-12-04 | Deployment guide | ✅ Done | — | — | Railway + Vercel architecture |
| 2025-12-06 | L0 UI & API Gateway | ✅ Done | — | Start L1 | Full implementation per L0-UI-GATEWAY.md |
| 2025-12-06 | L1 DDA Subsystem | ✅ Done | — | Start L2 | Rules-first detection, 3 domains (Hospital/School/E-commerce), 10 DDAs total, trace events |
| 2025-12-08 | L1 detection + UI enhancements | ✅ Done | — | Begin L2 (RAG) | Trace payload expanded (IDs, names, journey); UI brief domain becomes optional override with auto-detect default; preview banner shows domain, confidence, journey, rationale; all tests passing (24) |
| 2025-12-08 | L2 RAG Subsystem | ✅ Done | — | Begin L3 | FAISS vector search, sentence-transformers embeddings, domain-filtered retrieval, glossary normalization |
| 2025-12-08 | L3 Orchestrator MVP | ✅ Done | — | Begin L4 | Two-agent pipeline (SystemAnalyst → BusinessAnalyst), ModelClient with Gemini, RAG integration, enriched trace events with 0.2s delays, UI enhancements (home + run pages) |
| 2025-12-13 | Zod v4 migration fix | ✅ Done | — | — | Fixed `z.record()` syntax in contracts package (now requires two args: `z.record(z.string(), z.unknown())`), rebuilt TypeScript definitions |
| 2025-12-13 | L4 Quality & Governance | ✅ Done | — | Begin L5 | **COMPLETE**: INVEST + ISO scoring, ambiguity detection, deduplication (embeddings + cosine similarity), coverage auditing (journeys/roles/NFRs), integrated into orchestrator pipeline, `/download/{id}/info` endpoint extended, UI with Quality+Gaps tabs, improved readability (better contrast, larger text), all field mismatches fixed (roles_covered/roles_missing, type/id, story_qualities/ambiguities), domain normalization handles "Hospital Management" → "hospital", 29 unit tests passing |
| 2025-12-15 | L5 Artifact Composer | ✅ Done | — | Begin L6 | **COMPLETE**: SRS (IEEE-830 structure with Introduction, Overall Description, Functional Requirements, Quality Summary, Gaps, Appendix), story exports (stories.json, stories.md with journey grouping), traceability matrix (traceability.csv with story ↔ persona ↔ journey ↔ NFR ↔ AC mapping), API specification (api_spec.md with inferred REST endpoints), bundle manifest (manifest.json with artifact metadata and SHA-256 hashes), ZIP packaging (bundle.zip), all artifacts exposed via `/download/{id}/info` and `/download/{id}/artifact/{name}`, deterministic generation (same input = same output), 19 unit tests passing (stories, SRS, traceability, API spec, bundle) |
| 2026-01-28 | L6 Phase 5 Step 4 | ✅ Done | torch DLL | — | **COMPLETE**: FAISS offline builder with versioned output (`hospital/1.0.0/20260127-223309`), RAG manifest schema v1 with full provenance, `runs.rag_manifest_hash` column for run pinning, `RagIndexLoader` with manifest verification, `/rag/ready` returns index identity, `/version` endpoint added, runner auto-pins manifest hash, all acceptance tests (G/H/I) passing. Fixed torch 2.4.0 for Windows. |
| 2026-02-01 | MAF Phase 0 | ✅ Done | — | — | **COMPLETE**: Foundations freeze — 21 Pydantic schemas, 8 hashing utilities, 6 agent prompts, 8 architectural decisions locked. prompts_version pinned. |
| 2026-02-01 | MAF Phases 1–4 | ✅ Done | — | — | **COMPLETE**: MAF runner skeleton, RunState contracts, checkpoint/hash/persist layer, Phase 7 thread audit system. SQLAlchemy models extended with `agent_messages`, `run_checkpoints`. |
| 2026-02-15 | MAF Phase 5 (Core Agents MVP) | ✅ Done | — | — | **COMPLETE**: 8-node deterministic workflow (NodeA→NodeB→DDA→RAG→SA→BA→UIUX→LeadDev→Validate→GapApply→Compose). All agents produce real LLM output. 40 tests passing. |
| 2026-02-20 | AF Phase A | ✅ Done | — | — | **COMPLETE**: AF package installed, `GeminiChatClient` extending `BaseChatClient`, `af/runtime.py` with `get_agent()`/`run_agent()`, boundary folder structure. |
| 2026-02-20 | AF Phase B | ✅ Done | — | — | **COMPLETE**: AF tool declarations for rag, dda, validate, compose. `policies.py` with `ROLE_ALLOWLISTS` hard gate before every agent run. |
| 2026-02-21 | AF Phase C | ✅ Done | — | — | **COMPLETE**: Quality gate middleware (`af/middleware/quality_gate.py`), vague language detection, token/latency metrics in `af.quality_gate` trace events. |
| 2026-02-21 | AF Phase D | ✅ Done | — | — | **COMPLETE**: SystemAnalyst pilot via AF `ChatAgent` with schema guard (`_schema_guard.py`) and JSON retry loop. Shadow comparison with native output. |
| 2026-02-22 | AF Phase E | ✅ Done | — | — | **COMPLETE**: All 6 agents (SA, BA, UIUX, LeadDev, Validator, Gap) dispatched via `af/runner.py` `run_node()`. `AF_AGENTS_MODE=active` makes AF canonical. |
| 2026-02-22 | AF Phase F | ✅ Done | — | — | **COMPLETE**: `REPLAY_MODE=1` guard in `af/runner.py`, `/maf/replay/{run_id}`, `/maf/resume/{run_id}`, AF `session_id`/`thread_id` persisted to `sessions` table, crash recovery verified. |
| 2026-02-22 | AF Phase G | ✅ Done | — | — | **COMPLETE**: `build_run_config()` fail-fast, `_compute_middleware_version()` SHA-256 fingerprint, `assert_manifest_checksums_consistent()`, `RunConfig` fields, 17 new unit tests → 57 total passing. |
| 2026-02-25 | Post-G Fix 1 | ✅ Done | — | — | **COMPLETE**: `UniqueViolation idx=0` on replay/resume after server restart — added `seed_trace_idx_from_db()` to `orchestrator/store.py`, called in both replay and resume endpoints. |
| 2026-02-25 | Post-G Fix 2 | ✅ Done | — | — | **COMPLETE**: `/maf/hello` returned generic 500 on crash discarding `run_id` — now returns `JSONResponse(500)` with `run_id` and `session_id` so caller can immediately call `/maf/resume`. |
| 2026-02-25 | Post-G Fix 3 | ✅ Done | — | — | **COMPLETE**: `run_config.agent_framework_version` was `"unknown"` — fixed multi-dist pkg lookup in `compose.py` to match `bundle_manifest.py`'s `_agent_framework_version()`. |
| 2026-02-25 | AF History Cap | ✅ Done | — | — | **COMPLETE**: Added `_cap_message_history()` to `af/runtime.py` — hard cap (default 18 msgs) pins system+last-user+last-assistant+tail, fills remaining slots from recent end. `AF_MAX_HISTORY_MESSAGES` / `AF_HISTORY_KEEP_TAIL` env vars. |
| 2026-04-13 | Docs Reorganization + Architecture Cleanup | ✅ Done | — | — | **COMPLETE**: Root markdown files moved to `docs/*` hierarchy, cross-references updated to new paths, and `docs/architecture/ARCHITECTURE.md` cleaned (duplicate AF block removed while preserving in-depth details). |


---

## Pre-Coding Checklist

> **All items must be checked before implementation can begin.**

### 1. Canonical JSON Data Contracts

- [x] Story
- [x] NFR
- [x] API
- [x] TraceEvent
- [x] QualityReport
- [x] GapReport
- [x] AgentConfig

### 2. API Contracts

- [x] Sessions endpoints
- [x] Crew/Run workflow
- [x] SSE trace stream
- [x] Download bundle
- [x] Error envelope

### 3. Orchestrator Rules

- [x] Deterministic sequence (L3)
- [x] Persona merge rules
- [x] Failure mode table
- [x] Model router (cheap + review)

### 4. Developer Experience

- [x] Quick Start guide
- [x] Golden session test
- [x] Documentation index

---

## Implementation Notes

### Response Format Choice

Use the **simplified `ok` envelope** (not `success + data + meta`):

```json
// Success
{ "ok": true, "data": { "session_id": "uuid", "status": "idle" } }

// Error
{ "ok": false, "error": { "code": "VALIDATION_ERROR", "message": "...", "details": {} } }
```

### Database Strategy

Start with **in-memory or SQLite** while wiring the orchestrator. Plug in **Postgres + Alembic** later.

| Phase | Storage |
|-------|---------|
| Dev/Prototype | In-memory dict or SQLite |
| Integration | PostgreSQL + Alembic migrations |

---

## Status: L0-L6 Complete + AF A-G Complete

### L0 (UI & API Gateway) ✅
- ✅ Shared contracts (`@aimares/contracts`)
- ✅ Typed API client (`@aimares/client`)
- ✅ FastAPI with all L0 routers
- ✅ Next.js UI with brief form + run viewer
- ✅ SSE streaming (12 events, clean close)
- ✅ Error envelopes (VALIDATION_ERROR, INTERNAL_ERROR)

### L1 (Domain-Driven Agent Layer) ✅
- ✅ L1 contracts in Python (Pydantic) and TypeScript (Zod)
- ✅ Rules-first domain detection (keyword matching, no LLM)
- ✅ Journey detection via verb matching
- ✅ 3 domains: Hospital (4 DDAs), School (3 DDAs), E-commerce (3 DDAs)
- ✅ Ontology + Knowledge Packs for all domains
- ✅ FastAPI endpoints: `/dda/detect`, `/dda/prepare`, `/dda/ontology`
- ✅ Session preview: `/sessions/{id}/preview-dda`
- ✅ Trace event emission for observability
- ✅ 24 unit + integration tests (determinism verified)
- ✅ UI preview panel at `/sessions/demo`

### L2 (RAG Subsystem) ✅
- ✅ Dependencies added: `faiss-cpu`, `pandas`, `pyarrow`, `sentence-transformers`
- ✅ Data layout: `apps/api/rag/data/hospital/{stories.jsonl, domain-glossary.yaml}`
- ✅ Ingest pipeline: normalize → dedupe (SHA256) → embed (MiniLM) → index (FAISS FlatIP) → manifest
- ✅ Artifacts generated: `apps/api/rag/build/{chunks.parquet, vectors.faiss, manifest.json}`
- ✅ API endpoints:
   - `GET /rag/ready` — returns ready when artifacts load
   - `GET /rag/glossary/{domain}` — domain-scoped glossary
   - `POST /rag/search` — semantic retrieval with hard domain filters
- ✅ Router wiring: `app.include_router(rag.router, prefix="/rag", tags=["rag"])`
- ✅ Verified via Postman: all three endpoints return 200
- ✅ Determinism: stable manifest fields, consistent hit ordering for same query

### L3 (Orchestrator MVP) ✅
- ✅ **ModelClient**: Abstraction layer with GeminiBackend (gemini-2.5-flash, temp=0.0, seed=42)
- ✅ **State Models**: RunConfig, ContextPack, StorySet, SrsBundleLite with Pydantic validation
- ✅ **SystemAnalystAgent**: Generates ContextPack from Brief + DomainPack + AgentKit + RAG hits
- ✅ **BusinessAnalystAgent**: Generates StorySet (canonical Story v1) from ContextPack
- ✅ **Pipeline Runner**: `run_brief_pipeline` sequence:
   1. L1: `prepare_agentkit(brief)` → AgentKit + DomainPack
   2. L2: `rag_search(domain, brief.scope)` → top 8 similar stories
   3. L3a: SystemAnalyst → ContextPack (goals, personas, journeys, risks, assumptions)
   4. L3b: BusinessAnalyst → StorySet (≤10 stories for MVP)
   5. Compose SrsBundleLite (domain, summary, stats, stories)
- ✅ **Run Store**: In-memory (RUN_STATUS, RUN_RESULTS, RUN_ERRORS) + asyncio.Queue for trace
- ✅ **API Integration**:
   - `POST /crew/run/{id}` — triggers background L3 pipeline
   - `GET /trace/{id}/stream` — SSE streaming from trace queue
   - `GET /download/{id}/info` — returns bundle metadata + URLs
- ✅ **Trace Enrichment**: All events include `message` field + structured preview data:
   - `domain_detected`: domain, journey, confidence
   - `agent_kit_built`: DDA preview (roles, goals, journey)
   - `rag_hits_retrieved`: top 3 snippets with scores
   - `context_assembled`: brief excerpt + RAG snippets (SystemAgent event)
   - `context_pack_generated`: goals, personas, journeys
   - `stories_generated`: top 3 full stories with acceptance criteria
- ✅ **Import Fixes**: All modules use relative imports (from dda.*, from rag.*, from orchestrator.*)
- ✅ **RAG Domain Mapping**: `_normalize_domain_for_rag()` maps "Hospital Management" → "hospital"
- ✅ **Session Sync**: Orchestrator updates both run status and session status
- ✅ **0.2s Delays**: Added `asyncio.sleep(0.2)` after each trace for live UI feel
- ✅ **UI Enhancements**:
   - **Home Page**: Gradient background, hero section, enhanced form inputs, info cards
   - **Run Page**: Color-coded agent cards, expandable JSON details, dark theme for code
   - **Status Indicators**: Animated badges (pulsing dot when running, checkmark when done)
   - **Artifacts Grid**: Icon-based cards with hover effects

### L4 (Quality & Governance Layer) ✅ COMPLETE
- ✅ **Phase 4.0-4.2**: Backend implementation complete
  - INVEST scoring (Independent, Negotiable, Valuable, Estimable, Small, Testable)
  - ISO-29148 scoring (Necessary, Unambiguous, Verifiable, Achievable, Traceable)
  - Ambiguity detection with suggestions
  - Story deduplication using sentence embeddings + cosine similarity
  - Coverage auditing: journeys, roles, NFR categories
  - Models: `StoryForValidation`, `QualityReport`, `GapReport`, `CoverageSummary`
- ✅ **Phase 4.3**: API Layer
  - Extended `/download/{id}/info` endpoint to return `quality_report` and `gap_report`
  - Proper model serialization with `model_dump()`
- ✅ **Phase 4.4**: Frontend Integration
  - TypeScript interfaces: `quality.ts`, `gaps.ts`
  - `QualityPanel` component: Global summary, per-story INVEST+ISO scores, ambiguities
  - `GapPanel` component: Coverage summary (journeys/roles/NFRs), gap items, duplicates
  - Three-tab navigation: Trace | Quality | Gaps
  - Improved UI: Better contrast, larger text, color-coded badges, clear visual hierarchy
- ✅ **Bug Fixes Applied**:
  - Fixed `_to_story_for_validation()` field mapping with defensive `getattr()`
  - Fixed `aggregate_scores()` to accept single objects (not just lists)
  - Fixed model field mismatches: `StoryQuality`, `GlobalQualitySummary`, `QualityReport`, `CoverageResult`
  - Fixed frontend interfaces: `roles_covered`/`roles_missing` (not personas), `type`/`id` (not gap_type/gap_id)
  - Fixed domain normalization: "Hospital Management" → "hospital" in loaders
  - Fixed `compute_coverage()` to extract domain from `ontology_ref` parameter
  - Removed async complexity from `_run_quality_and_gaps()` helper
- ✅ **Testing**: 29 unit tests passing
- ✅ **Documentation**: `docs/layers/L4-QUALITY.md`, `docs/phases/phase4/PHASE4-IMPLEMENTATION.md`, `docs/layers/L4-UI-INTEGRATION.md`

**🎉 L4 is fully operational!** Pipeline now runs: L1 (DDA) → L2 (RAG) → L3 (Orchestrator) → L4 (Quality + Governance)

---

## ✅ L5 (Artifact Composer) — COMPLETE

**Implementation Status:**
- ✅ **Module**: `apps/api/composer/` with 9 files (models, stories, srs, traceability, api_spec, trace_log, bundle, utils, __init__)
- ✅ **Artifacts Generated** (up to 9 total):
  - `stories.json` — Canonical story export with deterministic ordering (journey → title → id)
  - `stories.md` — Human-readable Markdown grouped by journey
  - `srs.md` — IEEE-830 SRS document (Introduction, Overall Description, Functional Requirements, Quality Summary, Gaps, Appendix)
  - `traceability.csv` — CSV matrix linking story_id ↔ persona ↔ journey ↔ NFR tags ↔ acceptance criteria
  - `api_spec.md` — Draft REST API specification inferred from story verbs (GET, POST, PATCH, DELETE)
  - `quality.json` — L4 quality metrics and validation results
  - `trace.jsonl` — Complete pipeline execution trace in JSON Lines format (1 event per line)
  - `manifest.json` — Artifact manifest with metadata, sizes, and SHA-256 hashes
  - `bundle.zip` — Complete ZIP archive of all artifacts
- ✅ **API Integration**:
  - `GET /download/{id}/info` — Returns artifact list with URLs + compatibility dict
  - `GET /download/{id}/artifact/{name}` — Downloads individual artifacts
- ✅ **Determinism**: All generators use stable sorting (journey/title/id), fixed field order in CSV, alphabetical resource ordering, chronological trace events
- ✅ **Testing**: 23 unit tests passing (4 stories + 9 trace/api + 6 bundle + 4 trace_log)
- ✅ **Documentation**: `L5-COMPOSER.md` with complete implementation guide

**🎉 L5 is fully operational!** Pipeline now runs: L1 (DDA) → L2 (RAG) → L3 (Orchestrator) → L4 (Quality + Governance) → L5 (Artifact Composer)

---

## ✅ L6 (Storage & Ops) — PHASE 4 COMPLETE

### Database Foundation
- ✅ PostgreSQL connection via Supabase (transaction mode pooler, port 6543)
- ✅ 4 core tables: `sessions`, `runs`, `trace_events`, `artifacts`
- ✅ Alembic migration applied: `09fbe9e74b34_init_l6_schema.py`
- ✅ SQLAlchemy 2.0+ models with proper foreign key relationships

### Object Storage
- ✅ Supabase Storage integration with `exports` bucket
- ✅ Storage adapter pattern (`StorageAdapter` → `SupabaseStorage`)
- ✅ Artifact upload with SHA-256 checksums
- ✅ Signed URL generation (3600s expiry)

### Artifact Persistence
- ✅ 6 artifact types persisted per run:
  - `stories_md` — User stories in markdown
  - `srs_md` — Software requirements specification
  - `quality_json` — Quality assessment report
  - `gaps_json` — Gap analysis report
  - `trace_jsonl` — Execution trace log
  - `bundle_zip` — Complete artifact bundle
- ✅ Two-step process: upload to storage → create DB record
- ✅ Graceful degradation: pipeline completes even if storage fails

### Trace Persistence (Triple-Write Strategy)
- ✅ Database: `trace_events` table with agent/type/data columns
- ✅ File: JSONL file in `rag/build/sessions/{session_id}/trace.jsonl`
- ✅ SSE: Real-time streaming to UI during execution

### Download Endpoints
- ✅ `GET /download/{session_id}` — Returns signed URLs for all artifacts
- ✅ `GET /download/{session_id}/info` — Extended metadata with quality/gap reports
- ✅ CORS configured for Next.js frontend (`http://localhost:3000`)

### Configuration
- ✅ Environment variables in `apps/api/.env`:
  - `DATABASE_URL` (Supabase pooler connection string)
  - `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`, `SUPABASE_BUCKET`
  - `SIGNED_URL_EXPIRES_SECONDS=3600`
- ✅ Settings loader updated to read from `apps/api/.env`

### Testing
- ✅ Database connection validated (PostgreSQL 17.6)
- ✅ Storage upload/download tested
- ✅ End-to-end pipeline tested via UI
- ✅ All 6 artifacts uploading successfully
- ✅ Signed URLs generating and downloading correctly

### Documentation
- ✅ `L6-IMPLEMENTATION-REPORT.md` (1000+ lines)
  - Complete technical specifications
  - Database models and schemas
  - Storage adapter implementation
  - Artifact persistence workflow
  - Download endpoint documentation
  - Error handling patterns
  - 5 technical fixes documented
  - Performance characteristics
  - Testing procedures

### Technical Fixes Applied
1. Database connection: Switched to Supabase pooler (port 6543) to fix DNS issues
2. Storage upload: Fixed header type error (`"upsert": "true"` instead of `True`)
3. Pydantic serialization: Added `.model_dump()` calls before JSON encoding
4. Response validation: Fixed endpoint to return `OkEnvelope` for graceful degradation
5. Environment loading: Updated `.env` path from workspace root to `apps/api/`

**🎉 L6 Phase 4 is fully operational!** Database and storage infrastructure complete.

### L6 Phase 5 — Normalized Schema & FAISS Packaging (COMPLETE)

**Step 1: Data Model Normalization** ✅
- Extended `runs` table with determinism fingerprints (rules_version, glossary_version, index_version, prompts_hash)
- Upgraded `trace_events` to replay-grade (idx ordering, MAF graph fields)
- Added Phase-5 tables: `stories`, `nfrs`, `apis`, `quality_reports`, `gap_reports`
- All tables with proper FK constraints, unique constraints, and indexes

**Step 2: Write-Through Persistence** ✅
- DB-first persistence with `persist_run_outputs()` function
- Run lifecycle: running → persisted_db → persisted_storage
- Retry logic for storage uploads (3 attempts, exponential backoff)
- Storage errors tracked in `runs.stats_json`
- `/download/{session_id}/info` reads from DB tables as source of truth

**Step 3: Bundle Manifest + Checksums** ✅
- `manifest.json` with provenance, file hashes, fingerprints
- `checksums.txt` with SHA-256 per file
- `/download/{session_id}/verify` endpoint for integrity checks
- Tamper detection tested and working

**Step 4: FAISS Packaging + Pinning** ✅
- Offline builder: `rag/builder.py` with versioned output structure
- Manifest schema v1 with full provenance (embedding, chunking, FAISS params)
- `runs.rag_manifest_hash` column for run pinning
- `RagIndexLoader` with manifest verification and pinned version support
- `/rag/ready` returns loaded index identity
- `/version` endpoint with all component versions
- Runner auto-pins RAG manifest hash at run start
- Acceptance tests (G: integrity, H: pin respected, I: rollback) passing

**Built Index**: `hospital/1.0.0/20260127-223309` with 34 chunks
**Manifest Hash**: `ac7db3bcb7f597d2809669a14a0c3272a055ce7a4d1f9eeb7b985386e87e132e`

### Next: L6 Phase 6-7 (Remaining Work)
1. **Phase 6**: Observability (request logging, metrics endpoint, token tracking)
2. **Phase 7**: Auth & Audit layer (JWT, API audit logs, RBAC)
