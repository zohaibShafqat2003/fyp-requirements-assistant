# Sprint 2B Complete

Last updated: 2026-04-14
Status: Completed (code + tests + implementation docs), final runtime benchmark refresh optional

## Objective Achieved

Sprint 2B closed the post-DDA canonical role propagation gap. DDA canonical roles are now preserved downstream instead of drifting to legacy generic aliases.

Primary defect fixed:
- Receptionist -> Clerk drift
- Hospital Admin -> Admin drift

## Scope Delivered

In-scope items completed:
- canonical role preservation across downstream stages
- one-way alias governance (alias -> canonical only)
- centralized resolver usage for persona/auth role checks
- validator canonicalize-before-fail behavior
- GapApply repair-before-drop behavior
- AF parity enforcement for role canonicalization post-processing

Out-of-scope items intentionally not reopened:
- RAG redesign
- BA depth redesign
- UIUX realism redesign
- LeadDev realism redesign
- validator threshold redesign
- composer redesign

## Implemented Files

Core MAF path:
- apps/api/maf/agents/normalize_guard.py
- apps/api/maf/agents/business_analyst.py
- apps/api/maf/agents/uiux_agent.py
- apps/api/maf/agents/leaddev_agent.py
- apps/api/maf/agents/validator.py
- apps/api/validate/cross_checks.py
- apps/api/maf/runner.py
- apps/api/routers/maf.py

AF parity path:
- apps/api/af/agents/uiux_agent.py
- apps/api/af/agents/leaddev_agent.py
- apps/api/af/agents/gap_agent.py

## Rule Governance Added

Canonical role law enforced:
- roles from brief/rich_roles/agent_kit/allowed_roles must remain canonical
- allowed alias direction is toward canonical labels only
- disallowed canonical-to-generic rewrites removed

Reference:
- docs/debug/SPRINT2B_RULES.md

## Sprint 2B Test Coverage Added

New Sprint2B-focused tests:
- apps/api/tests/sprint2/test_dda_role_alias_maps_to_canonical_only.py
- apps/api/tests/sprint2/test_hospital_persona_canonical_preservation.py
- apps/api/tests/sprint2/test_uiux_permission_roles_use_canonical_allowed_roles.py
- apps/api/tests/sprint2/test_leaddev_endpoint_auth_uses_canonical_roles.py
- apps/api/tests/sprint2/test_validator_canonicalizes_before_role_failure.py
- apps/api/tests/sprint2/test_gap_apply_repairs_alias_before_drop.py
- apps/api/tests/sprint2/test_cross_domain_alias_map_does_not_break_finance.py
- apps/api/tests/sprint2/test_cross_domain_alias_map_does_not_break_ecommerce.py

## Verification Evidence

Documented Sprint2B artifacts:
- docs/debug/SPRINT2B_PLAN.md
- docs/debug/SPRINT2B_BAD_BASELINE.md
- docs/debug/SPRINT2B_ROLE_PROPAGATION.md
- docs/debug/SPRINT2B_FIXED_RESULT.md
- docs/debug/SPRINT2B_SCORECARD.md
- docs/debug/SPRINT2B_RULES.md

Test result checkpoint:
- pytest tests/sprint2 -q -> 20 passed

## Completion Gate Status

- Canonical role preservation: PASS
- BA persona alignment: PASS
- UIUX permission alignment: PASS
- LeadDev auth alignment: PASS
- Validator canonicalization-before-fail: PASS
- GapApply repair-before-drop: PASS
- AF role-canonicalization parity: PASS
- Cross-domain regression safety: PASS in Sprint2 suite context

## Notes

- Sprint 2 detector/journey fixes remained intact.
- Sprint 2B specifically addressed downstream role integrity.
- Optional final benchmark rerun can be executed to refresh latest run IDs in debug result docs before moving to the next sprint.
