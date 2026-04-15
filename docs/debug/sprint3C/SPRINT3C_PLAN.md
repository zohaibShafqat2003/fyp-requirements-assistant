# Sprint 3C Plan

## Objective
De-collapse normalization and reduce dominant title-family retrieval pressure while preserving source-specific meaning.

## Scope
- Tighten title rewrite guardrails in normalization.
- Improve journey inference precision (reduce over-catch into `opd_consultation`).
- Enforce duplicate-family cap and family-aware quality pressure.
- Preserve source specificity in embedding text and debug traceability.

## In Scope Files
- `apps/api/rag/scripts/normalize_stories.py`
- `apps/api/rag/scripts/dedupe_exact.py`
- `apps/api/rag/scripts/dedupe_near.py`
- `apps/api/rag/scripts/split_by_domain.py`
- `apps/api/rag/builder.py`
- `apps/api/rag/scripts/build_all_indices.py`

## Initial Verification Run
- Run ID: `61d68293-9516-4390-b01d-45c4d408c64c`
- Nodes: `System_Analyze`, `Business_Analyze`, `UIUX_Design`, `LeadDev_Plan`, `Validate`

## Execution Phases
1. Baseline audit capture (title/journey collapse evidence). ✅ Completed (2026-04-15)
2. Title rewrite guardrails + `original_title` preservation. ✅ Completed (2026-04-15)
3. Journey precision rework (specific-before-generic routing). ✅ Completed (2026-04-15)
4. Family-cap tightening and distinct-subflow preservation. ✅ Completed (2026-04-15)
5. Family-aware quality pressure updates. ✅ Completed (2026-04-15)
6. Rebuild + fresh benchmark verification. ✅ Completed (2026-04-15, run id: `5e6674e8-8feb-46bc-9d5c-5106967b996a`)

### Phase 6 Verification Outcome
- Metadata completeness: improved to non-null journey/persona in top-8 across all target nodes.
- Family dominance: improved in System and LeadDev, still high in Business and Validate.
- Node overlap: partial improvement; BA/UIUX overlap remains elevated.

## Tests to Add (Sprint 3C)
- `apps/api/tests/sprint3c/test_generic_titles_are_rewritten_only_when_safe.py`
- `apps/api/tests/sprint3c/test_specific_titles_are_preserved.py`
- `apps/api/tests/sprint3c/test_record_access_maps_to_approvals_compliance.py`
- `apps/api/tests/sprint3c/test_lab_result_maps_to_diagnostics_lab.py`
- `apps/api/tests/sprint3c/test_billing_claim_maps_to_billing_insurance.py`
- `apps/api/tests/sprint3c/test_consultation_only_rows_map_to_opd_consultation.py`
- `apps/api/tests/sprint3c/test_dominant_schedule_outpatient_family_is_capped.py`
- `apps/api/tests/sprint3c/test_distinct_subflows_survive_family_cap.py`
- `apps/api/tests/sprint3c/test_hospital_node_rag_not_dominated_by_single_title_family.py`
- `apps/api/tests/sprint3c/test_hospital_node_rag_shows_multiple_journey_families.py`

## Success Criteria
- Journey/persona remain non-null in debug top hits.
- Top-8 title family dominance substantially reduced.
- OPD no longer swallows unrelated story intents.
- Distinct source stories remain distinct after normalization.
