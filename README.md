# AIMARES

**AI-Assisted Multi-Agent Requirements Engineering System**

AIMARES transforms high-level project briefs into comprehensive software requirements artifacts using a deterministic, multi-agent AI pipeline — now powered by **Microsoft Agentic Framework (AF)**.

## Current Status

✅ **L1 (DDA)** — Complete  
✅ **L2 (RAG)** — Complete  
✅ **L3 (Orchestrator / MAF)** — Complete  
✅ **L4 (Quality)** — Complete  
✅ **L5 (Composer)** — Complete  
✅ **L6 (Storage & Ops)** — Complete (DB, Storage, FAISS, Observability, Golden Run)  
✅ **MAF Integration — Phases A → G** — Complete (2026-02-25)

---

## What It Does

Given a brief like *"Hospital Management System"*, AIMARES generates:

- **User Stories** — INVEST-compliant, with acceptance criteria
- **SRS Document** — IEEE-830 / ISO-29148 compliant
- **NFRs** — Non-functional requirements with measurable SLAs
- **API Specifications** — Endpoints, schemas, contracts
- **Traceability Matrix** — Story ↔ NFR ↔ API mappings
- **Quality Report** — INVEST scores, coverage analysis
- **Bundle Manifest** — Tamper-evident provenance (SHA-256, AF version, middleware fingerprint)

All outputs are deterministic: *same input → same output*.

---

## Microsoft Agentic Framework Integration

All 6 pipeline agents now run through AF `ChatAgent`:

| Phase | What was delivered |
|-------|--------------------|
| **A** | AF package, `GeminiChatClient` (custom `BaseChatClient`), runtime wrapper |
| **B** | AF tool declarations (`rag`, `dda`, `validate`, `compose`), role allowlists |
| **C** | Quality gate middleware (vague language checks, token/latency metrics) |
| **D** | SystemAnalyst pilot agent via AF (schema guard + JSON retry) |
| **E** | All 6 agents via AF (`AF_AGENTS_MODE=active`) |
| **F** | Replay guard (`REPLAY_MODE=1`), crash recovery (`/maf/resume`), AF session/thread DB persistence |
| **G** | `run_config` fail-fast (6-field provenance), manifest↔checksum consistency, 57-test verifier suite |

**Post-G enhancements (2026-02-25)**:
- Replay/Resume `UniqueViolation` fix — `seed_trace_idx_from_db()`
- `/maf/hello` returns `run_id` on crash for immediate resume
- `run_config.agent_framework_version` multi-dist lookup fix
- AF message history hard cap (`_cap_message_history()`, 18-msg default)

---

## Quick Start

### Prerequisites

- Node.js 18+ & pnpm 9+
- Python 3.10+
- PostgreSQL (via Supabase) + Gemini API key

### Run Locally

```bash
# Terminal 1: Backend
cd apps/api
py -3.10 -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements-lock.txt
python -m uvicorn main:app --reload --port 8000

# Terminal 2: Frontend
cd apps/ui
pnpm install
pnpm dev
```

### Key Environment Variables (`apps/api/.env`)

```env
GEMINI_API_KEY=...
GEMINI_MODEL_ID=gemini-2.5-flash-lite
DATABASE_URL=postgresql://...
SUPABASE_URL=...
SUPABASE_SERVICE_KEY=...

# MAF / AF
USE_MAF=1
AF_ENABLED=1
AF_AGENTS_MODE=active        # shadow | active
AF_MODEL_PROVIDER=gemini
AF_MODEL_ID=gemini-2.5-flash-lite
AF_SEED=42
AF_TEMPERATURE=0.0
AF_MAX_HISTORY_MESSAGES=18   # hard cap on message history
AF_HISTORY_KEEP_TAIL=8
REPLAY_MODE=0                # set to 1 for replay-only mode
```

---

## Project Structure

