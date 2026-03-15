# DDA Fix Plan - Implemented Changes

Date: 2026-03-13
Status: Completed (Phases 1-10)
Reference plan: docs/dda/DDA-FIX-PLAN.md

## Scope
This document records what was implemented for the DDA Fix Plan, where each change was applied, and how it was verified.

## Phase 1 - Canonical Domain Governance
Goal: Make canonical `domain_id` the source of truth and carry it through the pipeline.

### What changed
- Added canonical `domain_id` to domain model output.
- Added strict domain hint normalization and alias mapping.
- Added strict validation for allowed domain IDs.
- Added `domain_id` fields to run state contracts.
- Updated runner to resolve canonical domain ID from domain pack first.

### Files and implementation
- apps/api/dda/models.py
  - Added `domain_id: str` to `DomainPack`.
- apps/api/dda/detector.py
  - Added `KNOWN_DOMAIN_IDS` and `UI_DOMAIN_ALIAS`.
  - Normalized `domain_hint` via alias mapping.
  - Raised `ValueError` for unknown hints.
  - Set `domain_id=final_domain_id` in `DomainPack` construction.
- apps/api/routers/maf.py
  - Added `_normalize_domain_hint()` and `_UI_TO_CANONICAL` mapping.
  - Applied normalization before invoking DDA.
- apps/api/maf/state/contracts.py
  - Added `domain_id` to `RunState`.
  - Added `domain_id` to `RunStatePatch`.
- apps/api/maf/runner.py
  - `_domain_id_from_domain_pack()` now prefers explicit `domain_pack.domain_id`.

## Phase 2 - AF Reconciliation Guard
Goal: Prevent AF from drifting canonical domain/persona state.

### What changed
- Added guard after `SYSTEM_ANALYZE` AF active path.
- If AF returns a non-canonical domain label, force canonical domain ID.
- If AF context misses canonical roles, inject them.

### Files and implementation
- apps/api/maf/runner.py
  - Added logs:
    - `af_context_pack_domain_drift`
    - `af_context_pack_missing_canonical_roles`
  - Enforced canonical overwrite behavior.

## Phase 3 - BA Persona Enforcement
Goal: Prevent invalid personas from entering story outputs.

### What changed
- Added journey-to-persona allowlist.
- Added persona validation function used during story generation.
- Dropped invalid story personas with warning.

### Files and implementation
- apps/api/maf/agents/business_analyst.py
  - Added `JOURNEY_PERSONA_MAP`.
  - Added `_validate_story_persona()`.
  - Wired validation into `generate_stories()`.
  - Added warning: `story_dropped_invalid_persona`.

## Phase 4 - Role Alias Authority and No Silent Fallback
Goal: Make role/persona normalization deterministic and auditable.

### What changed
- Introduced single authoritative `ROLE_ALIAS_MAP`.
- Logged synonym applications.
- Removed silent fallback to first allowed persona.
- Unresolved personas now return unresolved and are logged.

### Files and implementation
- apps/api/maf/agents/normalize_guard.py
  - Added `ROLE_ALIAS_MAP`.
  - Added `persona_synonym_applied` log.
  - Added `persona_unresolved_no_fallback` log.
  - Removed implicit fallback path.

## Phase 5 - UIUX Permission Role Governance
Goal: Ensure screen permissions only use canonical or known alias roles.

### What changed
- Validated each `permissions_required` role against allowed personas and alias map.
- Logged invalid permission roles.

### Files and implementation
- apps/api/maf/agents/uiux_agent.py
  - Imported `ROLE_ALIAS_MAP`.
  - Added validation guard in `build_uiux_pack()`.
  - Added warning: `uiux_invalid_permission_role`.

## Phase 6 - LeadDev Endpoint AuthZ Governance
Goal: Ensure endpoint authz roles are canonical.

### What changed
- Added endpoint authz validation helper.
- Dropped invalid roles and warned.
- Applied safe fallback to `authenticated` when all roles invalid.

### Files and implementation
- apps/api/maf/agents/leaddev_agent.py
  - Imported `ROLE_ALIAS_MAP`.
  - Added `_validate_endpoint_roles()`.
  - Added warning: `endpoint_authz_role_not_allowed`.
  - Applied validation in `build_dev_plan()`.

## Phase 7A - Early Validator Hard Gates
Goal: Detect governance violations early and block compose if severe.

