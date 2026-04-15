# Sprint 3A Plan - RAG Metadata and Corpus Quality

Last updated: 2026-04-15

## Scope

- Refactor corpus normalization/build inputs for stronger retrieval structure.
- Complete for all canonical domains: `hospital`, `finance`, `ecommerce`.
- Prioritize metadata completeness and chunk quality before query/ranking tuning.

## Domains In Scope

- hospital
- finance
- ecommerce

## Files To Touch

- `apps/api/rag/scripts/normalize_stories.py`
- `apps/api/rag/scripts/split_by_domain.py`
- `apps/api/rag/builder.py`
- `apps/api/rag/scripts/build_all_indices.py`
- `apps/api/rag/index.py` (verify metadata surfaces at runtime)

## Migration Rules

- Deterministic normalization only (same input => same output).
- Canonical domain values only: `hospital`, `finance`, `ecommerce`.
- Canonicalize journey/persona using controlled vocabularies.
- Avoid null journey/persona unless genuinely unclassifiable.
- Keep one coherent story per chunk at build time.
- Remove exact and near-duplicate low-signal rows with stable tie-breaks.

## Tests To Add

- Metadata completeness per domain (`journey`, `persona` non-null rates).
- Duplicate/title quality thresholds.
- Split/build integrity checks for all domains.
- Retrieval checks validating non-null metadata in `/rag/search` results.

## Rebuild Command

```powershell
cd apps/api
c:/Users/DELL/Documents/fyp-requirements-assistant/.venv/Scripts/python.exe -m rag.scripts.build_all_indices
```

## Success Criteria

- Build manifests generated for all 3 domains.
- Corpus metadata completeness meets threshold gates.
- Retrieval results expose useful `journey` and `persona` values.
- Node-level retrieval overlap decreases and evidence differentiation improves.

## Phase 1 Execution (Completed)

1. Audited raw source files:
   - `apps/api/rag/data/hospital/stories.jsonl`
   - `apps/api/rag/data/finance/stories.jsonl`
   - `apps/api/rag/data/ecommerce/stories.jsonl`
2. Sampled 100 rows per domain (deterministic first-window sample).
3. Measured field completeness, journey/persona coverage, duplicate patterns, title genericness.
4. Recorded baseline and gaps in:
   - `docs/debug/SPRINT3A_METADATA_AUDIT.md`
   - `docs/debug/SPRINT3A_GAP_LIST.md`
