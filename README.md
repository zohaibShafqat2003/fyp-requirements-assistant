# AIMARES

**AI-Assisted Multi-Agent Requirements Engineering System**

AIMARES transforms high-level project briefs into comprehensive software requirements artifacts using a deterministic, multi-agent AI pipeline.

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
source .venv/bin/activate  # macOS/Linux
pip install -r requirements.txt
uvicorn main:app --reload --port 8000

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

# 5. Run backend (from apps/api)
uvicorn main:app --reload --port 8000

# 6. Run frontend (new terminal, from root)
pnpm dev

# 7. Test the pipeline
# Open http://localhost:3000
# Fill brief form → Run → Watch live trace → Download artifacts
```

---

## Project Structure

```
aimares/
├── apps/
│   ├── api/          # FastAPI backend
│   └── ui/           # Next.js frontend
├── packages/
│   ├── contracts/    # Shared types
│   └── client/       # API client
├── docs/             # Documentation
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

## Documentation

| Document | Description |
|----------|-------------|
| [ARCHITECTURE.md](ARCHITECTURE.md) | System design, layers L0-L6, data contracts |
| [RULES.md](RULES.md) | Engineering standards, determinism rules |
| [PROGRESS.md](PROGRESS.md) | **✅ Current status (L0+L1+L2+L3 complete), roadmap** |
| [DEPLOYMENT.md](DEPLOYMENT.md) | Railway + Vercel deployment guide |
| [docs/API.md](docs/API.md) | HTTP API specification, endpoints, examples |
| [docs/L0-UI-GATEWAY.md](docs/L0-UI-GATEWAY.md) | Layer 0 implementation guide (UI & API Gateway) |
| [docs/layers/L1-DDA.md](docs/layers/L1-DDA.md) | Layer 1 DDA subsystem spec & implementation |
| [docs/layers/L2-RAG.md](docs/layers/L2-RAG.md) | Layer 2 RAG subsystem spec & implementation |
| [docs/L3-MVP-Orchestrator.md](docs/L3-MVP-Orchestrator.md) | Layer 3 Orchestrator MVP specification |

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
