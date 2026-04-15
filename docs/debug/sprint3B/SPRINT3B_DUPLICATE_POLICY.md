# Sprint 3B Duplicate Policy

## Goal
Reduce exact and near-duplicate retrieval pressure while preserving highest-quality representative stories.

## Exact Duplicate Key
Use this deterministic key:

`domain + persona + journey + normalized_title + normalized_story_hash`

Rows with the same exact key collapse to one representative.

## Near-Duplicate Family Key
Use this softer cluster key:

`domain + persona + journey + business_objective + title_similarity_cluster`

Cluster semantically similar title variants (for example, repeated outpatient scheduling phrasing).

## Representative Selection (Keep Policy)
Keep one row per exact cluster using this order:
1. Richer acceptance criteria depth
2. Better metadata completeness
3. Higher quality tier (`gold` over `silver`)
4. More specific title
5. Stable lexical `id` tie-break

## Family Cap Policy
For near-duplicate families:
- Keep max 2 to 3 strongest rows by quality score.
- Drop weak repetitive variants.
- Only keep additional variants when they represent distinct subflows.

## Deterministic Title Sharpening
Rewrite only when title is generic and body/AC provide enough evidence.

Examples:
- `Schedule outpatient consultation` -> `Book OPD appointment for patient`
- `Record patient record for opd consultation` -> `Record patient visit details during OPD consultation`
- `Role-Based Access Control (RBAC) for Records` -> `Restrict patient record access by staff role`

## Guardrails
- Never invent business meaning absent in text.
- Rewrite must be deterministic and reproducible.
- Preserve original id and source lineage.

## Build Quality Gates Linked to Duplication
- Duplicate title ratio threshold
- Top-family dominance threshold
- Warn/fail behavior must be deterministic and logged

## Implementation Targets
- `apps/api/rag/scripts/dedupe_exact.py`
- `apps/api/rag/scripts/dedupe_near.py`
- `apps/api/rag/scripts/normalize_stories.py`
- `apps/api/rag/scripts/build_all_indices.py`
