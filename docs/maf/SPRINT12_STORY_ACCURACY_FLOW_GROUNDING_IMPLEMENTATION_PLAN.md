# Sprint 12 Implementation Plan

## Story Accuracy and Flow-Capability Grounding

## Context

Persona coverage is now enforced and passes (`missing_persona_count = 0`, `unexpected_persona_count = 0`).  
The remaining gap is semantic quality: stories can still be persona-flow mismatched, capability-flow mismatched, generic, or weakly standalone.

This sprint upgrades BA quality from **coverage-only** to **accuracy-first**.

## Sprint Goal

Ensure every BA story is accurate across:

1. persona
2. selected flow
3. capability
4. journey
5. entities/integrations context
6. AC actor consistency
7. business value alignment
8. standalone flow coverage (for detailed/full)

## Non-Goals

- Replacing AF/MAF architecture
- Changing external API contract shape for existing endpoints
- Removing deterministic persona coverage safeguards

---

## Scope

- `apps/api/maf/runner.py`
- `apps/api/af/agents/business_analyst.py`
- `apps/api/af/agents/ba_domain_config.py` (only if additional flow rules are needed)
- BA/RAG query builder paths used by MAF run intake
- Tests under `apps/api/tests/maf` and `apps/api/tests/sprint*` where relevant

---

## Implementation Phases

### Phase 1 — Prompt Flow Matrix (Single Source of Truth)

**File:** `apps/api/maf/runner.py`

Add:

- `_build_prompt_flow_matrix(capabilities: list[dict]) -> dict[str, dict]`

Matrix fields per flow:

- `flow`
- `capability_name`
- `integrations`
- `entities`
- `edge_cases`

Rules:

- Include both `selected_flows` and `custom_flows`
- Lowercase-key index for deterministic lookup
- Deduplicate by normalized flow string

Acceptance criteria:

- Every prompt flow from rich brief appears in matrix.
- Matrix remains stable across reruns for same input.

---

### Phase 2 — Preferred Persona Resolver per Flow

**File:** `apps/api/maf/runner.py` (shared selection/repair utility level)

Add:

- `_preferred_personas_for_flow(flow: str, allowed_roles: list[str]) -> list[str]`

Behavior:

- Use keyword buckets for specialized roles:
  - triage/trauma -> `Triage Specialist`, `Anesthesiologist`
  - telemetry/device/maintenance -> `Medical Bio-Engineer`
  - nutrition/allergen/feed -> `Dietician`
  - outbreak/infection/sterilization -> `Epidemiologist`, `Waste Management Supervisor`
  - medico-legal/court/notary -> `Hospital Legal Counsel`, `QA Specialist`
  - rehab/mobility -> `Physiotherapist`
  - psychological/mental -> `Mental Health Counselor`
  - donor/endowment/naming rights -> `Donor Relations Manager`
  - insurance/coverage/claim -> `Insurance Liaison`
  - waste/biohazard/clearance -> `Waste Management Supervisor`
  - qa/quality/integrity/audit -> `QA Specialist`
  - feedback/experience -> `Patient Experience Advocate`
- Return only roles that exist in allowed roles.

Acceptance criteria:

- No unrelated role selected for a strongly typed specialized flow.

---

### Phase 3 — Persona-Flow Mismatch Validator

**File:** `apps/api/maf/runner.py`

Add:

- `_story_flow_persona_mismatch(story, allowed_roles, flow_matrix) -> list[dict]`

And aggregate:

- `persona_flow_mismatch_count`
- `persona_flow_mismatch_examples`

Rule:

- If `selected_flow_refs` contain a flow with preferred personas and story persona is outside preferred set, mark mismatch.

Acceptance criteria:

- Mismatch report emitted for incorrect pairings.
- Incorrect pairing contributes to candidate rejection/ranking.

---

### Phase 4 — Replace Blind Flow Attachment

**File:** `apps/api/maf/runner.py`

Current anti-pattern:

- missing flow -> attach to any story

New behavior:

- missing flow -> find compatible story by persona + semantic body match
- if none exists -> create dedicated flow story

Add:

- `_find_story_for_flow(stories, flow, allowed_roles) -> int | None`

Acceptance criteria:

- No unrelated flow refs are attached to unrelated persona stories.

---

### Phase 5 — Dedicated Missing-Flow Story Generation

**File:** `apps/api/maf/runner.py`

Add:

- `_story_for_flow(flow, flow_meta, allowed_roles, domain) -> dict`

Constraints:

- Persona chosen from `_preferred_personas_for_flow` first
- `capability_name`, `selected_flow_refs`, `integrations`, `entities` must align to matrix
- Story/Objective/Flow/AC must reference same flow and actor
- Deterministic ID generation via existing stable id helper

Acceptance criteria:

- Missing specialized flows create role-appropriate dedicated stories.

---

### Phase 6 — Actor Consistency Repair

**File:** `apps/api/maf/runner.py` (post BA normalization, pre final save)

Add:

- `_force_actor_consistency(story) -> dict`

Repairs:

- AC phrases like `Only users with the Nurse role` rewritten to story persona role when mismatched
- objective/story text role mentions corrected where safe
- dual-role title prefixes normalized (`PersonaA RoleB ...`)

