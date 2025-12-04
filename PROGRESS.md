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

## Current Project Structure

```
fyp-requirements-assistant/
│
├── 📁 apps/
│   ├── 📁 api/                      # Backend (FastAPI + Python)
│   │   ├── main.py                  # API endpoints (stub implementation)
│   │   ├── requirements.txt         # Python dependencies
│   │   └── Dockerfile               # Container config
│   │
│   └── 📁 ui/                       # Frontend (Next.js + React)
│       ├── src/
│       │   └── app/
│       │       ├── page.tsx         # Brief input form
│       │       ├── layout.tsx       # Root layout
│       │       ├── globals.css      # Global styles
│       │       └── run/
│       │           └── [id]/
│       │               ├── page.tsx       # Run page (server component)
│       │               └── RunClient.tsx  # Live trace viewer (client)
│       ├── package.json
│       ├── tsconfig.json
│       └── Dockerfile
│
├── 📁 packages/                     # Shared code (planned)
│   ├── 📁 contracts/                # Shared types (Zod + Pydantic)
│   └── 📁 client/                   # Generated API client
│
├── 📁 docs/
│   └── API.md                       # HTTP API specification
│
├── 📄 README.md                     # Project overview
├── 📄 ARCHITECTURE.md               # Full system architecture (L0-L6)
├── 📄 RULES.md                      # Engineering standards
├── 📄 PROGRESS.md                   # This file
├── 📄 docker-compose.yml            # Multi-container orchestration
├── 📄 package.json                  # Root workspace config
├── 📄 pnpm-workspace.yaml           # pnpm monorepo config
└── 📄 pnpm-lock.yaml                # Dependency lockfile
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

### ✅ Phase 2: Basic UI + API Skeleton (COMPLETE)

| Item | Status | Description |
|------|--------|-------------|
| Next.js App | ✅ | React 19, TypeScript, Tailwind CSS 4 |
| Brief Input Page | ✅ | Form with title + scope fields |
| Run Page | ✅ | Dynamic route `/run/[id]` |
| Live Trace Viewer | ✅ | SSE-based real-time event display |
| FastAPI Backend | ✅ | Basic endpoints with CORS |
| SSE Streaming | ✅ | `/trace/{sid}/stream` endpoint |
| Session Creation | ✅ | `/sessions` POST endpoint |

### 🔲 Phase 3: Core Pipeline (NOT STARTED)

| Item | Status | Description |
|------|--------|-------------|
| LLM Client | 🔲 | Gemini API wrapper |
| Domain Parser (L1) | 🔲 | Extract domain, roles, flows from brief |
| DDA Builder (L1) | 🔲 | Generate Dynamic Domain Agents |
| RAG System (L2) | 🔲 | FAISS + embeddings for context |
| Orchestrator (L3) | 🔲 | MAF workflow runner |
| Core Agents | 🔲 | SA, BA, UIUX, LeadDev, Validator, Gap, Composer |
| Quality Engine (L4) | 🔲 | INVEST scoring, dedupe, coverage |
| Artifact Composer (L5) | 🔲 | SRS, Stories, Traceability generation |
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
│  - Title input              │
│  - Scope textarea           │
│  - "Run" button             │
└─────────────────────────────┘
        │
        │ User clicks "Run"
        ▼
POST /sessions → creates session_id
        │
        ▼
Redirect to /run/{session_id}
        │
        ▼
┌─────────────────────────────┐
│  Run Page (RunClient.tsx)   │
│  - Live trace viewer (SSE)  │
│  - Artifact download links  │
└─────────────────────────────┘
```

### 2. Backend Endpoints (Current)

| Endpoint | Method | What It Does |
|----------|--------|--------------|
| `/ready` | GET | Health check |
| `/sessions` | POST | Creates a new session (returns session_id) |
| `/trace/{sid}/stream` | GET | SSE stream of trace events |
| `/download/{sid}` | GET | Returns stub download URLs |

### 3. SSE (Server-Sent Events) Explained

The backend sends real-time updates to the frontend:

```
Backend                          Frontend
   │                                │
   │  ──── SSE Connection ────►     │
   │                                │
   │  data: {"agent": "SA", ...}    │
   │  ◄─────────────────────────    │
   │                                │
   │  data: {"agent": "BA", ...}    │
   │  ◄─────────────────────────    │
   │                                │
```

**Current Implementation (Stub):**

```python
# Backend sends fake events every 0.75 seconds
payload = {
    "idx": idx,
    "ts": "2025-12-04T21:00:00Z",
    "agent": "SystemAnalyst",
    "type": "info",
    "data": {"msg": f"step {idx}"}
}
yield f"data: {json.dumps(payload)}\n\n"
```

```typescript
// Frontend listens and displays
const es = new EventSource(`${base}/trace/${sid}/stream`);
es.addEventListener("trace", (e) => {
  setEvents(prev => [...prev, JSON.parse(e.data)]);
});
```

---

## Architecture Layers (Quick Reference)

| Layer | Name | Purpose | Status |
|-------|------|---------|--------|
| L0 | Input & Presentation | UI + API Gateway | ✅ Basic |
| L1 | DDA Subsystem | Domain detection, agent building | 🔲 |
| L2 | RAG Subsystem | Knowledge retrieval | 🔲 |
| L3 | Orchestration | Multi-agent pipeline | 🔲 |
| L4 | Quality & Governance | INVEST scoring, validation | 🔲 |
| L5 | Artifact Composer | SRS, Stories, Matrix generation | 🔲 |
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
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

**Terminal 2 — Frontend:**
```bash
pnpm install
pnpm dev
```

---

## Next Steps (Roadmap)

### Immediate (Week 1-2)
1. [ ] Set up Gemini API client wrapper
2. [ ] Implement Domain Parser (L1)
3. [ ] Create basic RAG with FAISS (L2)
4. [ ] Build first agent: SystemAnalyst

### Short-term (Week 3-4)
5. [ ] Implement remaining core agents (BA, UIUX, LeadDev)
6. [ ] Add Validator with INVEST scoring (L4)
7. [ ] Build Artifact Composer (L5)

### Medium-term (Week 5-6)
8. [ ] Add PostgreSQL storage (L6)
9. [ ] Implement full SRS bundle generation
10. [ ] Polish UI with proper styling

---

## Documentation Index

| File | Purpose |
|------|---------|
| `README.md` | Project overview, quick start |
| `ARCHITECTURE.md` | Full system design (1200+ lines) |
| `RULES.md` | Engineering standards |
| `docs/API.md` | HTTP API specification |
| `PROGRESS.md` | This file — current state |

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
{ "ok": true, "session_id": "uuid", "status": "idle" }

// Error
{ "ok": false, "error": { "code": "...", "message": "...", "details": {} } }
```

### Database Strategy

Start with **in-memory or SQLite** while wiring the orchestrator. Plug in **Postgres + Alembic** later.

| Phase | Storage |
|-------|---------|
| Dev/Prototype | In-memory dict or SQLite |
| Integration | PostgreSQL + Alembic migrations |

---

## Status: Ready for Implementation

All documentation and contracts are complete. Coding can begin with:

1. **GeminiClient** — Implement the ModelClient interface
2. **Domain Parser** — Extract domain, roles, flows from brief
3. **RAG Ingestor** — Set up FAISS with sample documents
4. **SystemAnalyst Agent** — First agent in the pipeline

