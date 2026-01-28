🧱 L2 — RAG (Shared Retrieval Layer)
AI-Assisted Multi-Agent Requirements Engineering System (AIMARES)
Layer 2 Specification — Implementation-Ready

📌 Purpose of L2
L2 provides a single, deterministic, domain-scoped knowledge engine for AIMARES.
Every higher layer (L3–L6) depends on L2 to retrieve:

Domain examples

Story patterns

Common SRS structures

User journey fragments

Policy rules from domain glossaries

L2 guarantees fast, safe, repeatable, traceable retrieval.

1. 🎯 Design Goals & Guarantees
Goal	Guarantee
🧠 Single source of truth	All stories, glossaries, knowledge live in L2 corpora
🔐 Strict isolation	Domain-hard filter ensures zero cross-domain leakage
⚡ Low latency	p95 ≤ 50ms for FlatIP (≤50k corpus)
🔁 Deterministic builds	Same input → same index + same manifest.json
📦 Stable artifacts	chunks.parquet, vectors.faiss, manifest.json
🔍 High relevance	≥80% relevance@10 for curated domain queries
🧭 Traceable	Every retrieval includes glossary_version, content_hash, model info

2. 📚 Corpora — Input Standards
L2 ingests two corpora:

2.1 stories.jsonl (Primary Corpus)
💡 One story = one complete SRS-like unit or requirement narrative.

Each line is a full JSON object:

Required fields
```json
{
  "id": "uuid-stable",
  "title": "Patient books an appointment",
  "domain": "hospital",
  "journey": "appointment",
  "persona": "patient",
  "tags": ["scheduling", "communication"],
  "source": "manual-curated-hospital-v1",
  "created_at": "2025-01-01T10:00:00Z",
  "updated_at": "2025-01-01T10:00:00Z",
  "body": "The patient selects an available doctor and books an appointment...",
  "citations": []
}
```
Rules
No HTML, only plain text or light Markdown.

Max size per story: ≤ 12 KB.

No splitting into sub-chunks.

All canonical terms should match glossary.

Synonyms allowed, but normalization will replace them.

2.2 domain-glossary.yaml
Defines the vocabulary for each domain.

Structure:
```yaml
glossary_version: "1.0.0"

domains:
  hospital:
    canonicals:
      appointment:
        synonyms: ["booking", "slot"]
        definition: "A scheduled medical interaction."
        examples: ["Patient books appointment via portal."]
    verbs:
      - "book"
      - "admit"
      - "discharge"
    entities:
      - name: "Patient"
        attributes: ["id", "name", "mrn"]
    stop_terms:
      - "the"
      - "system"
      - "module"
```
Glossary rules
glossary_version increments whenever normalization rules change.

Canonicals → required vocabulary.

Synonyms → normalized during ingest.

Stop terms → removed from queries.

3. 🧩 Ingest Pipeline (Build-Time)
The ingestion pipeline converts corpora into searchable artifacts.

Pipeline
Normalize → Dedupe → Embed → Index → Manifest

3.1 Normalize
Operations:

- Lowercase text
- Unicode NFC normalization
- Strip boilerplate headers/footers
- Replace synonyms → canonicals
- Remove stop terms
- Collect normalized_terms_used[]

Constraints:

- If token budget > 8000 tokens → log warning (not error)

3.2 Dedupe (Hash-Based)
Each story gets:

```ini
content_hash = SHA256(domain | journey | persona | title | body)
```
Rules:

- Exact same hash → duplicates dropped.
- Same ID but different content → treated as new version.
- Store all versions; latest used for default search.

3.3 Embed (Dense Encoder)
Default model:

all-MiniLM-L6-v2 (compact, fast, deterministic)

Stored fields:

- embedding[]
- embedding_model
- embedding_created_at

If Urdu/mixed corpora appear later → per-story embedding_model makes migration easy.

3.4 Index (FAISS)
Index type depends on corpus size:

Corpus Size	Index Type	Notes
≤ 50k	FlatIP	Exact search, simple, reproducible
50k–2M	IVF-Flat	Tunable via nlist, nprobe
> 2M	IVF-PQ or HNSW	Future expansion

Artifacts created:

- chunks.parquet → metadata + embeddings checksum
- vectors.faiss → FAISS index
- manifest.json → build trace + reproducibility info

3.5 Manifest Structure
Example:

```json
{
  "corpus_version": "hospital-v1",
  "glossary_version": "1.0.0",
  "embedding_model": "all-MiniLM-L6-v2",
  "faiss_type": "FlatIP",
  "faiss_params": {"k": 10},
  "stats": {
    "total_docs": 1280,
    "by_domain": {"hospital": 1280},
    "unique_hashes": 1275
  },
  "hash_method": "SHA256",
  "deterministic": true,
  "build_commit": "a13f091",
  "build_timestamp": "2025-01-04T12:00:00Z"
}
```
Guarantee:
Rebuilding on same corpora → same manifest.json (except timestamp)

4. 🔎 Retriever — Runtime Behavior
Endpoints:

- POST /rag/search
- GET /rag/glossary/{domain}

4.1 Search Request
```json
{
  "query": "patient booking payment flow",
  "k": 10,
  "filters": {
    "domain": "hospital",
    "journey": "billing",
    "persona": "patient",
    "tags": ["payment"],
    "since": "2024-01-01T00:00:00Z",
    "until": "2025-01-01T00:00:00Z"
  },
  "mmr": false
}
```
Rules
domain is required

k default = 10

Filters use AND semantics

4.2 Query Normalization
Steps:

- Synonyms → canonicals
- Remove stop_terms
- Lowercase
- Track normalized_terms_used[]

