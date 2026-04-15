# 🧱 L6 — Storage & Ops Implementation Guide

**Project:** AIMARES — AI‑Assisted Multi‑Agent Requirements Engineering System  
**Layer:** L6 (Persistence, Storage, Replay, Ops)  
**Status:** Implementation‑ready (Final FYP Layer)

---

## 1. Purpose of L6

L6 upgrades AIMARES from an in‑memory, demo‑oriented system to a persistent, replayable, audit‑ready platform.

📌 **L6 is responsible for:**

- Durable storage of sessions, runs, traces, and artifacts
- Long‑term download & replay of generated outputs
- Deterministic auditing (trace replay, checksums)
- Production‑like separation of compute vs storage

⚠️ **L6 does not change AI logic (L1–L5).** It only persists and operationalizes outputs.

---

## 2. Design Principles

### 📌 Determinism Preserved
- Same input + same config → same artifacts
- Trace order (`idx`) is canonical

### 📌 Append‑only Trace
- Trace events are never mutated
- `trace.jsonl` is ground truth

### 📌 Storage Abstraction
- Storage backend is pluggable (Supabase / FS)

### 📌 Run‑centric Model
- `run_id` is the primary key for all artifacts and traces

---

## 3. Technology Choice (Final)

### ✅ Selected Option (Long‑term + Free)

- **Database:** Supabase Postgres (Free tier)
- **Object Storage:** Supabase Storage (Free tier)
- **API Runtime:** Existing FastAPI service

### Why this choice

- DB + Storage unified
- Public / signed download URLs
- Industry‑standard architecture
- No vendor lock‑in at code level

---

## 4. L6 Architecture Overview

```
L0 UI (Next.js)
   │
   ▼
L0 API Gateway (FastAPI)
   │
   ▼
L3 Orchestrator ──▶ L4 Quality ──▶ L5 Composer
   │                    │              │
   └──────────▶ L6 Storage & Ops ◀──────┘
                     │
        ┌────────────┴────────────┐
        ▼                         ▼
 Supabase Postgres          Supabase Storage
```

---

## 5. Database Schema (Postgres)

### 5.1 `sessions`

```sql
id UUID PRIMARY KEY
title TEXT
brief TEXT
domain_hint TEXT NULL
created_at TIMESTAMP
updated_at TIMESTAMP
```

### 5.2 `runs`

```sql
id UUID PRIMARY KEY
session_id UUID REFERENCES sessions(id)
status TEXT  -- pending | running | completed | failed
config_json JSONB
domain TEXT
summary TEXT
stats_json JSONB
bundle_version INT
bundle_checksum TEXT
created_at TIMESTAMP
updated_at TIMESTAMP
```

### 5.3 `trace_events`

```sql
id UUID PRIMARY KEY
run_id UUID REFERENCES runs(id)
idx INT
agent TEXT
type TEXT
ts TIMESTAMP
data_json JSONB

UNIQUE(run_id, idx)
```

**Indexes:**
- `(run_id, idx)` unique
- `(session_id, created_at)` on runs
- `(run_id, type)` for filtering

### 5.4 `artifacts`

```sql
id UUID PRIMARY KEY
run_id UUID REFERENCES runs(id)
kind TEXT
storage_key TEXT
content_type TEXT
bytes INT
sha256 TEXT
created_at TIMESTAMP
```

**Artifact kinds:**
- `stories_md`
- `srs_md`
- `matrix_csv`
- `bundle_zip`
- `trace_jsonl`
- `quality_json`
- `gaps_json`
- `bundle_json`

---

## 6. Alembic & SQLAlchemy Setup

### 6.1 Dependencies

Add to `requirements.txt`:

```
sqlalchemy
psycopg2-binary
alembic
```

### 6.2 Folder Structure

```
apps/api/db/
 ├── session.py      # engine + SessionLocal
 ├── models.py       # ORM models
 └── repo.py         # CRUD helpers

apps/api/alembic/
 ├── versions/
 └── env.py
```

### 6.3 Migration

