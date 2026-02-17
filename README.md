# AIMARES

**AI-Assisted Multi-Agent Requirements Engineering System**

AIMARES transforms high-level project briefs into comprehensive software requirements artifacts using a deterministic, multi-agent AI pipeline.

## Current Status

✅ **L1 (DDA)** — Complete  
✅ **L2 (RAG)** — Complete  
✅ **L3 (Orchestrator)** — Complete  
✅ **L4 (Quality)** — Complete  
✅ **L5 (Composer)** — Complete  
✅ **L6 (Storage & Ops)** — Complete (DB, Storage, FAISS, Observability, Golden Run)

---

## What It Does

Given a brief like *"Hospital Management System"*, AIMARES generates:

- **User Stories** — INVEST-compliant, with acceptance criteria
- **SRS Document** — IEEE-830 / ISO-29148 compliant
- **NFRs** — Non-functional requirements with measurable SLAs
- **API Specifications** — Endpoints, schemas, contracts
- **Traceability Matrix** — Story ↔ NFR ↔ API mappings
- **Quality Report** — INVEST scores, coverage analysis

All outputs are deterministic: *same input → same output*.

---

## Quick Start

### Prerequisites

- Node.js 18+ & pnpm 9+
- Python 3.10+
- Docker (optional)

### Run with Docker

```bash
docker-compose up --build
```

- **UI**: http://localhost:3000
- **API**: http://localhost:8000/docs

### Run Locally

```bash
# Terminal 1: Backend
cd apps/api
python -m venv .venv
.venv\Scripts\activate  # Windows
# source .venv/bin/activate  # macOS/Linux
pip install -r requirements.txt
.venv\Scripts\python.exe -m uvicorn main:app --reload --port 8000

# Terminal 2: Frontend
cd apps/ui
pnpm install
pnpm dev
```

### Full Developer Setup

```bash
# 1. Clone repository
git clone <repo-url>
cd fyp-requirements-assistant

# 2. Install frontend dependencies
pnpm install

# 3. Setup Python environment
cd apps/api
python -m venv .venv
.venv\Scripts\activate  # Windows
pip install -r requirements.txt

# 4. Set environment variables (create .env in apps/api)
GEMINI_API_KEY=your_key_here
GEMINI_MODEL_ID=gemini-2.5-flash
LLM_TEMPERATURE=0.0
ORCHESTRATOR_SEED=42

# 5. Run backend (from apps/api, with venv activated)
.venv\Scripts\python.exe -m uvicorn main:app --reload --port 8000

# 6. Run frontend (new terminal, from root)
pnpm dev

# 7. Test the pipeline
# Open http://localhost:3000
# Fill brief form → Run → Watch live trace → Download artifacts
```

---

## Project Structure (Folders)

```
aimares/
├── apps/
│   ├── api/                  # FastAPI backend
│   │   ├── dda/              # L1: Domain-Driven Agent subsystem
│   │   ├── rag/              # L2: RAG subsystem (FAISS, manifests)
│   │   ├── orchestrator/     # L3: Pipeline runner, trace, persistence
│   │   ├── validate/         # L4: Quality & governance
│   │   ├── composer/         # L5: Artifact composer (SRS, stories, matrix)
│   │   ├── observability/    # L6: Logging, metrics, health, run stats, correlation
│   │   ├── golden/           # L6: Golden-run inputs + baselines
│   │   └── routers/          # FastAPI routers (sessions, crew, rag, download, health, trace)
│   │
│   └── ui/                   # Next.js frontend (brief form, run viewer, quality/gaps)
│
├── packages/
│   ├── contracts/            # Shared TS/Python contracts (Story, NFR, TraceEvent, etc.)
│   └── client/               # Typed API client for UI
│
├── docs/                     # Design docs per layer
│   ├── API.md                # HTTP API spec
│   └── layers/
│       ├── L1-DDA.md
│       ├── L1-domain-detection-refactor.md
│       ├── L2-RAG.md
│       ├── L3-MVP-Orchestrator.md
│       ├── L4-QUALITY.md
│       ├── L5-COMPOSER.md
│       └── L6-STORAGE-OPS.md
│
├── ARCHITECTURE.md           # End-to-end architecture (L0–L6)
├── PROGRESS.md               # Timeline, phase status, decision log
├── L6-IMPLEMENTATION-REPORT.md  # Detailed L6 implementation (DB, storage, observability, golden run)
└── docker-compose.yml
```

