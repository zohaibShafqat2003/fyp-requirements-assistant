# AIMARES — RAG Subsystem: Complete Implementation Reference

> **Layer**: L2 — Retrieval-Augmented Generation  
> **Status**: ✅ Complete  
> **Location**: `apps/api/rag/`  
> **Last Updated**: 2026-03-11

---

## Table of Contents

1. [Overview](#1-overview)
2. [Directory Structure](#2-directory-structure)
3. [Data Contracts (Pydantic Models)](#3-data-contracts-pydantic-models)
4. [Corpus & Data Layout](#4-corpus--data-layout)
5. [Glossary Normalization](#5-glossary-normalization)
6. [Embedding Model](#6-embedding-model)
7. [Ingest Pipeline (Legacy v1)](#7-ingest-pipeline-legacy-v1)
8. [Offline Build Pipeline (v2 — Versioned)](#8-offline-build-pipeline-v2--versioned)
9. [Index Loader (`RagIndexLoader`)](#9-index-loader-ragindexloader)
10. [Search Flow (End-to-End)](#10-search-flow-end-to-end)
11. [Versioning & Run Pinning](#11-versioning--run-pinning)
12. [Global Singleton & Pinned Cache](#12-global-singleton--pinned-cache)
13. [FAISS Index Details](#13-faiss-index-details)
14. [API Endpoints](#14-api-endpoints)
15. [Manifest Schema v1](#15-manifest-schema-v1)
16. [MAF Integration — `inject_rag` & Provider Layer](#16-maf-integration--inject_rag--provider-layer)
17. [AF Integration — Tool Declaration & Policy](#17-af-integration--tool-declaration--policy)
18. [Full Architecture: RAG in the Pipeline](#18-full-architecture-rag-in-the-pipeline)
19. [Error Handling](#19-error-handling)
20. [Known Limitations & Future Work](#20-known-limitations--future-work)

---

## 1. Overview

The RAG subsystem gives AI agents **semantic retrieval access to a domain-specific knowledge corpus**. Instead of relying purely on the LLM's parametric memory, each agent query is grounded in real, curated domain stories retrieved from a FAISS vector index.

### What It Does

```
Agent query (natural language)
       │
       ▼
Glossary Normalization        ← synonym replacement + stop-term removal
       │
       ▼
Sentence-Transformer Embedding (all-MiniLM-L6-v2, 384-dim)
       │
       ▼
FAISS FlatIP cosine search    ← L2-normalised inner-product = cosine similarity
       │
       ▼
Domain + journey + persona filtering
       │
       ▼
Top-k RagHit objects          ← title, story snippet, score, metadata
       │
       ▼
Injected into agent system prompt as context chunks
```

### Design Principles

| Principle | Implementation |
|-----------|----------------|
| **Determinism** | Fixed embedding model + glossary version pinned per run |
| **Integrity** | SHA-256 checksums on every build artifact + manifest hash |
| **Immutability** | Build pipeline refuses to overwrite an existing index version |
| **Versioning** | Every index has `domain/glossary_version/index_version/` path |
| **Run Pinning** | `runs.rag_manifest_hash` stores the exact index used for replay |
| **Graceful Degradation** | `is_ready()` returns `False` rather than crashing at startup |

---

## 2. Directory Structure

```
apps/api/rag/
├── __init__.py
├── models.py           # Pydantic data contracts (StoryDocRaw, RagHit, etc.)
├── glossary.py         # DomainGlossary + normalize_text()
├── embeddings.py       # @lru_cache singleton embedding model loader
├── ingest.py           # Legacy v1 ingestion (flat build, no versioning)
├── builder.py          # v2 FaissIndexBuilder — versioned, offline, immutable
├── index.py            # RagIndexLoader — load, verify, search, pin
├── manifest.py         # Legacy manifest builder (used by ingest.py)
├── check_health.py     # CLI health checker for the loaded index
│
├── data/
│   └── hospital/
│       ├── stories.jsonl          # Source corpus (34 hospital user stories)
│       └── domain-glossary.yaml  # Synonyms, stop-terms, canonical terms
│
└── build/                         # Runtime build output
    └── hospital/
        └── 1.0.0/                 # glossary_version
            └── 20260127-223309/   # index_version (timestamp)
                ├── vectors.faiss  # FAISS FlatIP index
                ├── meta.parquet   # Chunk metadata (pandas DataFrame)
                ├── manifest.json  # Full provenance manifest
                └── manifest.sha256 # SHA-256 of manifest.json (for pinning)
```

---

## 3. Data Contracts (Pydantic Models)

All in `rag/models.py`.

### `StoryDocRaw` — Source corpus document

Directly matches each line in `stories.jsonl`.

```python
class StoryDocRaw(BaseModel):
    id: str                            # e.g. "hosp-001"
    domain: str                        # e.g. "hospital"
    journey: str                       # e.g. "opd"
    persona: str                       # e.g. "patient"
    agent: Optional[str]               # optional DDA agent name
    kind: Optional[str]                # e.g. "user_story"
    title: str                         # short story title
    body: str                          # full user story text
    business_objective: Optional[str]
    process_flow: Optional[str]
    acceptance_criteria: Optional[List[str]]
    tags: List[str]
    source: Optional[str]
    created_at: Optional[datetime]
    updated_at: Optional[datetime]
```

### `StoryDocIndexed` — Row stored in `chunks.parquet` (legacy ingest)

Used by the **legacy `ingest.py`** pipeline. Saved to `build/chunks.parquet`.

```python
class StoryDocIndexed(BaseModel):
    id: str
    domain: str
    journey: str
    persona: str
    title: str
    tags: List[str]
    source: Optional[str]
    body: str                  # normalized body (post-glossary)
    business_objective: Optional[str]
    process_flow: Optional[str]
    acceptance_criteria: Optional[List[str]]
    content_hash: str          # SHA-256 of domain|journey|persona|title|body
    glossary_version: str      # version of glossary used at index time
    embedding_model: str       # model used to produce the vector
    created_at: Optional[datetime]
    updated_at: Optional[datetime]
    policy_flags: Dict[str, Any]   # e.g. {"phi_redacted": True}
```

> ⚠️ **v2 builder note**: The v2 `FaissIndexBuilder` does **not** use `StoryDocIndexed`. It writes a slimmer `meta.parquet` directly from `ChunkInput` dicts — see §13 for exact columns.

### `RagSearchFilters` — Search filter parameters

```python
class RagSearchFilters(BaseModel):
    domain: str                  # REQUIRED — hard filter by domain
    journey: Optional[str]       # exact match filter
    persona: Optional[str]       # exact match filter
    tags: Optional[List[str]]    # intersection filter (any tag must match)
    since: Optional[datetime]    # updated_at >= since
    until: Optional[datetime]    # updated_at <= until
```

### `RagHit` — Single search result

```python
class RagHit(BaseModel):
    id: str
    title: str
    score: float                    # cosine similarity score (inner product post-L2-norm)
    domain: str
    journey: str
    persona: str
    tags: List[str]
    source: Optional[str]
    snippet: str                    # first 260 chars of normalized body
    normalized_terms_used: List[str] # glossary terms applied to the query
    glossary_version: str
    embedding_model: str
    content_hash: str
    updated_at: Optional[datetime]
```

### `RagSearchRequest` / `RagSearchResponse`

```python
class RagSearchRequest(BaseModel):
    query: str
    k: int = 10
    filters: RagSearchFilters
    mmr: Optional[bool] = False  # placeholder (not yet implemented)

class RagSearchResponse(BaseModel):
    hits: List[RagHit]
    corpus_version: str
    index_type: str
    index_params: Dict[str, Any]
```

---

## 4. Corpus & Data Layout

### Hospital Domain Corpus

**File**: `rag/data/hospital/stories.jsonl`  
**Format**: JSON Lines — one `StoryDocRaw` per line  
**Current Size**: **34 curated hospital user stories**

**Journey distribution** (approximate):
| Journey | Description |
|---------|-------------|
| `opd` | Outpatient appointments, doctor selection, slot booking |
| `labs` | Lab test ordering, results retrieval |
| `ipd` | Inpatient admission, ward management, discharge |
| `billing` | Insurance claims, payment processing, invoices |

Each story has:
- Unique ID (`hosp-NNN`)
- `body`: full "As a [persona], I want to..." user story text
- `acceptance_criteria`: list of testable ACs
- `tags`: domain-specific labels

### Domain Glossary

**File**: `rag/data/hospital/domain-glossary.yaml`

```yaml
glossary_version: "1.0.0"
domains:
  hospital:
    canonicals:
      appointment:
        synonyms: [booking, slot, schedule, visit]
      patient:
        synonyms: [client, user, person]
      doctor:
        synonyms: [physician, consultant, specialist, dr]
      ...
    stop_terms:
      - the
      - a
      - is
      - to
      ...
    verbs: [book, register, view, cancel, update, ...]
    entities: [patient, doctor, nurse, receptionist, ...]
```

---

## 5. Glossary Normalization

**Module**: `rag/glossary.py`

### `DomainGlossary`

Loaded from YAML. Provides:
- `get_synonym_map(domain)` → `{synonym: canonical}` mapping
- `get_stop_terms(domain)` → list of tokens to drop
- `list_domains()` → available domains

### `normalize_text(text, domain, glossary) → (normalized, terms_used)`

**Algorithm:**

```python
def normalize_text(text, domain, glossary):
    text = text.lower()
    syn_map = glossary.get_synonym_map(domain)   # {synonym: canonical}
    stop_terms = set(glossary.get_stop_terms(domain))

    tokens = text.split()
    norm_tokens = []
    normalized_terms_used = []

    for tok in tokens:
        base = syn_map.get(tok, tok)  # synonym → canonical, else keep
        if base in stop_terms:
            continue                  # drop stop terms
        norm_tokens.append(base)
        normalized_terms_used.append(base)

    # deduplicate terms while preserving order
    normalized_terms_used = list(dict.fromkeys(normalized_terms_used))
    return " ".join(norm_tokens), normalized_terms_used
```

**Applied at two points:**
1. **Index build time** — body text is normalized before embedding so the index vectors match the query space
2. **Query time** — the user query is normalized the same way before encoding

This ensures vocabulary alignment: "booking" and "appointment" are both mapped to `appointment`, preventing false negatives.

---

## 6. Embedding Model

**Module**: `rag/embeddings.py`

```python
@lru_cache(maxsize=1)
def get_embed_model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer("all-MiniLM-L6-v2")
```

| Property | Value |
|----------|-------|
| **Model** | `sentence-transformers/all-MiniLM-L6-v2` |
| **Embedding dimension** | 384 |
| **Max input length** | 256 tokens |
| **Similarity metric** | Cosine (via L2-normalized inner product) |
| **Load strategy** | `@lru_cache(maxsize=1)` — loaded once per process, reused across all agents |
| **Lazy load** | Not loaded at startup; first call to any RAG function triggers load |

**Why `all-MiniLM-L6-v2`?**
- Fast inference (6-layer MiniLM, ~22M params)
- Good semantic retrieval quality on short text (user stories are short)
- No GPU required — runs on CPU in dev/CI environments
- ~90 MB memory footprint

> **Note**: The same model **must** be used at both build time and query time to keep vectors comparable. The model name is stored in `manifest.json` and in every `meta.parquet` row for verification.

---

## 7. Ingest Pipeline (Legacy v1)

**Module**: `rag/ingest.py`  
**Output**: Flat `build/` directory (no versioning)

```
python -m rag.ingest
```

**Steps:**

| Step | Action |
|------|--------|
| 1 | Load `data/hospital/stories.jsonl` → `List[StoryDocRaw]` |
| 2 | Load `domain-glossary.yaml` → `DomainGlossary` |
| 3 | For each story: normalize body, compute `content_hash = SHA-256(domain|journey|persona|title|body)` |
| 4 | Deduplicate by `content_hash` (skip duplicate stories) |
| 5 | Embed normalized bodies with `SentenceTransformer` |
| 6 | L2-normalize embeddings → FAISS `IndexFlatIP` → `build/vectors.faiss` |
| 7 | Save indexed docs → `build/chunks.parquet` |
| 8 | Write `build/manifest.json` (legacy schema) |

> **Legacy limitation**: No versioning, no immutability check, no SHA-256 artifact checksums, no manifest pinning. Use the v2 offline builder for all new builds.

---

## 8. Offline Build Pipeline (v2 — Versioned)

**Module**: `rag/builder.py`  
**Class**: `FaissIndexBuilder`

### Design Goals

- **Immutable outputs** — refuses to overwrite an existing index version
- **Versioned paths** — `build/<domain>/<glossary_version>/<index_version>/`
- **Comprehensive manifests** — provenance, config fingerprint, git SHA, corpus identity
- **Tamper-evidence** — SHA-256 of every artifact file, plus SHA-256 of the manifest itself

### Usage

```bash
# CLI
python -m rag.builder --domain hospital --version 20260225-120000

# Python
from rag.builder import build_index_offline
manifest_hash = build_index_offline(domain="hospital")
print(f"Pin hash: {manifest_hash}")
```

### Build Steps (inside `FaissIndexBuilder.build(chunks)`)

```
1. Validate no existing index at output path (immutability) → _validate_not_exists()
2. Create output dir: build/<domain>/<glossary_version>/<index_version>/
3. Sort chunks by chunk_id                  ← determinism
4. Embed all texts with SentenceTransformer ← batch_size=64, show_progress_bar=True
5. L2-normalize embeddings (_build_faiss_index)
6. Build FAISS index (FlatIP by default)
7. Write vectors.faiss
8. Write meta.parquet with columns:
     chunk_id, title, domain, journey, persona, tags,
     content_hash, embedding_model, embedding_dim
   (note: body/text, source, glossary_version NOT stored in v2 meta.parquet;
    the loader falls back to empty string for snippet construction)
9. Compute SHA-256 of vectors.faiss and meta.parquet
10. Build manifest.json (without manifest.json self-entry) and write it
11. Compute manifest_hash = SHA-256 of written manifest.json file
12. Add self-reference to manifest.files["manifest.json"] and re-write
13. Recompute final manifest_hash from the rewritten file (this is the pin hash)
14. Write manifest.sha256: "<hash>  manifest.json"
15. Return manifest_hash (use this for runs.rag_manifest_hash)
```

### Build Config (`BuildConfig`)

```python
{
    "domain": "hospital",
    "glossary_version": "1.0.0",       # from loaded glossary
    "index_version": "20260127-223309", # timestamp or explicit
    "embedding_model": "sentence-transformers/all-MiniLM-L6-v2",
    "embedding_dim": 384,
    "normalize_embeddings": True,
    "batch_size": 64,
    "chunk_size": 512,        # token budget per chunk (story-level chunking)
    "chunk_overlap": 50,
    "faiss_index_type": "FlatIP",  # also: "HNSW", "IVF"
    "faiss_params": {"k_default": 10}
}
```

### Supported FAISS Index Types

| Type | When to Use | Training Required |
|------|-------------|-------------------|
| `FlatIP` | Small corpus (< 10k), exact search | No |
| `HNSW` | Medium corpus (10k–500k), approximate, no GPU | No |
| `IVF` | Large corpus (>500k), must train | Yes |

**Current production index**: `FlatIP` (34 stories — exact search is fine)

---

## 9. Index Loader (`RagIndexLoader`)

**Module**: `rag/index.py`

### Class Overview

```python
class RagIndexLoader:
    """
    Two modes:
    1. Latest mode (pinned_manifest_hash=None) — loads most recently modified version
    2. Pinned mode (pinned_manifest_hash="abc...") — loads exact version by hash
    """
    def __init__(
        self,
        pinned_manifest_hash: Optional[str] = None,
        build_dir: Optional[Path] = None,
        verify_checksums: bool = True,
    ): ...
```

### Load Process

```
load()
  │
  ├── pinned? → _find_index_by_manifest_hash(hash)
  │                scan all build/<d>/<g>/<v>/manifest.json
  │                compute sha256(manifest.json bytes) == target_hash
  │
  └── latest? → _get_latest_index_dir()
                  scan all manifests, return dir with highest mtime
  │
  │
  ├── _verify_manifest(index_dir)
  │     load manifest.json bytes
  │     compute manifest_hash
  │     if pinned: assert hash matches
  │     if manifest.sha256 exists: assert recorded hash matches computed
  │
  ├── [verify_checksums=True] _verify_file_checksums(index_dir, manifest)
  │     for each file in manifest.files: compute sha256, assert == stored
  │
  ├── faiss.read_index(vectors.faiss)
  ├── pd.read_parquet(meta.parquet)
  ├── get_embed_model()               ← cached singleton
  ├── load_hospital_glossary()
  └── _build_identity()               ← IndexIdentity dataclass
```

### `IndexIdentity`

```python
@dataclass
class IndexIdentity:
    domain: str
    glossary_version: str
    index_version: str
    manifest_hash: str
    total_chunks: int
    embedding_model: str
    faiss_index_type: str
    built_at_utc: str
```

Returned by `GET /rag/ready` for health checks and observability.

### Search Method

```python
def search(self, query: str, filters: RagSearchFilters, k: int = 10) -> Tuple[List[RagHit], Dict]:
    # 0. Resolve domain aliases (DDA may return "healthcare", "finance", etc.)
    _DOMAIN_ALIASES = {
        "healthcare": "hospital",
        "health": "hospital",
        "hospital_management": "hospital",
        "finance": "hospital",   # fallback until a finance index is built
        "ecommerce": "hospital",
        "e-commerce": "hospital",
        "generic": "hospital",
    }
    domain = filters.domain
    if domain not in glossary.list_domains():
        domain = _DOMAIN_ALIASES.get(domain.lower(), domain)
    if domain not in glossary.list_domains():
        raise ValueError(f"Unknown domain: {domain}")

    # 1. Normalize query text using resolved domain
    norm_query, normalized_terms = normalize_text(query, domain, glossary)

    # 2. Encode query
    q_emb = model.encode([norm_query])
    faiss.normalize_L2(q_emb)

    # 3. FAISS search (over-fetch by 3x for filter budget)
    search_k = min(max(k * 3, k), total_docs)
    distances, indices = index.search(q_emb.astype("float32"), search_k)

    # 4. Apply filters (domain, journey, persona, tags, since/until)
    #    Note: _passes_filters checks row["domain"] against filters.domain (original)
    hits = []
    for score, idx in zip(distances[0], indices[0]):
        row = chunks_df.iloc[idx]
        if not _passes_filters(row, filters):  # compares row.domain vs filters.domain
            continue
        # Handle both legacy (body) and versioned (text) column names
        body = row.get("body") or row.get("text", "")
        snippet = body[:260] if body else ""
        # id: legacy uses "id", v2 builder uses "chunk_id"
        hit = RagHit(id=row.get("id") or row.get("chunk_id", ""), ...)
        hits.append(hit)
        if len(hits) >= k:
            break

    return hits, manifest
```

**Over-fetch ratio**: `search_k = k * 3` to ensure enough candidates remain after filtering.

> ⚠️ **Domain alias note**: The alias resolution inside `search()` remaps DDA domain names (e.g. `"healthcare"`) to the index domain (e.g. `"hospital"`). However `_passes_filters` compares `row["domain"]` against `filters.domain` (the **original** value), not the resolved alias. This can cause all hits to be filtered out when the DDA domain value differs from what was indexed. Workaround: the MAF layer always passes domain through `inject_rag` which gets `domain_id` from `DDA_Prepare` output.

---

## 10. Search Flow (End-to-End)

Full request path from API to returned hits:

```
POST /rag/search
  body: { "query": "patient appointment scheduling",
          "k": 8,
          "filters": { "domain": "hospital" } }
  │
  ▼
routers/rag.py::rag_search_endpoint()
  │
  ▼
rag.index.search(query, filters, k)
  │  (uses global singleton loader)
  ▼
RagIndexLoader.search()
  │
  ├── normalize_text("patient appointment scheduling", "hospital", glossary)
  │     → "patient appointment scheduling" (already canonical)
  │     → normalized_terms_used = ["patient", "appointment", "scheduling"]
  │
  ├── model.encode(["patient appointment scheduling"])
  │     → float32 array shape (1, 384)
  │
  ├── faiss.normalize_L2(q_emb)
  │
  ├── index.search(q_emb, k=24)    # search_k = 8 * 3
  │     → distances shape (1, 24)
  │     → indices shape (1, 24)
  │
  ├── for each (score, row):
  │     filter: row.domain == "hospital" ✓
  │     filter: no journey/persona/tags filter → pass
  │     build RagHit(id, title, score, snippet, ...)
  │
  └── return hits[:8], manifest
  │
  ▼
RagSearchResponse(hits=[...], corpus_version="...", index_type="FlatIP", ...)
  │
  ▼
{"ok": true, "data": {...}}
```

---

## 11. Versioning & Run Pinning

### Version Directory Structure

```
rag/build/
└── {domain}/
    └── {glossary_version}/       # e.g. "1.0.0"
        └── {index_version}/      # e.g. "20260127-223309"
            ├── vectors.faiss
            ├── meta.parquet
            ├── manifest.json
            └── manifest.sha256
```

Multiple versions can coexist safely — they are in separate directories.

### Pin Mechanism

```
Build Index
     │  FaissIndexBuilder.build(chunks)
     │
     ▼
manifest_hash = SHA-256(final manifest.json)
     │
     ▼
     Stored in runs.rag_manifest_hash column (DB)
     │
     ▼
Run Starts
     │  MAF runner calls: rag_search(..., pinned_manifest_hash=run.rag_manifest_hash)
     │
     ▼
RagIndexLoader(pinned_manifest_hash=...)
     │  _find_index_by_manifest_hash() → walks all versions
     │  verifies manifest SHA-256 matches
     │  verifies all artifact checksums
     ▼
Same FAISS version used → same search results → deterministic run
```

### Pinned Loader Cache

To avoid reloading FAISS artifacts for every per-node RAG call within one run:

```python
_pinned_loaders: dict[str, RagIndexLoader] = {}
_PINNED_CACHE_MAX = 8

def _get_pinned_loader(pinned_manifest_hash: str) -> RagIndexLoader:
    # Thread-safe LRU-style cache
    # Load outside lock (FAISS/parquet IO can take seconds)
    # Evicts oldest entry when > 8 entries
```

---

## 12. Global Singleton & Pinned Cache

```python
# Default (latest) index — one global loader per process
_global_loader: Optional[RagIndexLoader] = None

# Pinned loaders — one per manifest_hash, up to 8 cached
_pinned_loaders: dict[str, RagIndexLoader] = {}
_pinned_lock = threading.Lock()
_PINNED_CACHE_MAX = 8
```

### Public API (module-level functions)

```python
# Legacy / default search (uses global loader with latest index)
search(query, filters, k) → (hits, manifest)

# Pinned search (uses specific index version)
search_with_pinned_index(query, filters, k, pinned_manifest_hash) → (hits, manifest, actual_hash)

# Health
is_ready() → bool
    # Calls _get_global_loader().load(); returns False on any exception
    # Does NOT call load_artifacts() — that legacy function also delegates to _get_global_loader()
get_index_identity() → Optional[Dict]
    # Returns IndexIdentity.to_dict() or None
get_manifest_hash() → Optional[str]  # used by /rag/ready endpoint
load_artifacts() → None              # legacy alias — calls _get_global_loader().load()
```

---

## 13. FAISS Index Details

### Index Type: `IndexFlatIP`

- **Exact** nearest-neighbor search (no approximation)
- **Inner product** metric
- Embeddings are L2-normalized at both build time and query time → inner product = cosine similarity
- **No training required**
- Linear scan: O(n × d) per query where n=34, d=384 — fast even without GPU

### Vector Storage

| Property | Value |
|----------|-------|
| Type | `float32` |
| Dimension | `384` |
| Current corpus | 34 vectors |
| Index file size | ~52 KB |
| In-memory size | ~52 KB |
| Query time (CPU) | < 1 ms |

### Metadata Storage: `meta.parquet`

Parallel array to FAISS index — row `i` in parquet corresponds to vector `i` in the FAISS index.

**v2 Builder `meta.parquet`** (produced by `FaissIndexBuilder.build()`):

| Column | Type | Present in v2? | Description |
|--------|------|--------------|-------------|
| `chunk_id` | str | ✅ | `{domain}#{story_id}` |
| `title` | str | ✅ | Story title |
| `domain` | str | ✅ | Domain key |
| `journey` | str | ✅ | Journey key |
| `persona` | str | ✅ | Persona key |
| `tags` | list[str] | ✅ | Domain tags |
| `content_hash` | str | ✅ | SHA-256 of story content |
| `embedding_model` | str | ✅ | Model name at index time |
| `embedding_dim` | int | ✅ | 384 |
| `body` / `text` | str | ❌ *missing* | v2 builder does **not** write a body/text column — snippet will be empty string |
| `source` | str | ❌ *missing* | Not written by v2 builder |
| `glossary_version` | str | ❌ *missing* | Not written by v2 builder |
| `id` | str | ❌ *missing* | Uses `chunk_id`; loader reads via `row.get("id") or row.get("chunk_id", "")` |

**Legacy `chunks.parquet`** (produced by `ingest.py`) includes all `StoryDocIndexed` fields including `id`, `body`, `source`, `glossary_version`.

> **Column fallbacks in loader**: `row.get("body") or row.get("text", "")` for snippet; `row.get("id") or row.get("chunk_id", "")` for hit id.

---

## 14. API Endpoints

All served from `routers/rag.py`, mounted at `/rag`.

> ⚠️ **Manifest schema compatibility note**: `POST /rag/search` reads `corpus_version`, `faiss_type`, and `faiss_params` from the manifest. These keys exist in the **legacy manifest** (produced by `ingest.py`/`manifest.py`). The **v2 manifest** uses different keys (`faiss.index_type`, `faiss.params`, no `corpus_version`). When using a v2 index, the router will raise a `KeyError` — this is a known compatibility gap. The safe path is to use the legacy ingest pipeline for the active index until the router is updated to handle both schemas.

### `GET /rag/ready`

Check if the RAG index is loaded and return its identity.

**Actual handler** (`routers/rag.py::rag_ready`):
```python
if not is_ready():
    raise HTTPException(status_code=503, ...)
identity = get_index_identity()   # → IndexIdentity.to_dict()
manifest_hash = get_manifest_hash()
return {"ok": True, "data": {"ready": True, "rag_manifest_hash": manifest_hash, "identity": identity}}
```

**Response `200 OK`:**
```json
{
  "ok": true,
  "data": {
    "ready": true,
    "rag_manifest_hash": "ac7db3bcb7f597d2809669a14a0c3272a055ce7a4d1f9eeb7b985386e87e132e",
    "identity": {
      "domain": "hospital",
      "glossary_version": "1.0.0",
      "index_version": "20260127-223309",
      "manifest_hash": "ac7db3bcb7f597d2...",
      "total_chunks": 34,
      "embedding_model": "sentence-transformers/all-MiniLM-L6-v2",
      "faiss_index_type": "FlatIP",
      "built_at_utc": "2026-01-27T22:33:09+00:00"
    }
  }
}
```

**Error `503`**: Index not loaded or failed to load.

---

### `POST /rag/search`

Semantic search over the stored corpus.

**Request:**
```json
{
  "query": "patient appointment scheduling",
  "k": 8,
  "filters": {
    "domain": "hospital",
    "journey": null,
    "persona": null,
    "tags": null
  }
}
```

**Response `200 OK`:**
```json
{
  "ok": true,
  "data": {
    "hits": [
      {
        "id": "hosp-001",
        "title": "Patient books OPD appointment online",
        "score": 0.91,
        "domain": "hospital",
        "journey": "opd",
        "persona": "patient",
        "tags": ["appointment", "opd", "self-service"],
        "source": null,
        "snippet": "As a patient, I want to book an outpatient appointment online...",
        "normalized_terms_used": ["patient", "appointment", "scheduling"],
        "glossary_version": "1.0.0",
        "embedding_model": "sentence-transformers/all-MiniLM-L6-v2",
        "content_hash": "abc123...",
        "updated_at": null
      }
    ],
    "corpus_version": "hospital-v1",
    "index_type": "FlatIP",
    "index_params": {"k_default": 10}
  }
}
```

**Error `400`**: `domain` missing in filters.  
**Error `404`**: Unknown domain.

---

### `GET /rag/glossary/{domain}`

Retrieve the domain glossary (useful for debugging query normalization).

**Request**: `GET /rag/glossary/hospital`

**Response `200 OK`:**
```json
{
  "ok": true,
  "data": {
    "domain": "hospital",
    "glossary_version": "1.0.0",
    "canonicals": {
      "appointment": { "synonyms": ["booking", "slot", "schedule"] },
      "patient": { "synonyms": ["client", "person"] }
    },
    "verbs": ["book", "register", "view", "cancel"],
    "entities": ["patient", "doctor", "nurse"],
    "stop_terms": ["the", "a", "is", "to"]
  }
}
```

**Error `404`**: Domain glossary YAML not found.

---

## 15. Manifest Schema v1

**File**: `manifest.json` in every versioned index directory.

```json
{
  "schema_version": "rag-manifest/v1",
  "domain": "hospital",
  "glossary_version": "1.0.0",
  "index_version": "20260127-223309",
  "built_at_utc": "2026-01-27T22:33:09.000000+00:00",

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
    "params": { "k_default": 10 }
  },

  "corpus": {
    "source_identity": "a3f9c12de7b84f01...",
    "total_chunks": 34,
    "domains": ["hospital"]
  },

  "files": {
    "vectors.faiss": {
      "filename": "vectors.faiss",
      "sha256": "abc123...",
      "bytes": 52480
    },
    "meta.parquet": {
      "filename": "meta.parquet",
      "sha256": "def456...",
      "bytes": 12845
    },
    "manifest.json": {
      "filename": "manifest.json",
      "sha256": "xyz789...",
      "bytes": 2048
    }
  },

  "build_fingerprint": {
    "git_sha": "abc123def456",
    "config_fingerprint": "a3f9c12de7b84f01"
  },

  "provenance": {
    "builder": "FaissIndexBuilder",
    "builder_version": "1.0.0",
    "command": "build(domain=hospital, index_version=20260127-223309)"
  }
}
```

**`manifest.sha256`** file contains:
```
ac7db3bcb7f597d2809669a14a0c3272a055ce7a4d1f9eeb7b985386e87e132e  manifest.json
```

---

## 16. MAF Integration — `inject_rag` & Provider Layer

The MAF layer has a dedicated **RAG provider** that handles deterministic query construction, hit injection into `RunState`, manifest pinning, and trace event emission. This sits between the MAF runner and the core `rag.index` module.

### 4-Layer Call Stack

```
MAF Runner (maf/runner.py)
      │  calls inject_rag() before every AI agent node
      ▼
inject_rag()                       ← maf/providers/rag_provider.py
      │  builds deterministic query per node_id
      │  calls rag_search_fn(...)
      ▼
tool_rag_search()                  ← maf/tools/rag.py
      │  validates + calls _rag_search_impl()
      │  wraps with tool_trace() → emits "rag.call" trace event
      ▼
_rag_search_impl()                 ← maf/tools/rag.py (inner)
      │  calls search_with_pinned_index()
      ▼
rag.index.search_with_pinned_index()  ← rag/index.py
      │  uses pinned/global RagIndexLoader
      │  returns (hits, manifest, actual_hash)
```

---

### 16.1 `inject_rag()` — `maf/providers/rag_provider.py`

This is the **main entry point for RAG in the pipeline**. Called once per node before the agent runs.

```python
async def inject_rag(
    *,
    db, session_id, run_id, state, node_id, domain_id, settings,
    rag_search_fn,    # tool_rag_search (MAF or AF version)
    emit_trace_fn,    # emit_trace (default)
) -> state
```

**Full lifecycle:**

```
inject_rag(node_id="Business_Analyze", ...)
  │
  ├── Check MAF_RAG_MODE
  │     "per_step" (default) → key = "Business_Analyze"
  │     "per_phase" → key = "phase:core_agents" (SA/BA/UIUX/LeadDev share)
  │     disabled   → return state unchanged
  │
  ├── Check state.rag_by_step[key]
  │     Already exists? → re-use stored RagHits (REPLAY determinism)
  │     Not found?      → proceed to fetch
  │
  ├── build_query_for_step(state, "Business_Analyze", cap_chars=800)
  │     → "hospital <brief_text> user stories acceptance criteria roles flows"
  │
  ├── normalize_query(query)  → lowercase + collapse whitespace
  ├── query_hash = SHA-256(normalized_query)
  │
  ├── rag_search_fn(
  │       domain="hospital", query=..., k=8,
  │       pinned_manifest_hash=state.pins.rag_manifest_hash  # None on 1st run
  │   )
  │
  ├── Validate actual_hash vs state.pins.rag_manifest_hash
  │     Mismatch? → emit trace{"manifest_mismatch": True} + raise RuntimeError
  │     First run? → pin actual_hash into state.pins.rag_manifest_hash
  │
  ├── Filter hits by MAF_RAG_MIN_SCORE (default 0.0)
  ├── Sort hits: (-score, id)       ← stable, deterministic ordering
  ├── Build RagHits(query, k, hits=[RagHitMaf...])
  │
  ├── state.rag_hits = RagHits      ← latest injection (for agent context)
  ├── state.rag_by_step[key] = RagHits  ← audit + replay store
  ├── state.pins.rag_manifest_hash = actual_hash  ← pinned for this run
  │
  └── emit_trace(type="rag_search", data={...})   ← compact, no raw docs
```

**`rag_search` Trace Event emitted by `inject_rag`:**

The `data` dict passed to `emit_trace_fn` (actual implementation):

```json
{
  "node_id": "Business_Analyze",
  "rag_mode": "per_step",
  "query_hash": "a3f9c12d...",
  "query_len": 247,
  "k": 8,
  "hits_count": 8,
  "top_scores": [0.91, 0.87, 0.83],
  "rag_manifest_hash": "ac7db3bc...",
  "source_counts": {"unknown": 8}
}
```

Additional top-level kwargs passed separately to `emit_trace_fn`:
- `agent="maf"`, `type="rag_search"`, `latency_ms=<int>`, `node_id=<str>`

> **`source_counts` values**: `h.source` comes from the slim hit dict returned by `_rag_search_impl`. In the v2 index, the `source` column is not stored in `meta.parquet`, so `h.source` will be `None` or empty — causing all source_counts to be keyed as `"unknown"`.

> **On manifest mismatch**: `inject_rag` emits a separate trace with `"manifest_mismatch": True` and `"expected_manifest_hash"` before raising `RuntimeError`.

> Note: **no raw story text is logged** — only scores, counts, and hashes.

---

### 16.2 `RagHitMaf` & `RagHits` — MAF State Contracts

Defined in `maf/state/contracts.py`. MAF uses its own slim hit contract (not `rag.models.RagHit`):

```python
class RagHitMaf(BaseModel):
    model_config = {"extra": "forbid"}
    id: str               # story id
    score: float          # cosine similarity
    title: str | None = None
    domain: str | None = None   # set to domain_id by inject_rag (not from index row)
    journey: str | None = None  # NOT populated by inject_rag (always None currently)
    persona: str | None = None  # NOT populated by inject_rag (always None currently)
    source: str | None = None

class RagHits(BaseModel):
    model_config = {"extra": "forbid"}
    query: str             # raw (un-normalized) query string (for audit)
    k: int                 # requested k
    hits: list[RagHitMaf]  # sorted (-score, id), Field(default_factory=list)
```

> **Note**: `journey` and `persona` are present on the model but `inject_rag` does **not** populate them — they remain `None`. `domain` is set to `domain_id` passed to `inject_rag` (from DDA output), not read from the index row.

Stored in `RunState` at:
- `state.rag_hits` — latest injection (overwritten each node)
- `state.rag_by_step` — dict of `{key: RagHits}` for all nodes (audit + replay)

---

### 16.3 Per-Node Query Strategy — `maf/providers/rag_query.py`

Each pipeline node gets a **deterministically constructed** query based only on stable fields (brief + domain + per-step hints). No LLM outputs or timestamps are used in the query to preserve determinism.

```python
def build_query_for_step(*, state, node_id, cap_chars=800) -> str:
    brief_txt  = _brief_text(state.brief)  # title + requirements + scope + domain
    domain_label = state.domain_pack.get("domain", "generic")
    hint = _STEP_HINTS[node_id]
    raw = f"{domain_label} {brief_txt} {hint}"
    return raw[:cap_chars].rstrip()
```

**Per-node query hints (`_STEP_HINTS`):**

| Node | Query Hint Added |
|------|-----------------|
| `RAG_Search` | `requirements context glossary workflows` |
| `System_Analyze` | `requirements domain glossary workflows` |
| `Business_Analyze` | `user stories acceptance criteria roles flows` |
| `UIUX_Design` | `ui ux guidelines screens forms validation patterns` |
| `LeadDev_Plan` | `api endpoints database schema rbac services` |
| `Validate` | `quality checklist coverage gaps duplicates` |
| `Gap_Apply` | `gap remediation patch actions coverage` |
| `Compose` | `bundle artifacts manifest checksums` |

This ensures each agent retrieves corpus chunks most relevant to its specific task.

---

### 16.4 `tool_rag_search()` — `maf/tools/rag.py`

The MAF tool layer wraps `_rag_search_impl` with `tool_trace()`:

```python
async def tool_rag_search(*, db, session_id, run_id, node_id,
                           domain, query, k, pinned_manifest_hash=None):
    # Delegates to _rag_search_impl()
    # Wraps in tool_trace() → emits "tool.rag_search" trace events
    # Returns: {"hits": slim_hits, "pins": {"rag_manifest_hash": hash}, "counts": {...}}
```

**Slim hit format** (returned by `_rag_search_impl`, stored in MAF tool output):
```python
{
    "id": "hosp-001",
    "score": 0.91,
    "source": "hospital-corpus-v1",
    "title": "Patient books OPD appointment online"
}
```

> Only 4 fields are returned to the runner — not the full `RagHit` — to keep checkpoints small.

---

### 16.5 Run Pinning in `RunState`

`RunState.pins.rag_manifest_hash` is the key field that locks the RAG version for the duration of a run:

```
Run #1 (first execution):
  state.pins.rag_manifest_hash = None
  inject_rag() → loads latest index
  → actual_hash = "ac7db3bc..."
  → state.pins.rag_manifest_hash = "ac7db3bc..."   (pinned)
  → persisted to DB: runs.rag_manifest_hash = "ac7db3bc..."
  → stored in bundle manifest.json under run_config.rag_manifest_hash

Run #2 (resume/replay of same run_id):
  state.pins.rag_manifest_hash = "ac7db3bc..."  (from DB checkpoint)
  inject_rag() → calls search_with_pinned_index(pinned_manifest_hash="ac7db3bc...")
  → RagIndexLoader finds exact version by hash
  → verifies all checksums
  → search returns identical hits (same FAISS vectors)
```

---

## 17. AF Integration — Tool Declaration & Policy

The AF (Agentic Framework) layer provides an **`@ai_function` decorated wrapper** around the MAF RAG tool. This makes `tool_rag_search` available as a callable tool to AF `ChatAgent` instances.

### 17.1 AF Tool Declaration — `af/tools/rag_tools.py`

```python
from af.tools._decorators import ai_function
from af.tools._trace import af_tool_trace
from af.tools.policies import assert_tool_allowed
from maf.tools import rag as maf_rag

@ai_function(name="tool_rag_search")
async def tool_rag_search(
    *, db, session_id, run_id, node_id,
    domain: str, query: str, k: int,
    pinned_manifest_hash: Optional[str] = None,
) -> dict:
    """AF wrapper for RAG search. Contract must match maf.tools.rag exactly."""

    assert_tool_allowed("tool_rag_search")   # ← ROLE_ALLOWLISTS check

    async def _call():
        return await maf_rag._rag_search_impl(
            domain=domain, query=query, k=k,
            pinned_manifest_hash=pinned_manifest_hash,
        )

    return await af_tool_trace(      # emits af.tool_call trace event
        db=db, session_id=session_id, run_id=run_id, node_id=node_id,
        tool_name="tool_rag_search",
        tool_args={"domain": domain, "query": query, "k": k, ...},
        input_summary={"domain": domain, "k": k, "query_len": len(query)},
        call=_call,
        output_summary_fn=_out_summary,
    )
```

**Key difference from MAF version:**
- Decorated with `@ai_function` → registered in AF tool registry for ChatAgent
- Calls `assert_tool_allowed()` → enforces ROLE_ALLOWLISTS policy **before** calling
- Uses `af_tool_trace()` instead of `tool_trace()` → emits AF-namespaced trace events
- Delegates to `maf_rag._rag_search_impl()` directly (bypasses MAF's outer `tool_trace`)

---

### 17.2 Tool Policy — ROLE_ALLOWLISTS & AfToolPolicies

`af/tools/policies.py` has two layers of access control:

**Layer 1 — Global allowlist** (`AfToolPolicies.allowed_tools`): Gates whether a tool is exposed to AF at all.

```python
@dataclass(frozen=True)
class AfToolPolicies:
    allowed_tools: frozenset[str] = frozenset({
        "tool_dda_prepare",
        "tool_rag_search",
        "tool_compose_bundle",
        "tool_validate_quality",  # future AF agent use
    })

def assert_tool_allowed(tool_name: str) -> None:
    # Raises AfToolPolicyError (RuntimeError subclass) if not in global allowlist
```

**Layer 2 — Per-node allowlist** (`ROLE_ALLOWLISTS`): Keyed by **workflow node ID** (not role name).

```python
ROLE_ALLOWLISTS: dict[str, set[str]] = {
    "System_Analyze":   {"tool_rag_search"},
    "Business_Analyze": {"tool_rag_search"},
    "UIUX_Design":      {"tool_rag_search"},
    "LeadDev_Plan":     {"tool_rag_search"},
    "Validate":         {"tool_validate_quality"},
    "Gap_Apply":        set(),                     # no AF tools; patches applied directly
    "Compose":          {"tool_compose_bundle"},
    "DDA_Prepare":      {"tool_dda_prepare"},
}
```

`enforce_allowlist(tools, allowlist)` raises `AfToolPolicyError` if any tool is not in the node's allowlist. `assert_tool_allowed` in `af/tools/rag_tools.py` only checks the global allowlist (Layer 1); the per-node check (`enforce_allowlist`) is called separately by the AF runner.

---

### 17.3 AF Trace Events for RAG

When an AF agent calls `tool_rag_search`, two trace events are emitted:

| Event | Source | When |
|-------|--------|------|
| `af.tool_call` | `af_tool_trace()` | Start + end of every tool call |
| `rag_search` | `inject_rag()` → `emit_trace()` | After hits are resolved and stored in state |

**`af.tool_call` event (emitted by `af_tool_trace`):**
```json
{
  "agent": "business_analyst",
  "type": "af.tool_call",
  "tool_name": "tool_rag_search",
  "input_summary": {"domain": "hospital", "k": 8, "query_len": 247},
  "output_summary": {
    "hits": 8,
    "rag_manifest_hash": "ac7db3bc...",
    "top_ids": ["hosp-001", "hosp-005", "hosp-012", "hosp-018", "hosp-023"]
  },
  "latency_ms": 38
}
```

---

## 18. Full Architecture: RAG in the Pipeline

### Where RAG Is Called

RAG is called **before every AI agent node** (not just RAG_Search) via `inject_rag()`. The `RAG_Search` node in the workflow simply triggers the first injection; subsequent agent nodes re-call `inject_rag()` with their own per-step query.

```
POST /maf/hello
      │
      ▼
  NodeA (init)
  NodeB (validate brief)
      │
      ▼
  DDA_Prepare      ← domain detection (no RAG)
      │
      ▼
  RAG_Search ─────────────────────────────────────────────────────────────┐
      │  inject_rag(node_id="RAG_Search")                                 │
      │  → query: "hospital <brief> requirements context glossary"        │
      │  → k=8 hits, pin manifest_hash                                    │
      │  → state.rag_hits updated, state.rag_by_step["RAG_Search"] set    │
      ▼                                                                    │
  System_Analyze ──────────────────────────────────────────────────────── │
      │  inject_rag(node_id="System_Analyze")                             │
      │  → query: "hospital <brief> requirements domain glossary"         │
      │  → SAME pinned manifest_hash enforced                             │
      │  → AF ChatAgent receives state.rag_hits in system prompt          │
      ▼                                                                    │
  Business_Analyze                                                        │
      │  inject_rag(node_id="Business_Analyze")                           │
      │  → query: "hospital <brief> user stories acceptance criteria"     │
      ▼                                                                    │
  UIUX_Design                                                             │
      │  inject_rag(node_id="UIUX_Design")                                │
      │  → query: "hospital <brief> ui ux guidelines screens forms"       │
      ▼                                                                    │
  LeadDev_Plan                                                            │
      │  inject_rag(node_id="LeadDev_Plan")                               │
      │  → query: "hospital <brief> api endpoints database schema"        │
      ▼                                                                    │
  Validate                                                                │
      │  inject_rag(node_id="Validate")                                   │
      │  → query: "hospital <brief> quality checklist coverage gaps"      │
      ▼                                                                    │
  Gap_Apply (loop if needed)                                              │
      │  inject_rag(node_id="Gap_Apply")                                  │
      │  → query: "hospital <brief> gap remediation patch actions"        │
      ▼                                                                    │
  Compose          ← no RAG (assembly only)                               │
      │                                                                    │
      └────────────── All rag_by_step entries in checkpoint ──────────────┘
                      (used for replay determinism)
```

### RunState RAG Fields

Defined in `maf/state/contracts.py`:

```python
class RunState(BaseModel):
    model_config = {"extra": "forbid"}

    # ... other fields ...

    rag_hits: RagHits | None = None
    # Latest injection — overwritten each node. Fed into agent system prompt.

    rag_by_step: dict[str, RagHits] = Field(default_factory=dict)
    # Audit log of every injection keyed by node_id (or phase key).
    # Persisted in run_checkpoints.state JSONB.
    # Re-used on replay to avoid re-fetching FAISS.

    pins: PinnedVersions = Field(default_factory=PinnedVersions)
    # PinnedVersions is a standalone model, NOT a nested class:

class PinnedVersions(BaseModel):
    rag_manifest_hash: str | None = Field(None, pattern=r"^[a-f0-9]{64}$")
    workflow_version:  str | None = Field(None, pattern=r"^[a-f0-9]{64}$")
    prompts_version:   str | None = Field(None, pattern=r"^[a-f0-9]{64}$")
    rules_version:     str | None = Field(None, pattern=r"^[a-f0-9]{64}$")
    # Pattern enforces 64-char hex — Pydantic validates on assignment.
    # Only rag_manifest_hash is populated by the RAG pipeline.
```

### RAG Environment Variables

| Variable | Default | Effect |
|----------|---------|--------|
| `MAF_RAG_K` | `8` | Number of hits to retrieve per node |
| `MAF_RAG_MODE` | `per_step` | `per_step` = fresh query per node; `per_phase` = SA/BA/UIUX/LeadDev share one query; `disabled` = skip RAG entirely |
| `MAF_RAG_MIN_SCORE` | `0.0` | Minimum cosine score to include a hit — set to e.g. `0.5` to filter low-relevance results |
| `MAF_RAG_QUERY_CAP` | `800` | Max characters for the query string sent to FAISS |

### Complete Data Flow Diagram

```
stories.jsonl (corpus)
      │
      ▼  ingest.py or builder.py
FAISS FlatIP index ─────────────────────────────────────────────────────┐
      │                                                                  │
      │  rag/index.py (RagIndexLoader)                                  │
      │      ↑ loaded once, cached in global or pinned loader           │
      │                                                                  │
      ▼                                                                  │
search_with_pinned_index()                                               │
      │                                                                  │
      ▼                                                                  │
maf/tools/rag.py → _rag_search_impl()                                   │
      │  returns {hits, pins, counts}                                    │
      │                                                                  │
      ▼                                                                  │
maf/providers/rag_provider.py → inject_rag()                            │
      │  builds RagHits, stores in state, pins manifest_hash             │
      │  emits rag_search trace event                                    │
      │                                                                  │
      ▼                                                                  │
RunState.rag_hits (fed into agent system prompt)                        │
      │                                                                  │
      ▼                                                                  │
AF ChatAgent (af/runtime.py)                                            │
      │  system prompt = "...{rag_hits serialized}..."                   │
      │  calls Gemini → produces structured JSON output                  │
      │                                                                  │
      ▼                                                                  │
RunState updated with agent output                                      │
      │                                                                  │
      ▼                                                                  │
run_checkpoints (PostgreSQL) ───────────────────────────────────────────┘
      │  state JSONB includes: rag_by_step, pins.rag_manifest_hash
      │
      ▼
bundle/manifest.json
      │  run_config.rag_manifest_hash = "ac7db3bc..."
      │  pinned_versions.rag_manifest_hash = same
```

---

## 19. Error Handling

| Exception | Where raised | Meaning |
|-----------|-------------|---------|
| `ManifestVerificationError` | `_verify_manifest()`, `_verify_file_checksums()` | Manifest or file checksum mismatch — tampering or corrupt build |
| `IndexNotFoundError` | `load()` | No FAISS index found at expected path, or no index matching pinned hash |
| `FileExistsError` | `_validate_not_exists()` | Tried to build over an existing index version (immutability guard) |
| `ValueError` | `build()`, `search()` | Empty chunk list, or unknown domain in search filter |
| `RuntimeError` | `inject_rag()` | `actual_hash` vs pinned `rag_manifest_hash` mismatch during a run |
| `RuntimeError` | `_rag_search_impl()` | `actual_hash` is None or not a valid 64-char SHA-256 hex string |
| `PermissionError` | `assert_tool_allowed()` | AF agent role not in `ROLE_ALLOWLISTS` for `tool_rag_search` |
| `HTTPException(503)` | `/rag/ready` | Index not loaded or failed to load |
| `HTTPException(404)` | `/rag/search`, `/rag/glossary/{domain}` | Unknown domain, or glossary YAML missing |

---

## 20. Known Limitations & Future Work

### Current Limitations

| Limitation | Impact | Future Fix |
|------------|--------|-----------| 
| **Hospital only** | Only one domain indexed; school/ecommerce have no index | Build per-domain indexes |
| **34 stories** | Small corpus — low recall diversity | Ingest the full 2000+ story dataset |
| **No MMR** | `mmr=True` accepted by API but not implemented | Implement Maximal Marginal Relevance post-retrieval |
| **Cosine only** | No lexical BM25 component | Hybrid BM25 + dense scoring |
| **Flat index** | FlatIP is fine for 34 docs, but O(n) at scale | HNSW or IVF for large corpus |
| **No incremental update** | New stories require full rebuild | FAISS `IndexIDMap` incremental add |
| **Single embedding model** | Hard-coded in constants | Selectable per domain per build |

### Immediate Priority: Ingest 2000+ Stories

```bash
# Place all stories into stories.jsonl
cp large_dataset.jsonl apps/api/rag/data/hospital/stories.jsonl

# Build new versioned index (existing version is preserved)
python -m rag.builder --domain hospital

# Note the printed manifest_hash — auto-pinned on next pipeline run
```

### Roadmap

1. **Multi-domain** — Separate indexes for `school` and `ecommerce`
2. **MMR re-ranking** — Reduce redundancy in top-k hits
3. **Hybrid BM25 + dense** — Better coverage on rare/exact terms
4. **FAISS GPU** — HNSW GPU-backed when corpus > 50k stories
5. **Incremental ingestion** — Append stories without full rebuild

---

## File Reference

| File | Lines | Purpose |
|------|-------|---------|
| `rag/models.py` | 84 | All Pydantic data contracts (`StoryDocRaw`, `StoryDocIndexed`, `RagHit`, `RagSearchFilters`, `RagSearchRequest`, `RagSearchResponse`) |
| `rag/glossary.py` | 73 | `DomainGlossary` class, `normalize_text()`, `load_hospital_glossary()` |
| `rag/embeddings.py` | 19 | `get_embed_model()` — `@lru_cache` singleton for `all-MiniLM-L6-v2` |
| `rag/ingest.py` | 145 | Legacy v1 flat build — writes `build/chunks.parquet` + `build/vectors.faiss` (no versioning) |
| `rag/builder.py` | 544 | v2 `FaissIndexBuilder` + `build_index_offline()` + `load_stories_as_chunks()` |
| `rag/index.py` | 600 | `RagIndexLoader` + global/pinned cache + `search_with_pinned_index()` + domain alias map |
| `rag/manifest.py` | 43 | Legacy manifest writer (used by `ingest.py` only) — different schema from v2 |
| `rag/check_health.py` | ~90 | CLI health checker |
| `routers/rag.py` | 96 | FastAPI router (`/rag/ready`, `/search`, `/glossary/{domain}`) — reads legacy manifest keys |
| `maf/tools/rag.py` | 95 | MAF `tool_rag_search` + `_rag_search_impl` + `tool_trace` wrapping |
| `maf/providers/rag_provider.py` | 202 | `inject_rag()` — query build, hit inject, pin, trace emit |
| `maf/providers/rag_query.py` | 82 | `build_query_for_step()`, `_STEP_HINTS`, `normalize_query()` |
| `af/tools/rag_tools.py` | 64 | AF `@ai_function` wrapper + `assert_tool_allowed()` + `af_tool_trace` |
| `af/tools/policies.py` | 65 | `AfToolPolicies`, `ROLE_ALLOWLISTS` (keyed by node_id), `enforce_allowlist()` |
| `maf/state/contracts.py` | ~700 | `RunState`, `RagHitMaf`, `RagHits`, `PinnedVersions` + all other state models |
| `rag/data/hospital/stories.jsonl` | 34 stories | Source corpus |
| `rag/data/hospital/domain-glossary.yaml` | — | Synonyms, stop-terms, entities |

---

## 21. Known Mismatches & Compatibility Gaps

These are real differences between the implementation and original design that require attention:

| Issue | Location | Impact | Fix |
|-------|----------|--------|-----|
| **v2 meta.parquet missing `body`/`source`/`glossary_version`** | `builder.py` → `index.py` | Snippets will be empty for v2-built indexes | Add these columns to `FaissIndexBuilder.build()` |
| **Router assumes legacy manifest schema** | `routers/rag.py` lines 65-67 | `KeyError` if v2 manifest is loaded | Update router to handle both schemas |
| **`_passes_filters` uses `filters.domain` not resolved alias** | `index.py::_passes_filters` | Hits filtered out when DDA returns `"healthcare"` | Pass resolved domain to `_passes_filters` |
| **`ROLE_ALLOWLISTS` keyed by node_id not role name** | `af/tools/policies.py` | Allowlist key must match workflow node constants exactly | Keep node_id keys consistent with `maf/workflow.py` constants |
| **`source_counts` always `"unknown"` for v2 index** | `rag_provider.py` + `builder.py` | Trace data not useful for diagnosing corpus coverage | Store `source` column in v2 `meta.parquet` |
| **`compute_content_hash` in `builder.py` uses `story.domain or domain`** | `builder.py::load_stories_as_chunks` | Slightly different hash from `ingest.py::compute_content_hash` (which uses `story.domain` directly) | Normalize before hashing |

---

*AIMARES RAG Subsystem — L2 Implementation Reference. Last updated 2026-03-11.*

