# RAG Data Build Mismatch Fix

Last updated: 2026-04-14
Status: Action guide (Sprint 3 pre-step fix)

## Issue

RAG build/runtime mismatch.

## What Current Evidence Proves

### Source Data Is Present

Real current source corpora exist in:

- apps/api/rag/data/hospital/stories.jsonl
- apps/api/rag/data/finance/stories.jsonl
- apps/api/rag/data/ecommerce/stories.jsonl

### Runtime Build Is Stale/Incomplete

Current runtime is using:

- hospital-only versioned build
- old-style IDs like hosp-story-*
- only 34 rows in active build metadata
- not the newer canonical US-C2-* corpus shape

### Finance and Ecommerce Are Missing in Build/Runtime

- No versioned build folders for finance/ecommerce
- /rag/search returns 404 for finance and ecommerce

## Mismatch Statement

Data folder is correct, but built artifacts are stale and incomplete.

## Correct Priority Now

### Do This First

- Rebuild all domain indexes from current data
- Restart backend
- Verify runtime is serving fresh artifacts

### Do Not Do Yet

- Step 4 probe fixtures
- Query tuning
- Rerank tuning
- Retrieval-quality scoring

These measurements are misleading until runtime reads the correct build.

## Step-by-Step Fix Guide

### Step 1 - Freeze Evidence Before Changes

Create or append a short before/after proof doc:

- docs/debug/SPRINT3_BUILD_FIX.md

Record:

- current /rag/ready output
- current hospital manifest hash
- finance /rag/search = 404
- ecommerce /rag/search = 404
- mismatch examples:
  - runtime IDs = hosp-story-*
  - source data IDs = US-C2-*

Note: docs/debug/RAG_DATA_BUILD_MISMATCH_FINDINGS.md already contains core evidence.

### Step 2 - Inspect Build Script Inputs

Check:

- apps/api/rag/scripts/build_all_indices.py
- apps/api/rag/builder.py

Verify:

- domain list includes hospital, finance, ecommerce
- no silent filtering excludes finance/ecommerce
- output path is versioned under apps/api/rag/build/<domain>/<glossary_version>/<index_version>/
- old legacy-root path is not primary destination

### Step 3 - Remove Ambiguity Around Old Artifacts

Current state includes:

- legacy root artifacts:
  - apps/api/rag/build/chunks.parquet
  - apps/api/rag/build/vectors.faiss
  - apps/api/rag/build/manifest.json
- hospital versioned build only:
  - apps/api/rag/build/hospital/1.0.0/20260127-223309/

Recommended action:

- do not hard-delete immediately unless required
- archive old legacy root artifacts
- keep backup of old hospital versioned build
- ensure next rebuild creates clean, new versioned output for all three domains

Suggested archive path:

- apps/api/rag/build/_archive_2026-04-14/

Reason:

- avoids accidental runtime loading of confusing old root manifest

### Step 4 - Run Full Multi-Domain Rebuild

Target domains:

- hospital
- finance
- ecommerce

Expected build outputs:

- apps/api/rag/build/hospital/<glossary_version>/<new_index_version>/
- apps/api/rag/build/finance/<glossary_version>/<new_index_version>/
- apps/api/rag/build/ecommerce/<glossary_version>/<new_index_version>/

Each should contain:

- vectors.faiss
- meta.parquet
- manifest.json
- manifest.sha256

### Step 5 - Verify Rebuilt Artifacts On Disk

For each domain, confirm:

- versioned directory exists
- manifest exists
- manifest hash file exists
- row/chunk counts are reasonable
- metadata reflects current source corpus shape

Most important hospital check:

- hospital build should no longer reflect old 34-row snapshot
- should align with current source reality (547 rows in source corpus)

ID style check:

- if IDs are transformed, mapping must be explainable and consistent
- output must clearly derive from current data, not old snapshot

### Step 6 - Restart Backend

After rebuild:

- stop API server
- restart API server cleanly
- restart any separate process that caches loaders

### Step 7 - Re-Run Runtime Verification

Check 1:

- GET /rag/ready

Expected:

- updated index_version
- updated rag_manifest_hash
- runtime identity consistent with rebuilt artifacts

Check 2:

- POST /rag/search with domain=hospital
- POST /rag/search with domain=finance
- POST /rag/search with domain=ecommerce

Expected:

- hospital = 200
- finance = 200
- ecommerce = 200

Check 3:

- inspect returned IDs/titles

Expected:

- results reflect current canonical corpus
- no stale hospital-only behavior

### Step 8 - Run One Fresh Smoke Per Domain

Run one fresh brief/benchmark for:

- hospital
- finance
- ecommerce

Inspect node debug:

- /maf/debug/rag/{run_id}/System_Analyze
- /maf/debug/rag/{run_id}/Business_Analyze

Expected:

- non-null manifest hash for all three domains
- non-zero hits where coverage exists
- no hospital-only null-manifest behavior for finance/ecommerce

### Step 9 - Update Audit Docs

Update:

- docs/debug/SPRINT3_BUILD_AUDIT.md
- docs/debug/SPRINT3_BAD_BASELINE.md

Add a section like "Build mismatch fix result" with:

- rebuild executed: yes/no
- backend restarted: yes/no
- finance build present: yes/no
- ecommerce build present: yes/no
- /rag/search finance status
- /rag/search ecommerce status
- fresh run node manifest hashes

## Pass/Fail Criteria

### Pass

- all three domains have versioned build folders
- backend restarted successfully
- /rag/search returns 200 for hospital, finance, ecommerce
- fresh node debug shows non-null manifest hash for all three domains
- retrieved results reflect current corpus, not stale hospital snapshot

### Fail

- finance/ecommerce still missing after rebuild
- /rag/search still returns 404 for finance/ecommerce
- runtime still serves old hospital-only identity
- fresh runs still show null manifest for non-hospital domains

## Recommended Sequence

Treat this as Sprint 3 pre-step fix:

1. Fix build/runtime mismatch
2. Re-run build audit
3. Resume Sprint 3 Step 4 probe creation
