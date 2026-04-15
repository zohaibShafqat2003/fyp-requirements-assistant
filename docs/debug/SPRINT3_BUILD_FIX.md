# Sprint 3 Build Fix Evidence

Last updated: 2026-04-14
Status: Completed (core mismatch fixed)

## Before State (Frozen)

### /rag/ready

- status: 200
- rag_manifest_hash: 75d2bf2ee5ca5e5203785a423b589827025536f2d8ae890248109dbc82154b24
- identity.domain: hospital
- identity.glossary_version: 1.0.0
- identity.index_version: 20260127-223309
- identity.total_chunks: 34

### /rag/search status by domain

- hospital: 200
- finance: 404
- ecommerce: 404

### Mismatch examples

Runtime hospital hits (sample IDs):

- hospital#hosp-story-2364
- hospital#hosp-story-2350
- hospital#hosp-story-2348

Current source data IDs in `apps/api/rag/data/hospital/stories.jsonl` (sample):

- US-C2-2342
- US-C2-2343
- US-C2-2350

Conclusion before fix:

- Runtime is serving stale hospital-only build artifacts and not serving finance/ecommerce.

## Actions Executed

1. Archived legacy root artifacts:
	- moved `apps/api/rag/build/chunks.parquet`
	- moved `apps/api/rag/build/vectors.faiss`
	- moved `apps/api/rag/build/manifest.json`
	- archive path: `apps/api/rag/build/_archive_2026-04-14/`
2. Rebuilt all domains from current data using:
	- `python -m rag.scripts.build_all_indices --domains hospital finance ecommerce`
3. Patched runtime loader behavior in `apps/api/rag/index.py`:
	- `search()` now uses domain-aware loader (`_get_latest_loader_for_domain(filters.domain)`)
	- readiness/identity now use configurable ready loader (`RAG_READY_DOMAIN`, default hospital)
	- replaced non-ASCII manifest log marker with ASCII-safe log output
4. Restarted API on port 8000 with user command:
	- `cd apps/api`
	- `.venv\Scripts\activate`
	- `python -m uvicorn main:app --reload --port 8000`

## After State (Verified)

### /rag/ready

- status: 200
- rag_manifest_hash: c5264ae0a2b22be962db9aecd38ad37b3cd17a96850912d32fc5d045f2008794
- identity.domain: hospital
- identity.index_version: 20260414-181642
- identity.total_chunks: 547

### /rag/search status by domain

- hospital: 200
- finance: 200
- ecommerce: 200

### Sample returned IDs now reflect current corpus style

- hospital sample IDs:
  - US-C2-2495
  - US-C2-3266
  - US-C2-2438
- finance sample IDs:
  - US-C1-485
  - US-C1-048
  - US-C1-068
- ecommerce sample IDs:
  - US-C3-4290
  - US-C3-4723

## Step 8 Smoke Note

- Created fresh smoke run IDs for hospital/finance/ecommerce via `/maf/hello`.
- Those runs remained at checkpoints `NodeA,NodeB` and final `status=failed` with `model_id=local-stub`.
- Result: full-node debug validation (`/maf/debug/rag/{run_id}/System_Analyze|Business_Analyze`) is blocked in this environment until model/runtime config is fixed for full pipeline execution.
