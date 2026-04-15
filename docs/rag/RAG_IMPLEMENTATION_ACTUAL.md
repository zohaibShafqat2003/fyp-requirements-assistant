# RAG Implementation (Code-Verified)

Last verified: 2026-04-14
Scope: what is actually implemented in code right now

## 1. Current Status

RAG is implemented and live in the backend with:

- multi-domain corpora: hospital, finance, ecommerce
- offline index build with manifest hashing and immutable version paths
- pinned-manifest search support for deterministic replay
- hybrid retrieval (dense + BM25) with optional MMR re-ranking
- MAF provider injection before agent nodes
- API endpoints for readiness, search, and glossary retrieval

Primary code locations:

- apps/api/rag/index.py
- apps/api/rag/builder.py
- apps/api/rag/scripts/build_all_indices.py
- apps/api/rag/scripts/normalize_stories.py
- apps/api/rag/scripts/split_by_domain.py
- apps/api/routers/rag.py
- apps/api/maf/providers/rag_provider.py
- apps/api/maf/tools/rag.py

## 2. Domain Policy Implemented

Implemented in apps/api/rag/index.py:

- canonical domains enforced: hospital, finance, ecommerce
- alias-only mapping:
  - healthcare -> hospital
  - e-commerce -> ecommerce
- unsupported domain requests raise errors (no silent fallback to hospital)

## 3. Data and Build Pipeline Implemented

Implemented preprocessing scripts:

- normalize: apps/api/rag/scripts/normalize_stories.py
- split/promote by domain and tier: apps/api/rag/scripts/split_by_domain.py
- multi-domain build orchestration: apps/api/rag/scripts/build_all_indices.py

Build outputs are versioned and immutable:

- apps/api/rag/build/<domain>/<glossary_version>/<index_version>/

Each built index includes:

- vectors.faiss
- meta.parquet
- manifest.json
- manifest.sha256

Build-time gate enforcement exists in build_all_indices.py via _validate_phase1_gates().

## 4. Retrieval Behavior Implemented

Implemented in apps/api/rag/index.py:

- embedding model loading via rag/embeddings.py
- FAISS retrieval
- optional hybrid fusion:
  - dense score + BM25 score
  - weighted by env vars
- optional MMR diversification
- quality weighting from metadata (gold/silver)
- deterministic ranking/tie-break ordering

Relevant runtime knobs (from index.py):

- RAG_HYBRID_ENABLED
- RAG_MMR_ENABLED
- RAG_HYBRID_DENSE_WEIGHT
- RAG_HYBRID_BM25_WEIGHT
- RAG_MMR_LAMBDA
- RAG_SEARCH_CANDIDATE_MULTIPLIER

## 5. Pinned Manifest and Replay Support

Implemented in apps/api/rag/index.py and apps/api/maf/tools/rag.py:

- search_with_pinned_index(..., pinned_manifest_hash=...)
- pinned loader cache by manifest hash
- manifest verification against manifest.sha256
- file checksum verification from manifest file entries
- tool_rag_search returns pins.rag_manifest_hash

Implemented in apps/api/maf/providers/rag_provider.py:

- inject_rag() requests search with pin support
- validates pinned hash mismatch and raises on mismatch
- stores compact RagHits in state.rag_hits and state.rag_by_step
- emits rag_search trace event with query hash and manifest hash

## 6. API Surface Implemented

Implemented in apps/api/routers/rag.py:

- GET /rag/ready
  - returns readiness, loaded index identity, and rag_manifest_hash
- POST /rag/search
  - requires filters.domain
  - returns hits + corpus/index metadata
- GET /rag/glossary/{domain}
  - loads domain glossary from rag/data/<domain>/domain-glossary.yaml

## 7. Runtime Notes

- The global helper is_ready() uses the default global loader (latest available index).
- Pinned search uses per-manifest cached loaders.
- Rag provider includes fail-open behavior for unsupported domain coverage in inject_rag() with explicit warnings in trace/run warnings.

## 8. What Is Not Just Documentation (Verified by Code)

The following are implemented in code, not just planned:

- multi-domain data folders under apps/api/rag/data/
- multi-domain build script and build summaries
- hybrid and MMR logic in retrieval path
- pinned manifest verification and mismatch enforcement
- MAF injection and trace emission integration
- operational verification tooling scripts under apps/api/rag/scripts/

## 9. Recommended Source of Truth

For implementation truth, use this file plus direct code references listed in Section 1.

Legacy or planning docs may contain outdated statements as behavior evolved.