# Sprint 12.3 — BA / AF Pipeline: Semantic-First Selection and Fair Gates

## Problem summary

- AF loses to native despite higher aggregate score when only soft quality deltas fire.
- Standalone flow threshold (0.70) rejects AF that is close (e.g. 0.636) without repair.
- Accuracy reports can mark native as pass while `missing_flow_ref_count` is high.
- Prompt wording ("normally" one flow) allows multi-flow merges.
- Merged `selected_flow_refs` should be repaired into standalone stories, not only penalized.

## Implementation phases (execution order)

### Phase 1 — Hard vs soft AF diagnostic errors

- Define `BA_AF_HARD_ERRORS` and `BA_AF_SOFT_ERRORS` in `apps/api/maf/runner.py`.
- Restrict runner “hard gate” to: diagnostic tokens in `BA_AF_HARD_ERRORS` plus safety gates (critical flow missing, NFR leak, malformed rate).
- Do **not** treat `quality_delta_below_threshold`, `standalone_flow_coverage_below_threshold`, or “below native” comparison tokens as hard gates.

### Phase 2 — Semantic-first candidate selection

- Add `_select_ba_candidate_semantic_first(...)` returning canonical source (`BA_SOURCE_LLM` / `BA_SOURCE_NATIVE_FALLBACK`), stories, accuracy report, and a short `selection_reason`.
- Rules: hard semantic failures (unexpected persona, actor conflict, wrong capability ref, invalid flow ref count) prefer the candidate that is clean; if both overall `status` fail, prefer AF when AF score is higher and AF has no hard semantic failures; prefer AF when `af_score >= native_score`; else close-score tie-break on semantic totals.

### Phase 3 — Hard prompt: one flow per story (rich flow mode)

- In `apps/api/af/agents/business_analyst.py`, replace “normally one flow” with mandatory wording and minimum story count = `required_flow_count × stories_per_flow`.
- Replace “coverage-driven / not exact count” with flow-driven minimums where required flows exist.

### Phase 4 — `invalid_flow_ref_count` in accuracy report

- In `_build_story_accuracy_report`, when `flow_matrix` is non-empty (rich flow mode), require exactly one `selected_flow_ref` per story; count violations and attach examples; fail status when count &gt; 0.

### Phase 5 — Missing flow refs must fail

- If `missing_flow_ref_count > 0`, set `status` to `fail` (in addition to existing actor/persona/capability rules).

### Phase 6 — Standalone threshold from env

- `BA_STANDALONE_FLOW_THRESHOLD` (default `0.60` for development; set `0.70` for stricter runs).

### Phase 7 — Split merged flow refs in postprocess

- Add `_split_merged_flow_refs_into_standalone_stories` and call it inside `_postprocess_ba_candidate` before coverage injection and before building the accuracy report; record `split_merged_flow_story_count` on the report.

### Phase 8 — Flow-grounded native fallback

- Add `_flow_grounded_baseline_stories(state)` and use when fallback is selected and `BA_NATIVE_FLOW_BASELINE_ON_FALLBACK` is enabled (default on), using normalized flow matrix keys.

### Phase 9 — `af_llm` vs `BA_SOURCE_LLM` consistency

- Treat `ba_source == "af_llm"` as LLM-selected everywhere runner compares to `BA_SOURCE_LLM` (flow baseline skip, accuracy source, af_selected flag).

### Phase 10 — Specialized hospital flow → persona map

- Add `SPECIALIZED_HOSPITAL_FLOW_PERSONAS` in `ba_domain_config.py` and consult it first inside `get_flow_preferred_personas` for hospital domain.

### Phase 11 — Tests

- AF wins when score higher and semantic hard failures are absent or favor AF.
- Missing flow refs force report fail.
- Split merged refs produces only single-ref stories and expected extra story count.

## Acceptance criteria

- With AF score &gt; native and no hard gates, winner is AF.
- Native accuracy report never shows `pass` when `missing_flow_ref_count > 0` or `invalid_flow_ref_count > 0` in rich flow mode.
- Postprocess splits multi-ref stories when matrix has metadata for extra flows.
- Standalone threshold configurable without code change.
