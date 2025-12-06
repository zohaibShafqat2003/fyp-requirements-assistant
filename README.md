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
- **API**: http://localhost:8000

### Run Locally

```bash
# Terminal 1: Backend
cd apps/api
pip install -r requirements.txt
uvicorn main:app --reload --port 8000

# Terminal 2: Frontend
pnpm install
pnpm dev
```

### Full Developer Setup

```bash
# 1. Install all dependencies
pnpm install
pip install -r apps/api/requirements.txt

# 2. Setup database (when implemented)
# alembic upgrade head

# 3. Set environment variables
cp .env.example .env
# Edit .env with your GEMINI_API_KEY

# 4. Run backend
cd apps/api && uvicorn main:app --reload --port 8000

# 5. Run frontend (new terminal)
pnpm dev

# 6. Run orchestrator (when implemented)
# python orchestrator/run.py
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
| Frontend  | Next.js 16, React 19, TypeScript, Tailwind CSS |
| Backend   | FastAPI, Python, Pydantic |
| LLM       | Gemini 2.0 Flash (provider-agnostic) |
| RAG       | FAISS, sentence-transformers |
| Orchestration | Microsoft Agentic Framework (MAF) |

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
| [PROGRESS.md](PROGRESS.md) | Current status, roadmap, what's implemented |
| [DEPLOYMENT.md](DEPLOYMENT.md) | Railway + Vercel deployment guide |
| [docs/API.md](docs/API.md) | HTTP API specification, endpoints, examples |
| [docs/L0-UI-GATEWAY.md](docs/L0-UI-GATEWAY.md) | Layer 0 implementation guide (UI & API Gateway) |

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