```bash
alembic revision --autogenerate -m "init l6 schema"
alembic upgrade head
```

---

## 7. Object Storage (Supabase)

### 7.1 Bucket

- **Bucket name:** `exports`
- **Visibility:** private (signed URLs preferred)

### 7.2 Storage Key Convention

```
exports/{run_id}/bundle.zip
exports/{run_id}/trace.jsonl
exports/{run_id}/quality.json
exports/{run_id}/gaps.json
```

### 7.3 Storage Adapter Interface

```python
class StorageAdapter:
    def put_bytes(self, key: str, data: bytes, content_type: str) -> ArtifactMeta
    def get_bytes(self, key: str) -> bytes
    def get_url(self, key: str) -> str | None
    def exists(self, key: str) -> bool
```

**Implementations:**
- **Option A:** Railway Volume (filesystem)
- **Option B:** Supabase Storage (cloud)

---

## 8. trace.jsonl (Durable Trace Log)

### 8.1 Purpose

- Exact replay of a run
- Deterministic audit
- Debugging & golden tests

### 8.2 Format (Append‑only)

Each line is a canonical `TraceEvent`:

```jsonl
{"idx":0,"ts":"2026-01-13T10:00:00Z","agent":"DomainDetector","type":"domain_detected","data":{}}
{"idx":1,"ts":"2026-01-13T10:00:01Z","agent":"RAG","type":"rag_search","data":{"k":10,"hits":10}}
{"idx":2,"ts":"2026-01-13T10:00:04Z","agent":"SystemAnalyst","type":"agent_complete","data":{"context_pack_version":1}}
```

### 8.3 Write Strategy

On every `emit_trace()`:

1. Push to SSE queue (existing)
2. Insert into `trace_events` table
3. Append to `trace.jsonl`

---

## 9. Orchestrator Integration Changes

### 9.1 On Run Start

- Insert row into `runs` (status = `running`)

### 9.2 During Pipeline

- Persist each trace event

### 9.3 On Success

- Store artifacts in Supabase Storage
- Insert artifact metadata rows
- Update run `status = completed`

### 9.4 On Failure

- Write error trace
- Update run `status = failed`

---

## 10. API Endpoints (L6)

### 10.1 New Endpoints

```
GET  /runs/{run_id}
GET  /runs/{run_id}/artifacts
GET  /runs/{run_id}/trace
GET  /sessions/{session_id}/runs
```

### 10.2 Updated Endpoint

```
GET /download/{run_id}
```

- Source artifacts from Supabase Storage

---

## 11. Determinism & Golden Runs

### 11.1 Persist Inputs

Store in DB:

- Brief (title, scope, constraints)
- Resolved domain (auto + override)
- Model config (provider, model, seed, temp)

### 11.2 Checksums

- Artifact SHA‑256
- Bundle checksum
- Optional: trace checksum

Enables regression testing and examiner‑defensible replay.

---

## 12. Non‑Goals (Explicit)

- ❌ No auth / RBAC (future)
- ❌ No analytics dashboards
- ❌ No background schedulers
- ❌ No billing / quotas

---

## 13. Definition of Done (L6)

- ✅ Runs survive server restarts
- ✅ Artifacts downloadable after completion
- ✅ Trace replayable from DB or JSONL
- ✅ Multiple runs per session supported
- ✅ Zero change to AI logic (L1–L5)

---

# 📋 L6 Implementation Phases

## Phase 1 — Database Design (Postgres) 📊✅

### ✅ 1.1 Tables (Recommended Minimal Schema)

**sessions**
- `id` (uuid, PK)
- `title`
- `brief`
- `domain_hint` (nullable)
- `created_at`, `updated_at`

**runs**
- `id` (uuid, PK)
- `session_id` (FK)
- `status` (pending|running|completed|failed)
- `config_json` (jsonb) ← provider/model/temp/seed
- `domain` (text)
- `summary` (text)
- `stats_json` (jsonb)
- `bundle_version` (int)
- `bundle_checksum` (text)
- `created_at`, `updated_at`

