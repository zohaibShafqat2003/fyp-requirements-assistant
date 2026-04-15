# Sprint 3B Plan

## Objective
Fix end-to-end metadata propagation and duplicate pressure so runtime retrieval returns useful, non-null metadata and less repetitive evidence.

## Scope
- In scope:
  - Raw -> normalized -> built metadata -> runtime mapping trace
  - Journey/persona propagation fixes
  - Exact and near-duplicate collapse
  - Deterministic generic title sharpening
  - Build-time quality gates and runtime verification
- Out of scope:
  - Prompt redesign
  - Validator redesign
  - Heavy ranking/MMR tuning
  - UI refactor

## Verification Run IDs
- Baseline run id: `b2218b2b-611a-4d61-bdd3-6278562dbe7f`
- Nodes: `System_Analyze`, `Business_Analyze`, `UIUX_Design`, `LeadDev_Plan`, `Validate`

## Tracer Story IDs
- `US-C2-2564`
- `US-C2-2535`
- `US-C2-3270`

## Files to Touch
- `apps/api/rag/scripts/normalize_stories.py`
- `apps/api/rag/builder.py`
- `apps/api/rag/index.py`
- `apps/api/routers/rag.py` (if runtime mapping is there)
- `apps/api/rag/scripts/dedupe_exact.py`
- `apps/api/rag/scripts/dedupe_near.py`
- `apps/api/rag/scripts/build_all_indices.py`

## Tests to Add
- `apps/api/tests/sprint3b/test_normalized_rows_preserve_journey_and_persona.py`
- `apps/api/tests/sprint3b/test_builder_writes_journey_and_persona_to_meta.py`
- `apps/api/tests/sprint3b/test_runtime_search_returns_journey_and_persona.py`
- `apps/api/tests/sprint3b/test_exact_duplicate_collapse_keeps_best_row.py`
- `apps/api/tests/sprint3b/test_near_duplicate_family_is_capped.py`
- `apps/api/tests/sprint3b/test_generic_title_rewrite_is_deterministic.py`
- `apps/api/tests/sprint3b/test_hospital_node_rag_results_have_non_null_metadata.py`
- `apps/api/tests/sprint3b/test_hospital_node_rag_results_not_overrun_by_single_title_family.py`

## Rebuild and Verification Commands
1. Normalize stories for all domains.
2. Re-run exact and near dedupe scripts.
3. Rebuild all indices.
4. Restart backend.
5. Re-run `/rag/ready`, `/rag/search`, and `/maf/debug/rag/{run_id}/{node}` checks.

## Acceptance Criteria
- Runtime top hits show non-null `journey` and `persona` in most cases.
- Node-level retrieval overlap drops and evidence sets become more differentiated.
- Duplicate-title pressure and dominant-family pressure are reduced.
- Fresh build manifest is active and retrieval still works across all domains.

## Execution Phases
1. Trace three IDs across all pipeline layers. (completed)
2. Fix failing layer (normalizer, builder, or runtime mapping). (completed)
3. Apply duplicate and title-quality controls. (completed)
4. Rebuild and verify with node-level debug. (pending)
5. Lock results in `SPRINT3B_FIXED_RESULT.md`.

## Phase A Outcome
- Traced IDs `US-C2-2564`, `US-C2-2535`, `US-C2-3270` across raw, normalized, and built metadata.
- Verified core `/rag/search` returns non-null `journey` and `persona`.
- Isolated null metadata issue to MAF runtime mapping path in `apps/api/maf/providers/rag_provider.py`.

## Phase B Outcome
- Implemented journey/persona/tags propagation in `apps/api/maf/providers/rag_provider.py` and expanded `RagHitMaf` schema.
- Fixed upstream field-loss in `apps/api/maf/tools/rag.py` so journey/persona/tags/domain are preserved from core search.
- Added rich debug enrichment in `apps/api/routers/maf.py` via `story_detail` lookup by hit id.

## Phase C Outcome
- Strengthened exact duplicate key in `apps/api/rag/scripts/dedupe_exact.py` to include domain/persona/journey/normalized_title/content_signature.
- Added near-duplicate family capping in `apps/api/rag/scripts/dedupe_near.py` with `--family-cap` and `near_duplicate_family_cap` reason codes.
- Added tests:
  - `apps/api/tests/sprint3b/test_exact_duplicate_collapse_keeps_best_row.py`
  - `apps/api/tests/sprint3b/test_near_duplicate_family_is_capped.py`

## Phase D Outcome
- Added pre-build top-family dominance gate in `apps/api/rag/scripts/build_all_indices.py`.
- Added generic-title pressure warning in build gates for early quality feedback.
- Representation quality upgraded in `apps/api/rag/builder.py` with structured chunk text sections (role/journey/objective/summary/flow/AC/keywords/tags).
- Added test:
  - `apps/api/tests/sprint3b/test_builder_chunk_text_is_structured.py`

## Current Test State
- `pytest tests/sprint3b -q` passing: 7 passed.
