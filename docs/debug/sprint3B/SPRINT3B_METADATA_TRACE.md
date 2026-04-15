# Sprint 3B Metadata Trace

## Purpose
Track where `journey` and `persona` are lost across the pipeline.

## Tracer IDs
- `US-C2-2564`
- `US-C2-2535`
- `US-C2-3270`

## Trace Matrix

| Tracer ID | Raw Row (stories.jsonl) | Normalized Row | Built Row (meta.parquet) | Runtime Hit (/rag/search or /maf/debug/rag) | Failure Layer |
|---|---|---|---|---|---|
| US-C2-2564 | journey=opd_consultation, persona=Nurse, title=Schedule outpatient consultation | journey=opd_consultation, persona=Nurse | journey=opd_consultation, persona=Nurse | Present in multiple nodes with journey=null, persona=null | MAF runtime mapping |
| US-C2-2535 | journey=opd_consultation, persona=Nurse, title=Record patient record for opd consultation | journey=opd_consultation, persona=Nurse | journey=opd_consultation, persona=Nurse | Present in multiple nodes with journey=null, persona=null | MAF runtime mapping |
| US-C2-3270 | journey=opd_consultation, persona=Nurse, title=Role-Based Access Control (RBAC) for Records | journey=opd_consultation, persona=Nurse | journey=opd_consultation, persona=Nurse | Present in multiple nodes with journey=null, persona=null | MAF runtime mapping |

## Stage-by-Stage Checklist

### 1) Raw Source
- File: `apps/api/rag/data/hospital/stories.jsonl`
- Capture fields: `id`, `title`, `persona`, `journey`, `story`, `acceptance_criteria`, `source`, `quality_tier`.
- Confirm whether persona/journey exist and whether values are specific enough.

### 2) Normalized Output
- Path: `apps/api/rag/data/normalized/` (active normalized output)
- Verify canonical fields are populated: `journey`, `persona`, `keywords`, `doc_kind`, rewritten `title`.

### 3) Built Metadata
- Path pattern: `apps/api/rag/build/hospital/<glossary_version>/<index_version>/meta.parquet`
- Verify persisted fields: `id`, `domain`, `journey`, `persona`, `title`, `source`, `keywords`.

### 4) Runtime Hits
- Endpoints:
  - `GET /rag/search`
  - `GET /maf/debug/rag/{run_id}/{node}`
- Confirm hit objects expose `journey` and `persona` from stored metadata.

## Decision Matrix

| Stage | journey/persona null? | Meaning |
|---|---|---|
| Raw | Yes | Source data weak |
| Normalized | Yes | Normalization failure |
| Built metadata | Yes | Builder persistence failure |
| Runtime only | Yes | Runtime mapping/serialization failure |

## Notes
- Baseline evidence (run id `b2218b2b-611a-4d61-bdd3-6278562dbe7f`) shows null `journey` and null `persona` in top-8 hits for all target nodes.
- Raw source rows verified in `apps/api/rag/data/hospital/stories.jsonl` at lines 119 (`US-C2-2535`), 133 (`US-C2-2564`), 470 (`US-C2-3270`).
- Normalized rows verified in `apps/api/rag/data/normalized/all.normalized.jsonl` at lines 61 (`US-C2-2535`), 90 (`US-C2-2564`), 793 (`US-C2-3270`).
- Built rows verified in `apps/api/rag/build/hospital/1.1.0/20260414-223208/meta.parquet` with non-null journey/persona for all three tracer IDs.
- Control check on `POST /rag/search` (query=`opd consultation`, filters.domain=`hospital`) returns non-null journey/persona.
- Therefore metadata is not lost in normalization, dedupe, build, or core `/rag/search`.
- Metadata is dropped in the MAF path before checkpoint debug output. In `apps/api/maf/providers/rag_provider.py`, `RagHitMaf` is created without assigning `journey` and `persona`.
