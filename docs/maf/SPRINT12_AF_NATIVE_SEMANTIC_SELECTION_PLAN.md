# Sprint 12.1 Implementation Plan

## AF vs Native Semantic Selection and Story Accuracy Hardening

## Objective

Upgrade BA candidate selection from structure-first to semantic-first so AF wins when safe and semantically cleaner, while native remains deterministic fallback only when truly better.

## Target Outcomes

- Prompt roles remain canonical end-to-end.
- Both AF and native candidates are post-processed through the same semantic repair pipeline before comparison.
- Final selected report passes:
  - `actor_conflict_count = 0`
  - `persona_flow_mismatch_count = 0`
  - `wrong_capability_ref_count = 0`
  - `missing_flow_ref_count = 0`
  - `missing_persona_count = 0`
  - `unexpected_persona_count = 0`
  - `standalone_flow_coverage_ratio >= 0.70` for `detailed` + `full/spec`

## Scope

- `apps/api/maf/runner.py`
- `apps/api/maf/state/contracts.py`
- `apps/api/tests/maf/test_sprint12_story_accuracy_grounding.py`
- `apps/api/tests/sprint5d/test_gap_apply_nfr_quarantine.py`
- Add runner integration tests under `apps/api/tests/maf/`

---

## Execution Order

### Phase 1 — Finalize Canonical Persona Source

Ensure `_selected_roles_from_state` is dedupe-safe (case-insensitive) and continuously enforced after intake and before BA.

Acceptance:

- `allowed_roles` and `rich_roles` always equal selected prompt roles when provided.

---

### Phase 2 — Enforce System Context Persona Sanitization

Keep `context_pack.key_personas` overwritten by selected roles after System Analyze.

Acceptance:

- SA cannot reintroduce ontology/default personas.

---

### Phase 3 — Normalize Flow Matrix and Resolver Fidelity

Harden flow matrix and preferred persona resolver:

- normalize flow keys with whitespace collapse.
- include selected + custom flows.
- keep capability/integration/entities/edge cases attached.

Acceptance:

- all rich brief flows discoverable via normalized key.

---

### Phase 4 — Introduce Unified Candidate Postprocess

Add `_postprocess_ba_candidate(stories, state, source)`:

1. rewrite unexpected personas
2. force actor consistency
3. inject missing flow stories via matrix
4. compute story accuracy report
5. return repaired stories + report

Apply this to both AF and native candidates before quality winner decision.

Acceptance:

- AF/native compared only after same semantic repair steps.

---

### Phase 5 — Semantic-First Winner Ranking

Use semantic rank before raw score tolerance:

- actor conflicts
- persona-flow mismatches
- wrong capability refs
- missing flow refs
- generic story count
- standalone flow coverage ratio
- then quality score

Acceptance:

- native wins when semantically cleaner, even if AF score is marginally higher.
- AF wins when semantically equal/better and within tolerance.

---

### Phase 6 — Hard/Soft Error Split

Define:

- hard: schema invalid, unresolved persona/journey, malformed output, hard critical flow failures
- soft: specificity below native, standalone shortfall (repairable), AC diversity gaps

Behavior:

- hard errors -> native fallback
- soft errors -> repair + re-evaluate; do not immediate fallback

Acceptance:

- fewer false AF fallbacks due to soft-only diagnostics.

---

### Phase 7 — Strengthen Standalone Flow Gate

For `depth=detailed` or `output_pack in {full,spec}`:

- enforce `standalone_flow_coverage_ratio >= 0.70` after repair pipeline.

Acceptance:

- low standalone ratio cannot pass in strict modes.

---

### Phase 8 — Penalize Generic Native Stories

In candidate comparison, apply generic penalties for:

- empty `capability_name`
- empty `selected_flow_refs`
- template phrases (`execute workflow steps`, `manage actions in ...`)

Acceptance:

- native no longer wins from structural validity when semantically generic.

---

### Phase 9 — Persist Complete Accuracy Reports

Persist:

- `ba_story_accuracy_report` (selected winner)
- `ba_af_story_accuracy_report`
- `ba_native_story_accuracy_report`

and include diagnostics in BA thread/debug payload.

Acceptance:

- run artifacts show both candidate reports + selected report.

---

### Phase 10 — RAG Query Enrichment Validation

Ensure query builder includes:

- roles, capabilities, selected/custom flows, integrations, edge cases, constraints, success metrics.

Acceptance:

- specialized prompt retrieval no longer dominated by generic hospital snippets.

---

### Phase 11 — Tests and Validation

Add/extend tests for:

1. postprocess applied before winner selection
2. semantic ranking can pick native over AF with higher AF score
3. generic native penalty allows AF win when semantically stronger
4. strict standalone threshold triggers fail/fallback in detailed/full
5. persisted AF/native/selected accuracy reports present

---

## Definition of Done

- semantic-first AF/native decision is active
- selected BA report passes strict semantic gates for specialized briefs
- tests cover postprocess ordering, ranking, penalties, and report persistence
- no regressions in persona-authority guarantees