4.3 Retrieval Process
- Apply domain-hard filter
- Normalize query
- Embed query using same encoder
- FAISS → get initial top-k
- Optional MMR reranking
- Return structured hits

4.4 Search Response
```json
{
  "ok": true,
  "data": {
    "hits": [
      {
        "id": "story-001",
        "title": "Patient Billing After Appointment",
        "score": 0.89,
        "domain": "hospital",
        "journey": "billing",
        "persona": "patient",
        "tags": ["billing", "payment"],
        "snippet": "After consultation, the patient proceeds to billing...",
        "source": "hospital-manual",
        "normalized_terms_used": ["patient", "appointment", "billing"],
        "glossary_version": "1.0.0",
        "embedding_model": "all-MiniLM-L6-v2",
        "content_hash": "sha256:abcdef...",
        "updated_at": "2025-01-02T10:00:00Z"
      }
    ],
    "corpus_version": "hospital-v1",
    "index_type": "FlatIP"
  }
}
```

5. 🧭 Query Handling Strategy
Improve recall:
- Expand with canonicals
- Add glossary synonyms
- Increase pre-rerank k
- Increase nprobe (IVF only)

Improve precision:
- Enable MMR
- Use stricter persona/journey filters
- Tighten stop_terms

Reduce latency:
- Use FlatIP for small corpora
- Preload index on startup
- Enable semantic query cache

6. 🛡️ Safety, Governance, Compliance
Domains containing PHI/PII must be pre-redacted.

Record policy flags per item:

```json
{
  "policy_flags": {
    "phi_redacted": true,
    "personal_data": false
  }
}
```
Provenance (source) required for every story.

If multi-tenant: enforce tenant_id filtering (future).

7. 📊 Ops, Metrics & Health Checks
Metrics logged per query:
- Query latency
- FAISS latency
- Filters applied
- Cache hit/miss
- k returned
- Domain

Health endpoint
/rag/ready → returns 200 only when:

- vectors.faiss loaded
- chunks.parquet exists
- manifest.json consistent

Backups:
Each build includes a versioned folder:

```pgsql
build/
  corpus_version/
    chunks.parquet
    vectors.faiss
    manifest.json
```

8. 🧪 Acceptance & Evaluation
8.1 Functional Tests
- Domain isolation: hospital queries never return school docs
- k=10 → return up to 10
- Persona filter reduces results but keeps ≥70% relevance
- Stop-term-only queries → empty hits with hint

8.2 Latency Tests
For FlatIP (recommended):

- p50 ≤ 15ms
- p95 ≤ 50ms

8.3 Determinism Tests
- Rebuild twice → identical manifest (excluding timestamps)
- Same query → same hit ordering

9. 🎉 Definition of Done (L2)
L2 is complete when:

Build Outputs
✔️ chunks.parquet generated
✔️ vectors.faiss generated
✔️ manifest.json generated

API
✔️ /rag/search implemented
✔️ /rag/glossary/{domain} implemented

Quality
✔️ Domain-hard filter enforced
✔️ p95 ≤ 50 ms (FlatIP, ≤50k corpus)
✔️ ≥80% relevant@10 for curated evaluation set

Determinism
✔️ Rebuild → same manifest
✔️ Same query → same results

Observability
✔️ Logs for latency, filters, cache, FAISS time
✔️ /rag/ready endpoint functional

✅ L2 — Ready for Implementation
This MD file is now fully ready to drop into your repo and begin coding the actual pipeline.

---

## 10. Versioned Indices & Run Pinning (Step 4)

### 10.1 Versioned Index Structure

L2 now supports versioned FAISS indices for deterministic replay:

```
rag/build/
├── hospital/                  # Domain
│   └── 1.0.0/                 # Glossary version
│       └── 20260127-223309/   # Index version (timestamp)
│           ├── vectors.faiss
│           ├── meta.parquet
│           ├── manifest.json
│           └── manifest.sha256
```

### 10.2 RAG Manifest Schema (v1)

Each index build produces a comprehensive manifest:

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
    "normalize": true
  },
  
  "faiss": {
    "index_type": "FlatIP",
    "params": {"k_default": 10}
  },
  
  "files": {
    "vectors.faiss": {"sha256": "...", "bytes": 12345},
    "meta.parquet": {"sha256": "...", "bytes": 6789},
    "manifest.json": {"sha256": "...", "bytes": 1234}
  }
}
```

### 10.3 Run Pinning

Runs are pinned to exact RAG indices via `runs.rag_manifest_hash`:

- **At run start:** Loader captures manifest hash
- **Runner stores:** `rag_manifest_hash` in runs table
- **On replay:** Loader uses pinned hash to find exact index

### 10.4 Loader Behavior

```python
loader = RagIndexLoader(
    pinned_manifest_hash="ac7db3bc...",  # For replay
    verify_checksums=True
)
loader.load()  # Finds and verifies exact index
```

- Raises `IndexNotFoundError` if pinned version missing
- Raises `ManifestVerificationError` if checksums fail

### 10.5 API Enhancements

**`GET /rag/ready`** now returns:
- `rag_manifest_hash` - SHA-256 of loaded manifest
- `identity` - Full index metadata (domain, versions, chunks)

**`GET /version`** includes:
- `index_version` - Current loaded index version
- `rag_manifest_hash` - For pinning verification

### 10.6 Acceptance Criteria

- ✅ Offline builder produces immutable versioned indices
- ✅ Manifest includes full provenance and file checksums
- ✅ Runs pin exact manifest hash for replay
- ✅ Loader verifies integrity before loading
- ✅ Tests verify pinning, rollback, and tampering detection