```
aimares/
├── apps/
│   ├── api/                  # FastAPI backend
│   │   ├── af/               # 🤖 AF integration layer (NEW)
│   │   │   ├── runtime.py    #   ChatAgent builder + run_agent() + history cap
│   │   │   ├── gemini.py     #   GeminiChatClient (BaseChatClient extension)
│   │   │   ├── session.py    #   AF session/thread ID management (DB-persisted)
│   │   │   ├── runner.py     #   Node dispatcher (routes to AF agent handlers)
│   │   │   ├── agents/       #   6 AF agent wrappers (SA, BA, UIUX, LeadDev, Validator, Gap)
│   │   │   ├── tools/        #   AF tool declarations + role allowlist policies
│   │   │   └── middleware/   #   Quality gate (vague language + metrics)
│   │   │
│   │   ├── maf/              # MAF workflow runner
│   │   │   ├── runner.py     #   run_with_maf() — full 8-node workflow
│   │   │   ├── state/        #   RunState, RunConfig, contracts (Pydantic)
│   │   │   └── tools/        #   tool_dda_prepare, tool_rag_search, tool_compose_bundle
│   │   │
│   │   ├── orchestrator/     # Trace, manifest, checksums, store
│   │   │   ├── bundle_manifest.py  # manifest.json + checksums.txt + consistency check
│   │   │   ├── trace.py            # emit_trace()
│   │   │   ├── trace_sink.py       # DB + JSONL persistence
│   │   │   └── store.py            # TRACE_IDX, seed_trace_idx_from_db()
│   │   │
│   │   ├── dda/              # L1: Domain-Driven Agent subsystem
│   │   ├── rag/              # L2: RAG subsystem (FAISS, manifests)
│   │   ├── validate/         # L4: Quality & governance
│   │   ├── composer/         # L5: Artifact composer
│   │   ├── observability/    # L6: Logging, metrics, health
│   │   ├── routers/          # FastAPI routers
│   │   │   ├── maf.py        #   /maf/hello, /replay, /resume, /threads, /checkpoints
│   │   │   └── ...
│   │   └── tests/
│   │       └── phase10/      # 57 tests (40 base + 17 Phase G)
│   │
│   └── ui/                   # Next.js frontend
│
├── docs/maf/
│   ├── AF_INTEGRATION_PLAN_FULL.md
│   ├── PHASE-G-IMPLEMENTATION.md   # Phase G + 2026-02-25 fixes
│   └── PHASE0_TO_PHASE10_COMPLETE.md
│
├── docs/architecture/ARCHITECTURE.md
├── docs/progress/PROGRESS.md
└── docker-compose.yml
```

---

## Tech Stack

| Component | Technology |
|-----------|------------|
| Frontend  | Next.js, React 19, TypeScript, Tailwind CSS |
| Backend   | FastAPI, Python 3.10, Pydantic v2, Uvicorn |
| Agent Framework | Microsoft Agentic Framework (`agent-framework`) |
| LLM | Gemini 2.5 Flash Lite (via `GeminiChatClient`) |
| RAG | FAISS, sentence-transformers (`all-MiniLM-L6-v2`) |
| Database | PostgreSQL via Supabase (pgBouncer pooler) |
| Storage | Supabase Storage (signed URLs, 1-hr expiry) |
| Orchestration | MAF 8-node deterministic workflow graph |

---

## MAF API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/maf/hello` | POST | Start a new MAF run (returns `run_id` even on crash) |
| `/maf/replay/{run_id}` | POST | Replay compose from last checkpoint (no LLM) |
| `/maf/resume/{run_id}` | POST | Resume a crashed run from last checkpoint |
| `/maf/threads/{run_id}` | GET | List all agent threads for a run |
| `/maf/threads/{run_id}/{agent}` | GET | Get full message thread for an agent |
| `/maf/checkpoints/{run_id}` | GET | List all checkpoints for a run |
| `/maf/download/{run_id}` | GET | Get signed artifact URLs |
| `/maf/bundle/{run_id}` | GET | Redirect to signed bundle.zip URL |

---

## Test Suite

```bash
cd apps/api
.venv\Scripts\python.exe -m pytest tests/phase10/ -v
# 57 passed, 3 skipped (live-server skips, expected)
```

---

## Documentation Map

| Document | Description |
|----------|-------------|
| [ARCHITECTURE.md](docs/architecture/ARCHITECTURE.md) | System design L0–L6 + AF integration |
| [PROGRESS.md](docs/progress/PROGRESS.md) | Phase checklist, decision log |
| [docs/maf/PHASE-G-IMPLEMENTATION.md](docs/maf/PHASE-G-IMPLEMENTATION.md) | Phase G + post-G fixes detail |
| [docs/maf/AF_INTEGRATION_PLAN_FULL.md](docs/maf/AF_INTEGRATION_PLAN_FULL.md) | Full AF integration plan (Phases A–G) |
| [docs/maf/PHASE0_TO_PHASE10_COMPLETE.md](docs/maf/PHASE0_TO_PHASE10_COMPLETE.md) | Complete phase-by-phase implementation report |

---

## License

Final Year Project (FYP) — Educational use.