---

## Tech Stack

| Component | Technology |
|-----------|------------|
| Frontend  | Next.js 16, React 19, TypeScript, Tailwind CSS 4 |
| Backend   | FastAPI, Python 3.10, Pydantic v2 |
| LLM       | Gemini 2.5 Flash (via ModelClient abstraction) |
| RAG       | FAISS, sentence-transformers (all-MiniLM-L6-v2) |
| Vector DB | FAISS FlatIP index with L2 normalization |
| Orchestration | Custom two-agent pipeline (SystemAnalyst → BusinessAnalyst) |

---

## Data Model Overview

| Contract | Purpose |
|----------|---------|
| **Story** | Core functional requirement with acceptance criteria |
| **NFR** | Non-functional requirement with measurable metric |
| **API** | Endpoint contract proposed by LeadDev agent |
| **TraceEvent** | Atomic trace step for live UI progress |
| **QualityReport** | INVEST/ISO scores and recommendations |
| **GapReport** | New stories, merged duplicates, coverage gaps |

See [ARCHITECTURE.md](ARCHITECTURE.md) for full JSON schemas.

---

## Documentation Map

### High-level

| Document | Description |
|----------|-------------|
| [ARCHITECTURE.md](ARCHITECTURE.md) | System design, layers L0–L6, runtime diagrams, data contracts |
| [PROGRESS.md](PROGRESS.md) | Current status, phase checklist, decision log |
| [RULES.md](RULES.md) | Engineering standards, determinism rules, coding conventions |
| [DEPLOYMENT.md](DEPLOYMENT.md) | Railway + Vercel deployment guide |

### Layer-by-layer specs (`docs/`, `docs/layers/`)

| Document | Layer | Description |
|----------|-------|-------------|
| [docs/API.md](docs/API.md) | L0 | HTTP API specification, envelopes, examples |
| [docs/L0-UI-GATEWAY.md](docs/L0-UI-GATEWAY.md) | L0 | UI & API gateway implementation guide |
| [docs/layers/L1-DDA.md](docs/layers/L1-DDA.md) | L1 | DDA subsystem spec & implementation |
| [docs/layers/L1-domain-detection-refactor.md](docs/layers/L1-domain-detection-refactor.md) | L1 | Dynamic domain detection refactor spec |
| [docs/layers/L2-RAG.md](docs/layers/L2-RAG.md) | L2 | RAG subsystem (ingest, index, search) |
| [docs/layers/L3-MVP-Orchestrator.md](docs/layers/L3-MVP-Orchestrator.md) | L3 | Orchestrator pipeline & agents |
| [docs/layers/L4-QUALITY.md](docs/layers/L4-QUALITY.md) | L4 | Quality & governance (INVEST, ISO, gaps) |
| [docs/layers/L5-COMPOSER.md](docs/layers/L5-COMPOSER.md) | L5 | Artifact composer (SRS, stories, matrix, API spec) |
| [docs/layers/L6-STORAGE-OPS.md](docs/layers/L6-STORAGE-OPS.md) | L6 | Storage, DB, RAG packaging, ops design |

### L6 deep dives & golden run

| Document | Description |
|----------|-------------|
| [L6-IMPLEMENTATION-REPORT.md](L6-IMPLEMENTATION-REPORT.md) | Detailed L6 implementation (DB, storage, observability, golden run) |
| [apps/api/golden/README.md](apps/api/golden/README.md) | Golden-run acceptance testing guide |

---

## Scripts

```bash
pnpm dev        # Start all apps
pnpm build      # Build for production
pnpm lint       # Run linters
pnpm typecheck  # TypeScript checks
```

---

## Golden Session Test

A **golden session** ensures deterministic behavior across versions.

**Run:**
```bash
# 1. Create session
POST /sessions { "title": "Hospital", "brief": "..." }

# 2. Start pipeline
POST /runs { "session_id": "..." }

# 3. Wait for completion
GET /runs/{run_id}  # poll until status: "completed"

# 4. Download artifacts
GET /download/{session_id}
```

**Compare against baseline:**
- Story IDs must match
- INVEST scores within tolerance (≤ 0.05 drift)
- TraceEvent sequence must be identical
- Bundle checksum should match (if no content changes)

---

## License

Final Year Project (FYP) — Educational use.
