# RAG Data vs Build Mismatch Findings

Last updated: 2026-04-14
Status: Confirmed mismatch

## Executive Summary

The RAG source data under `apps/api/rag/data/` is populated with newer canonical stories, but the currently loaded build/runtime is serving an older hospital-only snapshot.

Result:

- Data folder is real and used by build code.
- Active runtime does not reflect current data folder contents.
- Finance and ecommerce are not available in runtime.

## What Exists in Data Folder

Source files exist for all canonical domains:

- `apps/api/rag/data/hospital/stories.jsonl`
- `apps/api/rag/data/finance/stories.jsonl`
- `apps/api/rag/data/ecommerce/stories.jsonl`

Observed story counts from current JSONL files:

- hospital: 547 rows (`gold=442`, `silver=105`)
- finance: 362 rows (`gold=78`, `silver=284`)
- ecommerce: 107 rows (`gold=50`, `silver=57`)

Hospital story shape in current data:

- schema: `story-corpus/v2`
- ids: `US-C2-*`
- source values: `C2_P1`, `C2_P2`, `C2_P3` (plus minor `C3_P3`)
- journey distribution currently concentrated on `clinical-care`

## What Exists in Build and Runtime

Current build artifacts on disk:

- legacy root build files exist:
  - `apps/api/rag/build/chunks.parquet`
  - `apps/api/rag/build/vectors.faiss`
  - `apps/api/rag/build/manifest.json`
- versioned build exists only for hospital:
  - `apps/api/rag/build/hospital/1.0.0/20260127-223309/`
- no versioned build folders currently present for:
  - `apps/api/rag/build/finance/`
  - `apps/api/rag/build/ecommerce/`

Runtime readiness and search behavior:

- `GET /rag/ready` reports loaded identity:
  - domain: `hospital`
  - glossary_version: `1.0.0`
  - index_version: `20260127-223309`
  - manifest hash: `75d2bf2ee5ca5e5203785a423b589827025536f2d8ae890248109dbc82154b24`
- `POST /rag/search`:
  - hospital -> `200`
  - finance -> `404`
  - ecommerce -> `404`

Hospital runtime retrieval sample shows old-style ids:

- `hospital#hosp-story-2364`
- `hospital#hosp-story-2350`
- `hospital#hosp-story-2348`

## Direct Mismatch Evidence

Current data vs active build do not match:

- Current hospital data file contains 547 records with ids like `US-C2-2342`.
- Active build metadata contains only 34 rows with ids like `hosp-story-2342`.
- Active build source values show `dataset_c2_p1` (legacy style), while current data sources are `C2_P*`.

This confirms runtime is serving an older hospital corpus snapshot and not the full current data corpus.

## Code Path Confirmation

Build path does point to data folder:

- `apps/api/rag/scripts/build_all_indices.py` validates required files in `apps/api/rag/data/*/stories.jsonl`.
- `apps/api/rag/builder.py` loads stories from `apps/api/rag/data/<domain>/stories.jsonl`.

Runtime path uses built artifacts:

- `apps/api/rag/index.py` loads latest per-domain build (or pinned manifest).
- `apps/api/routers/rag.py` exposes `/rag/ready` and `/rag/search` endpoints.

Therefore, mismatch is not "data folder ignored by code"; mismatch is "runtime currently using stale/incomplete built artifacts".

## Likely Cause

Most likely current environment state is one or more of:

- no fresh all-domain rebuild was run against the current data files,
- backend is still serving previously built hospital-only artifacts,
- finance/ecommerce builds are missing from `apps/api/rag/build/`.

Additional indicator:

- `apps/api/rag/data/normalized/audit_report.json` contains external machine path references, suggesting artifacts may have been produced elsewhere and copied.

## Recommended Fix Sequence

1. Rebuild all domain indexes from current data:
   - run `apps/api/rag/scripts/build_all_indices.py` for `hospital finance ecommerce`.
2. Restart backend so loader picks up new artifacts.
3. Verify:
   - `/rag/ready` identity/hash,
   - `/rag/search` returns `200` for all three domains,
   - retrieved ids/titles reflect current canonical corpus (`US-*` style where expected).
4. Record final hashes and runtime evidence in Sprint 3 debug docs.
