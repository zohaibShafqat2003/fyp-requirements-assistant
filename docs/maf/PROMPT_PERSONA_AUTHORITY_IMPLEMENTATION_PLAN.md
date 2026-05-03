# Prompt-Authoritative Persona Coverage Implementation Plan

## Objective

Enforce this invariant in AF/MAF:

- Prompt-provided roles are the canonical persona source.
- In detailed/full generation, every allowed persona appears in at least one story when story budget allows.
- No unexpected personas appear unless explicitly provided in prompt roles.

## Target Outcome

For a 13-role hospital brief, BA coverage must reach:

```json
{
  "allowed_role_count": 13,
  "used_persona_count": 13,
  "missing_persona_count": 0,
  "unexpected_persona_count": 0
}
```

## Scope

- `apps/api/maf/runner.py`
- `apps/api/af/agents/ba_domain_config.py`
- `apps/api/af/agents/business_analyst.py`
- Tests in AF/MAF test modules (see Phase 9)

---

## Implementation Order (Required)

### 1) Resolve prompt-role conflict (`Billing Officer`)

If prompt constraints mention `Billing Officer` but selected roles do not include it, rewrite requirement text to:

- `Hospital Admin` and/or `Welfare Officer` approval for billing/insurance/Zakat discharge gate.

Acceptance:

- No hard dependency on `Billing Officer` when absent from selected roles.

---

### 2) Update hospital journey persona defaults

File: `apps/api/af/agents/ba_domain_config.py`

- Replace hospital `BA_JOURNEY_PERSONA_MAP` entries with specialist-aware defaults:
  - Include `Auditor`, `Data Protection Officer`, `Radiologist`, `Surgical Lead`, `Surgical Coordinator`, `Welfare Officer`.
  - Remove default reliance on `Billing Officer` in transaction processing.

Acceptance:

- Journey map includes specialist roles in relevant journeys.
- `transaction_processing` no longer defaults to `Billing Officer`.

---

### 3) Strengthen flow-level preferred personas

File: `apps/api/af/agents/ba_domain_config.py`

- Update `BA_FLOW_PREFERRED_PERSONAS["hospital"]` to include specialist mappings:
  - Imaging/radiology -> `Radiologist`
  - OT/surgical/pre-op -> `Surgical Coordinator`, `Surgical Lead`
  - Audit/privacy/RBAC/MFA -> `Auditor`, `Data Protection Officer`
  - Billing/insurance/Zakat -> `Welfare Officer`, `Hospital Admin`

Acceptance:

- Legacy fallback roles are not preferred over selected specialist roles.
- Flow hints are compatible with selected-role filtering.

---

### 4) Enforce BA prompt persona contract

File: `apps/api/af/agents/business_analyst.py`

- Add explicit system prompt contract:
  - Allowed personas are authoritative.
  - Use only allowed personas.
  - No aliases/inventions (`Staff`, `Clerk`, `User`, generic `Officer`/`Admin`) unless explicitly allowed.
  - In detailed/full mode, every allowed persona must appear if budget allows.
- Add user prompt reinforcement:
  - `Allowed personas EXACTLY (...)`
  - `Persona coverage required: yes`
  - Missing persona coverage is unacceptable in detailed/full mode.

Acceptance:

- BA prompt contains mandatory persona-coverage language and specialization guidance.

---

### 5) Raise BA generation target to at least persona count

File: `apps/api/af/agents/business_analyst.py`

- After `_coverage_target(...)`, enforce:
  - `target_min >= len(_personas)`
  - `target_recommended >= len(_personas)`
  - `target_final_generation_limit >= len(_personas)`

Acceptance:

- Story budget can always cover all selected personas.

---

### 6) Canonicalize selected roles in MAF runner

File: `apps/api/maf/runner.py`

- Add `_selected_roles_from_state(state) -> list[str]` to unify roles from:
  - `allowed_roles`
  - `rich_roles`
  - `rich_brief.roles`
  - `brief.roles`
- After rich brief intake, force both:
  - `state.allowed_roles = selected_roles`
  - `state.rich_roles = selected_roles`

Acceptance:

- Pipeline does not drift back to ontology defaults after rich brief ingestion.

---

### 7) Sanitize System Analyst context personas

File: `apps/api/maf/runner.py`

- Add `_sanitize_context_personas_to_selected_roles(context_pack, selected_roles)`.
- After `System_Analyze`, overwrite `context_pack["key_personas"]` with selected roles.
- Store repair summary under governance (for traceability).

Acceptance:

- `context_pack.key_personas` exactly equals selected roles when selected roles exist.

---

### 8) Rewrite unexpected personas before gap repair

File: `apps/api/maf/runner.py`

- Add `_rewrite_unexpected_personas(stories, allowed_roles) -> (stories, report)`.
- Apply deterministic rewrite mapping for known semantics:
  - Billing/insurance/Zakat -> `Welfare Officer` (or `Hospital Admin`)
  - Audit/privacy -> `Auditor` or `Data Protection Officer`
  - Imaging -> `Radiologist`
  - Surgical -> `Surgical Coordinator` (fallback `Hospital Admin`)

Acceptance:

- Unexpected persona count is reduced before missing-persona injection.

---

### 9) Inject deterministic stories for missing personas

File: `apps/api/maf/runner.py`

- Add:
  - `_persona_coverage_report(stories, allowed_roles)`
  - `_journey_for_persona_flow(persona, flow)`
  - `_story_for_missing_persona(...)`
- After BA selection:
  1. Compute coverage report.
  2. Inject one deterministic story per missing persona.
  3. Recompute report.
  4. Persist:
     - `ba_persona_coverage_report`
     - `ba_selected_persona_coverage_report`
     - updated `stories`, `selected_story_count`

Acceptance:

- Missing persona count reaches zero when story budget allows.
- Coverage report status is `pass`.

---

### 10) Add regression tests

Add tests for:

1. **All prompt roles used after repair**
   - Starts with partial stories.
   - Runs missing persona injection.
   - Ends with `missing_persona_count == 0`.

2. **Unexpected role rewrite**
   - `Billing Officer` rewritten when not selected.
   - Tracks rewrite report count.

3. **Journey map includes specialists**
   - Hospital map contains specialist roles in intended journeys.

Acceptance:

- All new tests pass.
- Existing relevant AF/MAF tests remain green.

---

## Data and Telemetry Requirements

- Persist persona coverage report on state for downstream validation.
- Add governance summary entries for:
  - system persona sanitization
  - unexpected persona rewrite report
- Keep deterministic output shape and stable ordering where feasible.

## Validation Checklist

- Run targeted tests for modified modules.
- Run full relevant AF/MAF test subset.
- Verify one end-to-end run with the 13-role hospital brief:
  - No `Billing Officer` unless explicitly provided.
  - Coverage report shows all 13 selected personas used.
  - Specialist personas appear in relevant story flows.

## Risks and Mitigations

- **Risk:** Overwriting context personas may hide upstream SA intent.
  - **Mitigation:** Store sanitize report with removed/added personas.
- **Risk:** Repair-injected stories may be lower quality than LLM-authored stories.
  - **Mitigation:** Keep deterministic templates minimal but valid; prefer flow-capability alignment.
- **Risk:** Excessive story growth.
  - **Mitigation:** Gate injection by detailed/full mode and story budget policy.

## Definition of Done

- Prompt roles are authoritative from intake to final story set.
- BA output never includes unexpected personas unless explicitly allowed.
- Detailed/full runs achieve complete selected persona coverage via generation + deterministic repair.
- Tests cover rewrite, injection, and specialist-map regression.
