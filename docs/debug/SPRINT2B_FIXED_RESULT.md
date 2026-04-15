# SPRINT2B_FIXED_RESULT

Last updated: 2026-04-14
Status: Code completed, final runtime evidence pending refresh

## Step-by-Step Completion Record

Step 1 complete:
- Sprint2B benchmark + baseline docs established.

Step 2 complete:
- canonical role law explicitly defined and enforced as one-way alias governance.

Step 3 complete:
- centralized canonical resolver established in normalization guard.

Step 4 complete:
- deterministic MAF path patched:
	- BA persona acceptance
	- UIUX permission role canonicalization
	- LeadDev endpoint auth canonicalization
	- Validator/cross-check canonicalize-before-fail
	- GapApply repair-before-drop behavior

Step 5 complete:
- AF path parity patched/enforced:
	- AF UIUX post-parse permissions canonicalization
	- AF LeadDev post-parse auth canonicalization
	- AF Gap action persona canonicalization before apply

Step 6 complete:
- focused Sprint2B tests added for alias direction, preservation, and cross-domain safety.

## Test Additions

- apps/api/tests/sprint2/test_dda_role_alias_maps_to_canonical_only.py
- apps/api/tests/sprint2/test_hospital_persona_canonical_preservation.py
- apps/api/tests/sprint2/test_uiux_permission_roles_use_canonical_allowed_roles.py
- apps/api/tests/sprint2/test_leaddev_endpoint_auth_uses_canonical_roles.py
- apps/api/tests/sprint2/test_validator_canonicalizes_before_role_failure.py
- apps/api/tests/sprint2/test_gap_apply_repairs_alias_before_drop.py
- apps/api/tests/sprint2/test_cross_domain_alias_map_does_not_break_finance.py
- apps/api/tests/sprint2/test_cross_domain_alias_map_does_not_break_ecommerce.py

## Runtime Evidence

- hospital benchmark run_id: 6e34b529-e853-4c7c-aa08-cdf38edb0978
- hospital benchmark session_id: a99a9742-193b-46d5-98b1-cf2c94149899
- role verification artifact: docs/debug/SPRINT2B_ROLE_VERIFY.generated.json
- role verification verdict: PASS (violations=0)

Role evidence snapshot from verifier:
- allowed_roles includes Hospital Admin and Receptionist
- Business_Analyze personas contain canonical labels only (no Admin/Clerk drift)
- UIUX_Design permissions contain canonical labels only
- LeadDev_Plan authz contains canonical labels only

Cross-domain note:
- Sprint2 suite remains green and includes cross-domain safety tests.
- finance/ecommerce run IDs can be refreshed separately if required for explicit runtime trace attachments.

Expected disappearance checks:
- persona_synonym_applied: Receptionist -> Clerk
- persona_synonym_applied: Hospital Admin -> Admin
- uiux_invalid_permission_role for Admin when Hospital Admin is allowed
- endpoint_authz_role_not_allowed for generic alias roles