### What changed
- Added cross-check validators for:
  - persona governance
  - domain consistency
  - endpoint roles
  - UIUX roles
- Added governance violation counter in runner.
- Added compose-blocking decision when high-severity governance violations exist.

### Files and implementation
- apps/api/validate/cross_checks.py
  - Added:
    - `check_persona_governance()`
    - `check_domain_consistency()`
    - `check_endpoint_roles()`
    - `check_uiux_roles()`
    - `run_governance_checks()`
- apps/api/maf/runner.py
  - Added `_count_governance_high_violations()`.
  - Added block marker: `7a_governance_violations_blocking_compose`.

## Phase 7B - Late Validator Gates
Goal: Add late checks after upstream normalization is in place.

### What changed
- Added story journey/persona conflict check.
- Added traceability link-health checks for orphan/zero-link scenarios.

### Files and implementation
- apps/api/validate/cross_checks.py
  - Added:
    - `check_story_journey_persona_conflicts()`
    - `check_traceability_link_health()`
  - Added `7b_*` violation tags.

## Phase 8 - Traceability Join Repair and Assertions
Goal: Fix link joins and add trace/spec quality assertions.

### What changed
- Normalized story IDs before joining traceability maps.
- Added traceability health assertions.
- Added spec parity assertions between JSON artifact IDs and markdown exports.

### Files and implementation
- apps/api/composer/traceability.py
  - Added `_normalize_id()`.
  - Normalized lookup maps (`screens`, `contracts`, `endpoints`, `tasks`).
  - Added `assert_trace_health()`.
  - Added `assert_spec_parity()`.

## Phase 9 - RAG Domain Filter Correctness
Goal: Ensure resolved alias domain is applied to the actual filter object.

### What changed
- After alias resolution, updated filter model with canonical domain.

### Files and implementation
- apps/api/rag/index.py
  - Added `filters = filters.model_copy(update={"domain": domain})` after alias resolution.
  - Added log: `rag_domain_alias_applied`.

## Phase 10 - Acceptance and Regression Verification
Goal: Prove fixes work end-to-end.

### How verified
- Ran full pipeline with run ID: `5c97c8f8-106f-4c21-9a8e-f06e0e7714b9`.
- Verified from trace and debug endpoints:
  - Compose completed.
  - RAG searches returned non-zero hits.
  - BA normalization guard present.
  - Guard decision events present.
  - Canonical domain remained stable as `domain_pack.domain_id = hospital` across:
    - DDA_Prepare
    - System_Analyze
    - Business_Analyze
    - Compose

### Persona Verification Evidence (Phases 3 and 4)
- Runtime trace check (`runner.ba_normalization_guard`) confirmed persona normalization executed.
- Observed mapping in run output: `Receptionist -> Clerk`.
- Observed warning in run output: `ba_normalized_personas: 'Receptionist'→'Clerk'`.
- `business_analyst` completion event confirmed story generation completed after validation (`stories_count = 24`).
- `roles_used` in completion event included normalized canonical role (`Clerk`).
- Verification command used during review:

```powershell
cd "C:\Users\adenj\OneDrive\Documents\fyp-requirements-assistant\apps\api"
& .venv\Scripts\python.exe -c @"
import json, pathlib
run_id='5c97c8f8-106f-4c21-9a8e-f06e0e7714b9'
p=pathlib.Path('../../data/traces')/f'{run_id}.trace.jsonl'
events=[json.loads(l) for l in p.read_text(encoding='utf-8').splitlines() if l.strip()]

norm=[e for e in events if e.get('type')=='runner.ba_normalization_guard']
ba_done=[e for e in events if e.get('type')=='agent_completed' and e.get('agent')=='business_analyst']

print('normalization_events=', len(norm))
if norm:
    d=norm[-1].get('data',{})
    print('persona_mappings=', d.get('persona_mappings'))
    print('warnings=', d.get('warnings'))

print('business_analyst_completed_events=', len(ba_done))
if ba_done:
    d=ba_done[-1].get('data',{})
    print('stories_count=', d.get('stories_count'))
    print('roles_used=', d.get('roles_used'))
"@
```

## Additional Fix Applied During Verification
- apps/api/maf/agents/business_analyst.py
  - Added missing import:
    - `from maf.agents.normalize_guard import ROLE_ALIAS_MAP`
  - Reason: runtime `NameError` during BA phase in AF mode.

## Final Result
All DDA Fix Plan phases are implemented and verified in code and runtime checks.