**trace_events**
- `id` (uuid PK) (or bigserial + stable event_id in json)
- `run_id` (FK)
- `idx` (int) ← deterministic order
- `ts` (timestamp)
- `agent` (text)
- `type` (text)
- `data_json` (jsonb)

**artifacts**
- `id` (uuid PK)
- `run_id` (FK)
- `kind` (stories_md|srs_md|matrix_csv|bundle_zip|trace_jsonl|quality_json|gaps_json|bundle_json)
- `storage_key` (text)
- `content_type` (text)
- `bytes` (int)
- `sha256` (text)
- `created_at`

---

## Phase 2 — SQLAlchemy + Alembic Setup 🧩✅

### ✅ 2.1 Add dependencies

In `apps/api/requirements.txt`:

```
sqlalchemy
psycopg2-binary
alembic
```

### ✅ 2.2 Create DB module

Create:
- `apps/api/db/session.py`
- `apps/api/db/models.py`
- `apps/api/db/repo.py`

**Decision:** synchronous SQLAlchemy is simplest (FastAPI supports it fine). Async is doable but adds complexity.

### ✅ 2.3 Alembic

Create:
- `apps/api/alembic.ini`
- `apps/api/alembic/` folder

```bash
alembic revision --autogenerate -m "init l6 schema"
alembic upgrade head
```

---

## Phase 3 — Storage Adapter (Object Store) 📦✅

📌 Keep it clean: create one interface and two implementations.

### ✅ 3.1 Interface

`apps/api/storage/base.py`

```python
class StorageAdapter:
    def put_bytes(self, key: str, data: bytes, content_type: str) -> ArtifactMeta
    def get_bytes(self, key: str) -> bytes
    def get_url(self, key: str) -> str | None
    def exists(self, key: str) -> bool
```

### ✅ 3.2 Implementation Options

**✅ Option A — Railway Volume (fastest to ship)**
- Store files at `/data/exports/{run_id}/...`
- Save `storage_key` as filesystem path

**✅ Option B — Supabase Storage (better for real deployment)**
- Store artifacts in bucket: `exports/`
- Save `storage_key` as supabase object key

---

## Phase 4 — trace.jsonl (Durable Trace Log) 🔍✅

### 📌 Why you need it

- DB holds structured queryable trace
- JSONL holds exact append-only "ground truth" for replay/debug
- Helps deterministic verification ("same input → same trace")

### ✅ 4.1 Format (one JSON per line)

Each line is exactly your `TraceEvent` shape from UI contracts:

```jsonl
{"idx":0,"ts":"2026-01-13T10:00:00Z","agent":"DomainDetector","type":"domain_detected","data":{"final_domain":"hospital","confidence":0.92}}
{"idx":1,"ts":"2026-01-13T10:00:01Z","agent":"RAG","type":"rag_search","data":{"k":10,"hits":10}}
{"idx":2,"ts":"2026-01-13T10:00:04Z","agent":"SystemAnalyst","type":"agent_complete","data":{"context_pack_version":1}}
```

### ✅ 4.2 When to write

Every time you `emit_trace()`:

1. Push to SSE queue ✅ (already)
2. Insert into DB ✅ (new)
3. Append to JSONL ✅ (new)

### ✅ 4.3 Path standard

`trace.jsonl` stored as an artifact:

- **FS:** `/data/exports/{run_id}/trace.jsonl`
- **Supabase key:** `exports/{run_id}/trace.jsonl`

---

## Phase 5 — Persisting Runs + Bundle Metadata 🧠✅

### ✅ 5.1 Update orchestrator store flow

Right now you have an in-memory store for status + trace queues. Keep it, but add DB writes:

📌 In `run_brief_pipeline()`:

**On start:**
- Create `Run` row `status=running`

**On each step:**
- Write trace events

**On completion:**
- Store bundle metadata (domain, stats, summary)
- Store artifact pointers (zip, md, json, csv)
- Set `Run` `status = completed`

**On exception:**
- Write failure trace + set `status = failed`

---

## Phase 6 — Download & Replay Endpoints 🌐✅

### ✅ 6.1 `/download/{run_id}/info`

