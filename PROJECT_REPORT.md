# AIMARES Project Report
## AI-Assisted Multi-Agent Requirements Engineering System

**Final Year Project (FYP)**  
**Date:** December 2025  
**Status:** In Progress

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Project Overview](#2-project-overview)
3. [System Architecture](#3-system-architecture)
4. [Implementation Status](#4-implementation-status)
5. [Technical Stack](#5-technical-stack)
6. [Features Implemented](#6-features-implemented)
7. [Project Structure](#7-project-structure)
8. [API Documentation](#8-api-documentation)
9. [Testing & Quality Assurance](#9-testing--quality-assurance)
10. [Deployment & Infrastructure](#10-deployment--infrastructure)
11. [Challenges & Solutions](#11-challenges--solutions)
12. [Future Work](#12-future-work)
13. [Conclusion](#13-conclusion)
14. [Appendices](#14-appendices)

---

## 1. Executive Summary

AIMARES (AI-Assisted Multi-Agent Requirements Engineering System) is a deterministic, multi-agent AI pipeline that transforms high-level project briefs into comprehensive software requirements artifacts. The system generates user stories, SRS documents, NFRs, API specifications, traceability matrices, and quality reports through a structured, traceable workflow.

**Key Achievements:**
- ✅ Complete monorepo setup with frontend and backend
- ✅ L0-L5 layers fully implemented (UI, DDA, RAG, Orchestrator, Quality, Composer)
- ✅ Deterministic pipeline ensuring reproducible outputs
- ✅ Real-time trace visualization via Server-Sent Events
- ✅ Comprehensive artifact generation (SRS, stories, traceability, API specs)
- ✅ Quality validation with INVEST and ISO-29148 scoring

**Current Status:** Core functionality complete, L6 (Storage & Persistence) pending

---

## 2. Project Overview

### 2.1 Problem Statement

Traditional requirements engineering is:
- Time-consuming and error-prone
- Lacks consistency across projects
- Difficult to trace requirements to implementation
- Requires domain expertise for quality outputs

### 2.2 Solution Approach

AIMARES addresses these challenges by:
- **Automated Generation**: AI agents generate requirements from briefs
- **Deterministic Outputs**: Same input produces identical outputs
- **Multi-Agent Architecture**: Specialized agents for different aspects (system analysis, business analysis, validation)
- **Domain-Driven Design**: Dynamic domain agents adapt to different industries
- **Quality Assurance**: Built-in INVEST and ISO-29148 validation
- **Full Traceability**: Complete audit trail from brief to artifacts

### 2.3 Use Cases

1. **Hospital Management System**: Generate requirements for patient management, appointments, billing
2. **School Management System**: Requirements for student enrollment, academics, fees
3. **E-commerce Platform**: Requirements for browsing, checkout, post-purchase flows

---

## 3. System Architecture

### 3.1 Layered Architecture (L0-L6)

The system follows a layered architecture with clear separation of concerns:

| Layer | Name | Purpose | Status |
|-------|------|---------|--------|
| **L0** | Input & Presentation | UI + API Gateway | ✅ Complete |
| **L1** | DDA Subsystem | Domain detection, agent building | ✅ Complete |
| **L2** | RAG Subsystem | Knowledge retrieval | ✅ Complete |
| **L3** | Orchestration | Multi-agent pipeline | ✅ Complete |
| **L4** | Quality & Governance | INVEST scoring, validation | ✅ Complete |
| **L5** | Artifact Composer | SRS, Stories, Matrix, API Spec | ✅ Complete |
| **L6** | Storage & Ops | PostgreSQL, FAISS, exports | 🔲 Pending |

### 3.2 Component Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                    Next.js Frontend (L0)                    │
│  Brief Form → Live Trace Viewer → Artifact Downloads       │
└──────────────────────┬────────────────────────────────────┘
                        │ HTTP/SSE
┌──────────────────────▼────────────────────────────────────┐
│              FastAPI Gateway (L0)                          │
│  /sessions /crew/run /dda/* /rag/* /validate/* /download/*  │
└──────────────────────┬────────────────────────────────────┘
                        │
┌──────────────────────▼────────────────────────────────────┐
│         Multi-Agent Orchestrator (L3)                      │
│  SystemAnalyst → BusinessAnalyst → Quality → Composer      │
└───────┬──────────────┬──────────────┬──────────────┬───────┘
        │              │              │              │
┌───────▼──────┐ ┌─────▼──────┐ ┌────▼─────┐ ┌─────▼──────┐
│ DDA (L1)     │ │ RAG (L2)   │ │ Quality  │ │ Composer   │
│ Domain       │ │ FAISS      │ │ INVEST   │ │ SRS/Stories│
│ Detection    │ │ Retrieval  │ │ ISO      │ │ Traceability│
└──────────────┘ └────────────┘ └──────────┘ └────────────┘
```

### 3.3 Data Flow

1. **User Input**: Brief submitted via Next.js UI
2. **Domain Detection (L1)**: Rules-based detection identifies domain and journeys
3. **RAG Retrieval (L2)**: Semantic search retrieves relevant domain knowledge
4. **Agent Pipeline (L3)**: 
   - SystemAnalyst generates context pack
   - BusinessAnalyst generates user stories
5. **Quality Validation (L4)**: INVEST/ISO scoring, deduplication, coverage analysis
6. **Artifact Generation (L5)**: SRS, stories, traceability matrix, API specs
7. **Output Delivery**: Artifacts available for download as JSON, Markdown, CSV, ZIP

---

## 4. Implementation Status

### 4.1 Phase 1: Foundation ✅ COMPLETE

| Component | Status | Description |
|-----------|--------|-------------|
| Monorepo Setup | ✅ | pnpm workspaces with `apps/` and `packages/` |
| Documentation | ✅ | README, ARCHITECTURE, RULES, API spec |
| Docker Setup | ✅ | docker-compose.yml for API + UI |
| Data Contracts (v1) | ✅ | Canonical JSON schemas for Story, NFR, API, TraceEvent |
| Provider-Agnostic LLM | ✅ | ModelClient abstraction (Gemini default) |

### 4.2 Phase 2: L0 — UI & API Gateway ✅ COMPLETE

| Component | Status | Description |
|-----------|--------|-------------|
| Shared Contracts | ✅ | `@aimares/contracts` — Zod schemas |
| API Client | ✅ | `@aimares/client` — Typed API client |
| FastAPI Routers | ✅ | `/sessions`, `/crew/run`, `/trace/stream`, `/download` |
| Error Envelopes | ✅ | Global exception handler + ValidationError |
| Brief Screen | ✅ | Domain hint select, title, scope, constraints |
| Progress Screen | ✅ | Live trace viewer with SSE |
| SSE Hook | ✅ | `useEventSource` with reconnect |

### 4.3 Phase 3a: L1 — Domain-Driven Agent Layer ✅ COMPLETE

| Component | Status | Description |
|-----------|--------|-------------|
| L1 Contracts | ✅ | `BriefInput`, `DomainPack`, `AgentConfig`, `AgentKit` |
| Domain Catalog | ✅ | YAML definitions for Hospital, School, E-commerce |
| Journey Catalogs | ✅ | Verb-based journey detection |
| Ontology Store | ✅ | Entities, roles, constraints per domain |
| Knowledge Packs | ✅ | Role-based markdown KPs for all 3 domains |
| Domain Detector | ✅ | Rules-first keyword matching |
| Agent Factory | ✅ | Builds domain-specific DDAs |
| L1 API Endpoints | ✅ | `POST /dda/detect`, `POST /dda/prepare`, `GET /dda/ontology` |
| Unit Tests | ✅ | 24 tests covering detector, factory, API |

**Supported Domains:**
- **Hospital**: 4 DDAs (Patient, Doctor, Clerk, Staff)
- **School**: 3 DDAs (Student, Teacher, SchoolAdmin)
- **E-commerce**: 3 DDAs (Customer, Seller, Support)

### 4.4 Phase 3b: L2 — RAG Subsystem ✅ COMPLETE

| Component | Status | Description |
|-----------|--------|-------------|
| FAISS Index | ✅ | Vector similarity search |
| Embeddings | ✅ | sentence-transformers (all-MiniLM-L6-v2) |
| Domain Filtering | ✅ | Hard domain filters for retrieval |
| Glossary Normalization | ✅ | Query normalization via domain glossary |
| API Endpoints | ✅ | `GET /rag/ready`, `GET /rag/glossary/{domain}`, `POST /rag/search` |
| Build Pipeline | ✅ | Normalize → Dedupe → Embed → Index → Manifest |

**Artifacts:**
- `chunks.parquet` — Normalized chunks with metadata
- `vectors.faiss` — FAISS FlatIP index
- `manifest.json` — Build manifest with determinism flags

### 4.5 Phase 3c: L3 — Orchestrator MVP ✅ COMPLETE

| Component | Status | Description |
|-----------|--------|-------------|
| ModelClient | ✅ | Abstraction with GeminiBackend |
| State Models | ✅ | RunConfig, ContextPack, StorySet, SrsBundleLite |
| SystemAnalystAgent | ✅ | Brief → ContextPack (with RAG integration) |
| BusinessAnalystAgent | ✅ | ContextPack → User Stories |
| Pipeline Runner | ✅ | `run_brief_pipeline` integrating L1+L2+L3 |
| Run Store | ✅ | In-memory dictionaries with asyncio.Queue |
| API Integration | ✅ | `/crew/run/{id}`, `/trace/{id}/stream`, `/download/{id}/info` |
| Trace Enrichment | ✅ | All events include message + structured data |

**Pipeline Flow:**
1. L1: `prepare_agentkit(brief)` → AgentKit + DomainPack
2. L2: `rag_search(domain, brief.scope)` → top 8 similar stories
3. L3a: SystemAnalyst → ContextPack
4. L3b: BusinessAnalyst → StorySet (≤10 stories for MVP)
5. Compose SrsBundleLite

### 4.6 Phase 4: L4 — Quality & Governance ✅ COMPLETE

| Component | Status | Description |
|-----------|--------|-------------|
| INVEST Scoring | ✅ | Independent, Negotiable, Valuable, Estimable, Small, Testable |
| ISO-29148 Scoring | ✅ | Necessary, Unambiguous, Verifiable, Achievable, Traceable |
| Ambiguity Detection | ✅ | Vague term detection with suggestions |
| Story Deduplication | ✅ | Embeddings + cosine similarity |
| Coverage Auditing | ✅ | Journeys, roles, NFR categories |
| API Integration | ✅ | Extended `/download/{id}/info` endpoint |
| Frontend Integration | ✅ | QualityPanel and GapPanel components |
| Unit Tests | ✅ | 29 tests passing |

**Quality Metrics:**
- Per-story INVEST scores (0-6 scale)
- Per-story ISO scores (0-5 scale)
- Global quality summary
- Coverage gaps (journeys, roles, NFRs)
- Duplicate detection with merge suggestions

### 4.7 Phase 5: L5 — Artifact Composer ✅ COMPLETE

| Component | Status | Description |
|-----------|--------|-------------|
| SRS Generator | ✅ | IEEE-830 compliant SRS document |
| Story Exports | ✅ | JSON and Markdown formats |
| Traceability Matrix | ✅ | CSV with story ↔ persona ↔ journey ↔ NFR ↔ AC mapping |
| API Specification | ✅ | Draft REST API spec inferred from stories |
| Bundle Packaging | ✅ | ZIP archive with manifest and checksums |
| API Endpoints | ✅ | `/download/{id}/info`, `/download/{id}/artifact/{name}` |
| Determinism | ✅ | Stable sorting and field ordering |
| Unit Tests | ✅ | 19 tests covering all artifact types |

**Generated Artifacts:**
1. `stories.json` — Canonical story export
2. `stories.md` — Human-readable Markdown
3. `srs.md` — IEEE-830 SRS document
4. `traceability.csv` — Traceability matrix
5. `api_spec.md` — REST API specification
6. `quality.json` — L4 quality metrics
7. `trace.jsonl` — Pipeline execution trace
8. `manifest.json` — Artifact manifest with SHA-256 hashes
9. `bundle.zip` — Complete ZIP archive

### 4.8 Phase 6: L6 — Storage & Persistence 🔲 PENDING

| Component | Status | Description |
|-----------|--------|-------------|
| PostgreSQL Schema | 📋 | Designed, not implemented |
| FAISS Persistence | 📋 | Planned for future |
| Artifact Storage | 📋 | Currently in-memory |
| Historical Queries | 📋 | Not yet implemented |

**Current Storage:**
- In-memory dictionaries for runs and sessions
- asyncio.Queue for trace events
- No database persistence

---

## 5. Technical Stack

### 5.1 Frontend

| Technology | Version | Purpose |
|------------|---------|---------|
| Next.js | 16 | React framework with App Router |
| React | 19 | UI library |
| TypeScript | Latest | Type safety |
| Tailwind CSS | 4 | Styling |
| Zod | 4.1.13 | Schema validation |

### 5.2 Backend

| Technology | Version | Purpose |
|------------|---------|---------|
| FastAPI | 0.115.5 | Python web framework |
| Python | 3.10+ | Backend language |
| Pydantic | 2.9.2 | Data validation |
| Uvicorn | 0.32.1 | ASGI server |
| SSE-Starlette | 2.1.3 | Server-Sent Events |

### 5.3 AI & ML

| Technology | Version | Purpose |
|------------|---------|---------|
| Google Generative AI | Latest | LLM provider (Gemini 2.5 Flash) |
| FAISS | 1.8.0 | Vector similarity search |
| sentence-transformers | 3.2.1 | Text embeddings |
| pandas | 2.2.3 | Data processing |
| pyarrow | 17.0.0 | Parquet file support |

### 5.4 Infrastructure

| Technology | Purpose |
|------------|---------|
| Docker | Containerization |
| Docker Compose | Multi-container orchestration |
| pnpm | Package manager (monorepo) |

---

## 6. Features Implemented

### 6.1 Core Features

1. **Brief Submission**
   - Domain hint selection
   - Title, scope, and constraints input
   - Form validation with Zod schemas

2. **Domain Detection**
   - Rules-based keyword matching
   - Support for Hospital, School, E-commerce domains
   - Journey detection via verb matching
   - Confidence scoring

3. **Dynamic Domain Agents (DDAs)**
   - Automatic agent generation per domain
   - Role-based personas with goals and guardrails
   - Knowledge pack bindings

4. **RAG-Powered Context Retrieval**
   - Semantic search over domain corpus
   - Domain-filtered retrieval
   - Glossary-based query normalization

5. **Multi-Agent Pipeline**
   - SystemAnalyst: Context pack generation
   - BusinessAnalyst: User story generation
   - Deterministic execution with fixed seed

6. **Quality Validation**
   - INVEST scoring (6 dimensions)
   - ISO-29148 scoring (5 dimensions)
   - Ambiguity detection
   - Story deduplication
   - Coverage auditing

7. **Artifact Generation**
   - IEEE-830 compliant SRS documents
   - User stories in JSON and Markdown
   - Traceability matrices (CSV)
   - API specifications
   - Complete bundle with manifest

8. **Live Trace Visualization**
   - Real-time SSE streaming
   - Color-coded agent events
   - Expandable JSON details
   - Status indicators

### 6.2 User Interface Features

1. **Brief Form Page**
   - Gradient background with hero section
   - Domain hint dropdown
   - Title and scope inputs
   - Constraints chips
   - Info cards with guidance

2. **Run Progress Page**
   - Live trace viewer with SSE
   - Three-tab navigation (Trace, Quality, Gaps)
   - Status badges (pending, running, completed)
   - Artifact download links
   - Expandable event details

3. **Session Detail Page**
   - DDA preview panel
   - Domain and journey display
   - Agent configuration preview

---

## 7. Project Structure

```
fyp-requirements-assistant/
├── apps/
│   ├── api/                    # FastAPI backend
│   │   ├── main.py            # App entry + error handlers
│   │   ├── schemas.py         # Pydantic models
│   │   ├── routers/           # API route handlers
│   │   ├── dda/              # L1 — Domain-Driven Agent subsystem
│   │   ├── rag/              # L2 — RAG subsystem
│   │   ├── orchestrator/     # L3 — Orchestrator subsystem
│   │   ├── validate/         # L4 — Quality & Governance
│   │   ├── composer/         # L5 — Artifact Composer
│   │   └── tests/            # Unit & integration tests
│   └── ui/                    # Next.js frontend
│       ├── src/
│       │   ├── app/          # Next.js App Router
│       │   ├── components/   # React components
│       │   ├── hooks/        # Custom React hooks
│       │   ├── lib/          # Utilities
│       │   └── types/        # TypeScript types
│       └── package.json
├── packages/
│   ├── contracts/            # Shared types (Zod schemas)
│   └── client/               # Typed API client
├── docs/                     # Documentation
│   ├── API.md               # HTTP API specification
│   └── layers/              # Layer-specific docs
├── README.md                 # Project overview
├── ARCHITECTURE.md           # System architecture
├── RULES.md                  # Engineering standards
├── PROGRESS.md               # Current status
├── DEPLOYMENT.md             # Deployment guide
└── docker-compose.yml        # Docker configuration
```

---

## 8. API Documentation

### 8.1 Core Endpoints

| Method | Endpoint | Purpose | Status |
|--------|----------|---------|--------|
| GET | `/health` | Health check | ✅ |
| POST | `/sessions` | Create session | ✅ |
| GET | `/sessions/{id}` | Get session | ✅ |
| POST | `/sessions/{id}/preview-dda` | Preview domain & DDAs | ✅ |
| POST | `/crew/run/{id}` | Start pipeline run | ✅ |
| GET | `/trace/{id}/stream` | Live trace (SSE) | ✅ |
| GET | `/download/{id}` | Get bundle download links | ✅ |

### 8.2 L1 — DDA Endpoints

| Method | Endpoint | Purpose | Status |
|--------|----------|---------|--------|
| POST | `/dda/detect` | Detect domain from brief | ✅ |
| POST | `/dda/prepare` | Full L1 pipeline → AgentKit | ✅ |
| GET | `/dda/ontology` | Get domain ontology | ✅ |

### 8.3 L2 — RAG Endpoints

| Method | Endpoint | Purpose | Status |
|--------|----------|---------|--------|
| GET | `/rag/ready` | RAG health check | ✅ |
| GET | `/rag/glossary/{domain}` | Get domain glossary | ✅ |
| POST | `/rag/search` | Semantic search | ✅ |

### 8.4 Response Format

**Success:**
```json
{
  "ok": true,
  "data": { ... }
}
```

**Error:**
```json
{
  "ok": false,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Human-readable reason",
    "details": {}
  }
}
```

---

## 9. Testing & Quality Assurance

### 9.1 Test Coverage

| Layer | Test Count | Status |
|-------|------------|--------|
| L1 (DDA) | 24 tests | ✅ Passing |
| L4 (Quality) | 29 tests | ✅ Passing |
| L5 (Composer) | 19 tests | ✅ Passing |
| **Total** | **72+ tests** | ✅ |

### 9.2 Test Types

1. **Unit Tests**: Individual component testing
2. **Integration Tests**: API endpoint testing
3. **Determinism Tests**: Verify same input → same output
4. **Schema Validation**: Pydantic model validation

### 9.3 Quality Metrics

- **Determinism**: Fixed seed (42), temperature (0.0)
- **Code Quality**: Black formatting, Ruff linting, MyPy type checking
- **Documentation**: Comprehensive docs for all layers
- **Error Handling**: Universal error envelope

---

## 10. Deployment & Infrastructure

### 10.1 Development Setup

**Prerequisites:**
- Node.js 18+ & pnpm 9+
- Python 3.10+
- Docker (optional)

**Local Development:**
```bash
# Terminal 1: Backend
cd apps/api
python -m venv .venv
source .venv/bin/activate  # or .venv\Scripts\activate on Windows
pip install -r requirements.txt
uvicorn main:app --reload --port 8000

# Terminal 2: Frontend
cd apps/ui
pnpm install
pnpm dev
```

### 10.2 Docker Deployment

```bash
docker-compose up --build
```

- **UI**: http://localhost:3000
- **API**: http://localhost:8000/docs

### 10.3 Environment Variables

```bash
# LLM Configuration
GEMINI_API_KEY=your_key_here
GEMINI_MODEL_ID=gemini-2.5-flash
LLM_TEMPERATURE=0.0
ORCHESTRATOR_SEED=42
```

### 10.4 Production Deployment

- **Backend**: Railway (planned)
- **Frontend**: Vercel (planned)
- **Database**: PostgreSQL (pending L6 implementation)

---

## 11. Challenges & Solutions

### 11.1 Challenge: Determinism

**Problem**: LLM outputs are inherently non-deterministic.

**Solution**:
- Fixed random seed (42)
- Low temperature (0.0-0.2)
- JSON-only outputs with strict schemas
- Deterministic agent execution order

### 11.2 Challenge: Multi-Agent Coordination

**Problem**: Coordinating multiple AI agents in a pipeline.

**Solution**:
- Strict sequential workflow
- State objects passed between agents
- Trace events for observability
- Error handling with retry logic

### 11.3 Challenge: Domain Adaptability

**Problem**: Supporting multiple domains (Hospital, School, E-commerce).

**Solution**:
- Rules-based domain detection
- Domain-specific ontologies
- Knowledge packs per domain
- Dynamic agent generation

### 11.4 Challenge: Real-Time Updates

**Problem**: Providing live progress updates to users.

**Solution**:
- Server-Sent Events (SSE) for streaming
- Event-driven architecture
- Trace event queue
- Frontend hook for SSE consumption

---

## 12. Future Work

### 12.1 Immediate (L6 Implementation)

1. **PostgreSQL Integration**
   - Session and run persistence
   - Historical query support
   - Audit logging

2. **FAISS Persistence**
   - Index versioning
   - Incremental updates
   - Multi-domain support

3. **Artifact Storage**
   - Object storage integration
   - Versioned artifacts
   - Long-term retention

### 12.2 Short-Term Enhancements

1. **Additional Agents**
   - UIUXAnalystAgent
   - LeadDeveloperAgent
   - GapFinderAgent

2. **Extended Domain Support**
   - More domains (Banking, Insurance, etc.)
   - Custom domain definitions
   - Domain-specific templates

3. **Enhanced Quality Metrics**
   - More sophisticated scoring
   - Industry-specific validation rules
   - Automated improvement suggestions

### 12.3 Long-Term Vision

1. **Integration Capabilities**
   - Jira export
   - Confluence integration
   - CI/CD pipeline integration

2. **Advanced Features**
   - Collaborative editing
   - Version control
   - Multi-user support

3. **Performance Optimization**
   - Caching strategies
   - Parallel agent execution
   - Batch processing

---

## 13. Conclusion

AIMARES successfully demonstrates the feasibility of automated requirements engineering using multi-agent AI systems. The project has achieved:

- ✅ **Complete Core Functionality**: L0-L5 layers fully operational
- ✅ **Deterministic Pipeline**: Reproducible outputs with fixed seed
- ✅ **Quality Assurance**: Built-in INVEST and ISO-29148 validation
- ✅ **Comprehensive Artifacts**: SRS, stories, traceability, API specs
- ✅ **User-Friendly Interface**: Real-time trace visualization
- ✅ **Extensible Architecture**: Easy to add new domains and agents

The system provides a solid foundation for automated requirements engineering and demonstrates the potential of AI-assisted software development workflows.

**Next Steps:**
- Complete L6 (Storage & Persistence) implementation
- Expand domain support
- Enhance quality metrics
- Production deployment

---

## 14. Appendices

### Appendix A: Key Files Reference

| File | Purpose |
|------|---------|
| `README.md` | Project overview and quick start |
| `ARCHITECTURE.md` | Complete system architecture (L0-L6) |
| `RULES.md` | Engineering standards and determinism rules |
| `PROGRESS.md` | Current implementation status |
| `docs/API.md` | HTTP API specification |
| `docs/layers/L1-DDA.md` | L1 DDA subsystem specification |
| `docs/layers/L2-RAG.md` | L2 RAG subsystem specification |
| `docs/layers/L3-MVP-Orchestrator.md` | L3 orchestrator specification |
| `docs/layers/L4-QUALITY.md` | L4 quality & governance specification |
| `docs/layers/L5-COMPOSER.md` | L5 artifact composer specification |

### Appendix B: Data Contracts

**Story (v1):**
```json
{
  "id": "story-001",
  "journey": "registration",
  "persona": "patient",
  "title": "Patient uploads medical documents",
  "story": "As a patient, I want to...",
  "objective": "Enable document upload",
  "flow": [...],
  "ac": [...],
  "tags": [...],
  "links": {...},
  "linked_nfr_ids": [...]
}
```

**NFR (v1):**
```json
{
  "id": "nfr-001",
  "category": "performance",
  "text": "95% of uploads complete within 3 seconds",
  "metric": "p95_upload_time_ms <= 3000"
}
```

**API (v1):**
```json
{
  "method": "POST",
  "path": "/api/v1/patients/{patient_id}/documents",
  "req_schema": {...},
  "res_schema": {...},
  "latency_p95_ms": 2500,
  "auth": {...},
  "audit": {...}
}
```

### Appendix C: Determinism Guarantees

| Setting | Value | Purpose |
|---------|-------|---------|
| `temperature` | 0.0 | Eliminate randomness |
| `seed` | 42 | Reproducible operations |
| `json_mode` | true | Structured outputs |
| `top_p` | 0.3 | Limit sampling diversity |

**Guarantee**: Same `(prompt, provider, model_id, seed, temperature)` = Same output.

### Appendix D: Supported Domains

| Domain | DDAs | Journeys | Status |
|--------|------|----------|--------|
| Hospital | 4 (Patient, Doctor, Clerk, Staff) | OPD, Labs, IPD, Billing | ✅ |
| School | 3 (Student, Teacher, Admin) | Admissions, Academics, Fees | ✅ |
| E-commerce | 3 (Customer, Seller, Support) | Browsing, Checkout, Post-purchase | ✅ |

### Appendix E: Artifact Formats

| Artifact | Format | Description |
|----------|--------|-------------|
| Stories | JSON, Markdown | User stories with ACs |
| SRS | Markdown | IEEE-830 compliant document |
| Traceability | CSV | Story ↔ NFR ↔ API mapping |
| API Spec | Markdown | REST API specification |
| Quality Report | JSON | INVEST/ISO scores |
| Gap Report | JSON | Coverage gaps and duplicates |
| Trace Log | JSONL | Pipeline execution trace |
| Bundle | ZIP | Complete archive with manifest |

---

**Report Generated:** December 2025  
**Project Status:** Core Implementation Complete  
**Next Milestone:** L6 Storage & Persistence