Acceptance criteria:

- `actor_conflict_count == 0` after repair stage.

---

### Phase 7 — Candidate Selection Upgrade (AF vs Native)

**File:** `apps/api/maf/runner.py`

Add candidate ranking:

- `_candidate_quality_rank(report) -> tuple`

Priority:

1. lower actor conflicts
2. lower persona-flow mismatches
3. lower missing-flow-ref count
4. higher standalone coverage
5. higher quality score

Rule:

- If AF has semantic mismatches and native does not, prefer native even when score delta is small.

Acceptance criteria:

- AF cannot win with worse semantic consistency than native.

---

### Phase 8 — Standalone Coverage as Hard Gate in Detailed/Full

**Files:** `apps/api/maf/runner.py`, BA coverage gate logic path

Policy:

- For `depth == detailed` or `output_pack in {"full","spec"}`:
  - require `standalone_flow_coverage_ratio >= 0.70` (configurable)
- For smaller modes:
  - keep softer coverage threshold

Acceptance criteria:

- Detailed/full runs fail or repair when standalone flow coverage is weak.

---

### Phase 9 — RAG Query Enrichment for Specialized Inputs

**File(s):** MAF query composition logic (`_brief_text` or equivalent in runner/tools)

Include in retrieval query text:

- roles
- capability names
- selected flows
- custom flows
- integrations
- edge cases
- constraints
- success metrics

Acceptance criteria:

- Retrieved evidence includes specialized domains (biomedical telemetry, legal governance, infection control, donor/endowment, rehab, nutrition, waste clearance), not only generic hospital examples.

---

### Phase 10 — Story Accuracy Report and Final Gate

**File:** `apps/api/maf/runner.py` (+ state contract if persisted)

Add report:

- `ba_story_accuracy_report`

Fields:

- `status`
- `actor_conflict_count`
- `persona_flow_mismatch_count`
- `wrong_capability_ref_count`
- `missing_flow_ref_count`
- `standalone_flow_coverage_ratio`
- `generic_story_count`

Gate (detailed/full):

- actor conflicts = 0
- persona-flow mismatches = 0
- wrong capability refs = 0
- missing persona = 0
- unexpected persona = 0
- standalone coverage >= 0.70

Acceptance criteria:

- Story set cannot pass with semantic contradictions.

---

## Hard-Fail Pattern List

Block or repair these patterns:

- Persona A but AC authorizes Persona B
- Objective references a different role than `persona`
- `selected_flow_refs` from unrelated capability
- `capability_name` inconsistent with flow refs
- Dual-role title like `Mental Health Counselor Nurse ...`
- duplicate noun titles (`Appointment Appointment`)
- template filler (`execute workflow steps`, `manage actions in ...`)
- `Mandatory Standalone Flows workspace` used as generic fallback for rich specialized flows

---

## Data Model / State Updates

Add persisted state payload(s):

- `ba_story_accuracy_report`
- optional debug payload:
  - `ba_story_accuracy_examples`
  - `ba_flow_matrix_summary`

If using typed state:

- update `RunState` and `RunStatePatch` in `apps/api/maf/state/contracts.py`

---

## Tests (Required)

### Unit Tests

1. prompt flow matrix includes selected + custom flows
2. preferred persona resolver maps specialized flows correctly
3. mismatch validator flags persona-flow contradictions
4. flow attachment does not assign incompatible flows
5. dedicated missing-flow stories use correct persona/capability/flow
6. actor consistency repair rewrites conflicting AC role references

### Integration / Runner Tests

1. AF/native selection prefers semantically cleaner candidate
2. detailed/full fails when standalone coverage < threshold
3. `ba_story_accuracy_report` present and pass/fail is correct
4. end-to-end specialized brief produces zero actor conflicts and zero persona-flow mismatches

### Regression Fixtures

Use the Vitalis brief class with specialized roles/capabilities to prevent drift back to generic hospital patterns.

---

## Rollout Plan

1. Implement Phases 1-3 behind debug logs.
2. Implement Phases 4-6 with repair mode enabled.
3. Implement Phase 7 selection changes in shadow compare logs first.
4. Enable Phase 8 hard gate only for detailed/full.
5. Enable Phase 10 report + final gate.
6. Validate on Vitalis prompt and at least one generic hospital prompt for non-regression.

---

## Risks and Mitigations

- **Risk:** Over-strict gates may reduce output count.
  - **Mitigation:** deterministic repair before fail; only hard-fail after repair.
- **Risk:** Keyword resolver misses novel specialized role phrases.
  - **Mitigation:** keep rule table extendable; log unknown flow-persona decisions.
- **Risk:** Native chosen more often may reduce AF experimentation.
  - **Mitigation:** keep shadow comparisons and telemetry for AF quality diagnostics.

---

## Definition of Done

- Persona coverage remains pass.
- Semantic accuracy gates pass:
  - `actor_conflict_count = 0`
  - `persona_flow_mismatch_count = 0`
  - `wrong_capability_ref_count = 0`
  - standalone flow coverage threshold met for detailed/full
- AF/native selection favors semantic correctness.
- Vitalis specialized brief outputs role-appropriate, flow-grounded stories with minimal generic templating.