You already implemented extended info returning L4 reports to UI. Keep it, but source from DB when available.

### ✅ 6.2 Add these endpoints (recommended)

```
GET /runs/{run_id} → run metadata + bundle summary
GET /runs/{run_id}/artifacts → list artifacts with links
GET /runs/{run_id}/trace → returns full trace (from DB or JSONL)
GET /sessions/{session_id}/runs → run history
```

📌 **UI benefit:** "Run history" tab later.

---

## Phase 7 — Determinism & Golden Session Support 🧪✅

### ✅ 7.1 Persist run inputs

Store:
- Input brief (title/scope/constraints)
- Resolved domain (auto + override)
- Run config (seed/temp/model)
- Versions: `ontology_ref`, `glossary_version`, `embedding_model`, etc.

📌 This makes replay defensible in viva.

### ✅ 7.2 Golden session

A golden session is:
- Fixed input
- Fixed config
- Expected trace hash + artifact hashes

Store:
- `bundle_checksum`
- `trace_sha256`
- Per artifact `sha256`

---

## ⚠️ Common Pitfalls (avoid these)

### ⚠️ Writing trace from multiple async tasks without ordering
✅ **Fix:** single `emit_trace()` that assigns `idx` sequentially per run.

### ⚠️ Non-deterministic timestamps
✅ **Fix:** timestamps are okay to vary, but `idx` order and content must match for "deterministic replay".

### ⚠️ Mixing "session_id" and "run_id" everywhere
✅ **Fix:** L6 should treat `run_id` as primary key for artifacts + traces.

---

## ✅ L6 Deliverables Checklist

### 📌 What L6 will add (minimum)

- ✅ Postgres tables (sessions, runs, trace_events, bundles, artifacts)
- ✅ Alembic migrations + SQLAlchemy models
- ✅ Storage adapter interface:
  - Option A: Railway Volume (fastest)
  - Option B: Supabase Storage (production-friendly)
- ✅ `trace.jsonl` writing per run
- ✅ Replay endpoints:
  - `GET /runs/{id}`
  - `GET /trace/{id}` (from DB or jsonl)
  - `GET /download/{id}` (from object storage)

---

## 🧭 L6 Architecture Placement

📌 **L6 sits under everything:**

- L0 UI calls L0 API
- L3 orchestrator runs pipeline
- L4 produces reports
- L5 produces artifacts
- ✅ **L6 persists the "truth":** run history, artifacts, trace, metadata

---

---

## Phase 8 — FAISS Packaging + Pinning 🎯✅

### Overview

Step 4 implements deterministic RAG index builds with versioning, manifest verification, and run pinning for exact replay.

### ✅ 8.1 Versioned Index Structure

```
rag/build/
├── manifest.json          # Legacy (backward compatible)
├── chunks.parquet
├── vectors.faiss
│
└── hospital/              # Versioned structure
    └── 1.0.0/             # glossary_version
        └── 20260127-223309/   # index_version (timestamp)
            ├── vectors.faiss
            ├── meta.parquet
            ├── manifest.json
            └── manifest.sha256
```

### ✅ 8.2 RAG Manifest Schema (v1)

```json
{
  "schema_version": "rag-manifest/v1",
  "domain": "hospital",
  "glossary_version": "1.0.0",
  "index_version": "20260127-223309",
  "built_at_utc": "2026-01-27T22:33:09Z",
  
  "embedding": {
    "model": "sentence-transformers/all-MiniLM-L6-v2",
    "dims": 384,
    "normalize": true,
    "batch_size": 64
  },
  
  "chunking": {
    "chunk_size": 512,
    "overlap": 50,
    "splitter": "story-level"
  },
  
  "faiss": {
    "index_type": "FlatIP",
    "params": {"k_default": 10}
  },
  
  "corpus": {
    "source_identity": "abc123...",
    "total_chunks": 34,
    "domains": ["hospital"]
  },
  
  "files": {
    "vectors.faiss": {"sha256": "...", "bytes": 12345},
    "meta.parquet": {"sha256": "...", "bytes": 6789},
    "manifest.json": {"sha256": "...", "bytes": 1234}
  },
  
  "build_fingerprint": {
    "git_sha": "abc123def456",
    "config_fingerprint": "xyz789..."
  }
}
```

### ✅ 8.3 Database Changes

**New Column:** `runs.rag_manifest_hash`
- SHA-256 hash of the RAG manifest used for the run
- Enables exact replay using the same FAISS index version

**Migration:**
```python
op.add_column("runs", sa.Column("rag_manifest_hash", sa.String(), nullable=True))
op.create_index("ix_runs_rag_manifest_hash", "runs", ["rag_manifest_hash"])
```

**Repository Functions:**
- `create_run(..., rag_manifest_hash=...)` - Set at creation
- `update_run_rag_manifest(db, run_id, rag_manifest_hash)` - Pin after RAG load
- `get_runs_by_rag_manifest(db, hash)` - Find runs using specific index

### ✅ 8.4 FAISS Builder

**Module:** `apps/api/rag/builder.py`

```python
class FaissIndexBuilder:
    def __init__(self, domain, glossary_version, index_version, build_dir, ...):
        ...
    
    def build(self, chunks: List[ChunkInput]) -> str:
        """Returns: rag_manifest_hash (SHA-256 for pinning)"""
```

**Key Features:**
- Immutable builds (never overwrite existing versions)
- Deterministic chunk ordering (sorted by chunk_id)
- Comprehensive manifest with provenance
- SHA-256 checksums for all files

### ✅ 8.5 RAG Index Loader

**Module:** `apps/api/rag/index.py`

```python
class RagIndexLoader:
    def __init__(self, pinned_manifest_hash=None, verify_checksums=True):
        ...
    
    def load(self) -> None  # Load with manifest verification
    def search(self, query, filters, k) -> Tuple[List[RagHit], Dict]
    def get_identity(self) -> IndexIdentity
    def get_manifest_hash(self) -> str
```

**Pinned Version Support:**
1. When `pinned_manifest_hash` is set, loader searches for matching index
2. Verifies manifest hash matches before loading
3. Optionally verifies file checksums against manifest
4. Raises `IndexNotFoundError` if pinned version not found
5. Raises `ManifestVerificationError` if integrity check fails

### ✅ 8.6 API Enhancements

**`/rag/ready` Response:**
```json
{
  "ready": true,
  "rag_manifest_hash": "ac7db3bc...",
  "identity": {
    "domain": "hospital",
    "glossary_version": "1.0.0",
    "index_version": "20260127-223309",
    "total_chunks": 34,
    "built_at_utc": "2026-01-27T22:33:09Z"
  }
}
```

**New `/version` Endpoint:**
```json
{
  "api_version": "0.1.0",
  "git_sha": "abc123",
  "rules_version": "v1.0",
  "glossary_version": "1.0.0",
  "index_version": "20260127-223309",
  "rag_manifest_hash": "ac7db3bc..."
}
```

### ✅ 8.7 Runner Integration

**Automatic Pinning:**
```python
# In runner.py
rag_hits, rag_manifest_hash = _get_rag_hits(domain_pack, brief, k=8)

if rag_manifest_hash and db:
    repo.update_run_rag_manifest(db, run_id=run_id, rag_manifest_hash=rag_manifest_hash)
```

### ✅ 8.8 Acceptance Tests

- **Test G:** Manifest Integrity - verify file hashes match manifest
- **Test H:** Pin Respected - replays use exact pinned version
- **Test I:** Rollback Works - can switch between index versions
- **Test:** Tampering Detection - modified manifest raises error

---

## References

- [ARCHITECTURE.md](../architecture/ARCHITECTURE.md)
- [DEPLOYMENT.md](../deployment/DEPLOYMENT.md)
- [PROGRESS.md](../progress/PROGRESS.md)
- [README.md](../../README.md)
- [RULES.md](../../RULES.md)
- [L6-IMPLEMENTATION-REPORT.md](L6-IMPLEMENTATION-REPORT.md)
