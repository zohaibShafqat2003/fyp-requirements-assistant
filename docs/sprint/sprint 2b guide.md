# Sprint 2B Guide

Last updated: 2026-04-14

## Sprint 2B - Canonical Role Propagation, Alias Governance, and Downstream Role Integrity

### Status update (2026-04-14)

Narrow LeadDev auth role safety fix completed:

- removed endpoint authz fallback substitution to first allowed role
- blocked unallowed extra-auth role injection for hospital audit endpoints
- removed hardcoded invented audit verify authz defaults when canonical allowed roles are provided
- added focused regression test to prevent Compliance Officer injection and Billing Officer fallback drift

Sprint 2 already fixed the detector/catalog/journey side well:

- hospital domain detection is now strong and stable
- journey specificity improved for admin/compliance/follow-up cases
- finance and ecommerce regression checks passed
- the Sprint 2 test suite passed cleanly

But remaining failures are now canonical role propagation drift after DDA, not raw domain detection:

- Receptionist -> Clerk
- Hospital Admin -> Admin
- UIUX permission-role mismatch
- endpoint authz role mismatch
- validator hard-gates on invalid personas
- GapApply drops invalid stories instead of preventing them upstream

So the correct follow-up sprint is:

Sprint 2B - DDA Canonical Role Propagation and Governance Fix Sprint

This sprint stays inside the Sprint 2 / DDA family, because the failure is still about how DDA canonical role contract survives through the pipeline.

## 1. Sprint Goal

Make DDA canonical role vocabulary remain intact from DDA_Prepare through downstream consumers.

By the end of this sprint:

- roles emitted by DDA stay canonical
- no legacy synonym remap silently changes them
- UIUX permissions use allowed canonical roles
- endpoint authz uses allowed canonical roles
- validator stops seeing Admin / Clerk when canonical hospital roles are Hospital Admin / Receptionist
- GapApply no longer drops stories caused by this alias drift

## 2. What Is Already Solved, And What Is Not

Already solved (do not reopen unless regression appears):

- hospital domain detection
- hospital journey hardening
- finance regression safety
- ecommerce regression safety
- basic DDA trace/rationale evidence
- Sprint 2 DDA fixture/test suite green

Still broken:

- downstream synonym remaps still convert canonical roles:
  - Receptionist -> Clerk
  - Hospital Admin -> Admin
- UIUX emits invalid permission roles using Admin instead of Hospital Admin
- validator flags these as persona_not_in_allowed_roles and triggers hard gate
- GapApply drops affected stories instead of repairing canonical role labels upstream

Remaining bug statement:

DDA is correct, but its role contract is not being preserved.

## 3. Sprint Scope

In scope:

- canonical role preservation
- role alias authority cleanup
- role propagation from DDA to SA/BA/UIUX/LeadDev/Validate/GapApply
- hospital benchmark re-verification
- regression safety for finance and ecommerce

Out of scope:

- RAG redesign
- BA story depth redesign
- UIUX realism redesign
- LeadDev realism redesign
- validator threshold redesign
- composer redesign

## 4. Root Cause Statement

Use this exact root-cause framing in sprint docs:

Sprint 2 primary detector work is complete. The remaining DDA problem is post-DDA canonical role drift caused by legacy synonym normalization and inconsistent allowed-role enforcement across downstream nodes. This causes valid DDA hospital roles to be rewritten into Admin / Clerk, which then breaks UIUX permissions, endpoint authz, validator checks, and GapApply behavior.

## 5. Files Most Likely In Scope

- apps/api/maf/agents/normalize_guard.py
- apps/api/maf/agents/business_analyst.py
- apps/api/maf/agents/uiux_agent.py
- likely LeadDev auth/permission mapping file
- likely GapApply persona normalization file
- possibly apps/api/maf/runner.py for centralized canonical-role enforcement

Starting point:

- ROLE_ALIAS_MAP already exists in normalize_guard.py
- BA persona validation was already added
- UIUX permission validation was already added

So Sprint 2B should start there, not in apps/api/dda/detector.py.

## 6. Complete Step-by-Step Implementation Guide

### Step 1 - Freeze Benchmark And Failing Evidence

Use the same benchmark and env:

- benchmark: apps/api/tests/benchmarks/hospital_management_benchmark_edition.json
- env: apps/api/.env.benchmark

Use fixed hospital run and failing logs as reference set.

Create:

- docs/debug/SPRINT2B_PLAN.md
- docs/debug/SPRINT2B_BAD_BASELINE.md
- docs/debug/SPRINT2B_ROLE_PROPAGATION.md
- docs/debug/SPRINT2B_FIXED_RESULT.md
- docs/debug/SPRINT2B_SCORECARD.md

### Step 2 - Write Exact Failing Baseline

In docs/debug/SPRINT2B_BAD_BASELINE.md, record:

DDA pass:

- domain_id = hospital
- journey selection stable
- agent_kit role set correct from brief

Downstream fail:

- synonym remap applied:
  - Receptionist -> Clerk
  - Hospital Admin -> Admin
- UIUX invalid permission role = Admin while allowed set expects Hospital Admin
- validator 7a_persona_not_in_allowed_roles for Clerk and Admin
- governance hard gate triggered
- GapApply dropped stories with invalid personas

### Step 3 - Define Canonical Role Law

Add this policy to sprint docs:

Canonical role law:

If a role appears in:

- brief.roles
- state.rich_roles
- agent_kit.agents[].role
- allowed_roles

then downstream nodes must preserve that exact canonical spelling unless there is an explicit, reversible, logged alias-resolution rule that maps toward canonical, not away from it.

Allowed direction:

- admin -> Hospital Admin
- front desk -> Receptionist

Disallowed direction:

- Hospital Admin -> Admin
- Receptionist -> Clerk

### Step 4 - Audit ROLE_ALIAS_MAP

Open apps/api/maf/agents/normalize_guard.py.

Refactor alias map to be:

- one-way normalization to canonical
- never canonical -> generic
- domain-aware where needed

Example hospital mapping direction:

- admin -> Hospital Admin
- hospital administrator -> Hospital Admin
- front desk -> Receptionist
- clerk -> Receptionist only if domain is hospital and canonical role exists

Remove mappings like:

- Hospital Admin -> Admin
- Receptionist -> Clerk

Output rule:

Every alias entry must resolve to allowed canonical form.

### Step 5 - Remove Silent Generic Fallbacks

Verify every resolver path and remove hidden fallback behavior such as:

- fallback to generic Admin
- fallback to generic Clerk
- fallback to first matching role
- fallback to ontology default when brief role exists

Acceptance:

If role cannot be resolved:

- keep original
- mark unresolved
- log it
- do not rewrite to generic legacy role

### Step 6 - Add Centralized Canonical Role Resolver

Create/refactor one shared helper, for example:

resolve_persona_to_canonical(role, allowed_roles, domain_id)

Resolver behavior:

- trim/case-normalize
- check exact canonical match
- check alias -> canonical mapping
- if unresolved, return unresolved with reason
- never return role outside allowed_roles unless explicitly permitted for that domain

### Step 7 - Patch Business Analyst

Harden apps/api/maf/agents/business_analyst.py.

Before accepting a story:

- run persona through centralized resolver
- preserve canonical Hospital Admin and Receptionist as-is
- do not rewrite to Admin or Clerk

Add logs:

- story_persona_canonicalized
- story_persona_unresolved
- story_dropped_invalid_persona

Acceptance:

No BA output for hospital benchmark should contain Admin or Clerk if allowed roles include Hospital Admin and Receptionist.

### Step 8 - Patch UIUX Permission Role Handling

Harden apps/api/maf/agents/uiux_agent.py generation path.

When building:

- permissions_required
- role visibility
- role notes

Canonicalize roles before finalizing screen object.

Acceptance:

This log class disappears:

- uiux_invalid_permission_role ... role=Admin ... allowed=[..., Hospital Admin, ...]

### Step 9 - Patch LeadDev Endpoint Auth Role Mapping

Find LeadDev/API auth mapping logic and apply the same canonical resolver.

For endpoint auth/permission rules:

- canonicalize roles before endpoint spec is saved
- reject roles not in allowed_roles after canonicalization

Acceptance:

This log class disappears:

- endpoint_authz_role_not_allowed ... roles=['Admin']

### Step 10 - Patch Validator To Canonicalize Before Failing

At persona validation time:

- read allowed_roles
- canonicalize story persona
- compare against canonical allowed roles
- then fail only when still invalid

Result:

Validator remains strict but stops failing resolvable hospital aliases.

### Step 11 - Patch GapApply To Repair Before Drop

Before dropping story for invalid persona:

- try canonical role repair
- if repaired, keep story and log repair
- drop only if still unresolved

Add patch taxonomy:

- repair_persona_alias
- drop_unresolved_persona

### Step 12 - Add Role Propagation Report

Create docs/debug/SPRINT2B_ROLE_PROPAGATION.md and record for hospital benchmark:

- DDA_Prepare: allowed roles, agent_kit roles
- System_Analyze: context_pack.key_personas
- Business_Analyze: story persona set
- UIUX_Design: permission roles / visibility roles
- LeadDev_Plan: endpoint auth roles
- Validate: invalid persona findings
- Gap_Apply: repaired vs dropped stories

### Step 13 - Add Focused Sprint 2B Tests

Add at least:

- test_dda_role_alias_maps_to_canonical_only.py
- test_hospital_persona_canonical_preservation.py
- test_uiux_permission_roles_use_canonical_allowed_roles.py
- test_leaddev_endpoint_auth_uses_canonical_roles.py
- test_validator_canonicalizes_before_role_failure.py
- test_gap_apply_repairs_alias_before_drop.py
- test_cross_domain_alias_map_does_not_break_finance.py
- test_cross_domain_alias_map_does_not_break_ecommerce.py

Test assertions:

- no canonical hospital role rewritten to generic alias
- aliases normalize toward canonical
- UIUX and LeadDev use canonical allowed roles only
- finance/ecommerce remain safe

### Step 14 - Run Full Hospital Benchmark Again

Using same benchmark/env, these should disappear:

- persona_synonym_applied: 'Receptionist' -> 'Clerk'
- persona_synonym_applied: 'Hospital Admin' -> 'Admin'
- uiux_invalid_permission_role
- endpoint_authz_role_not_allowed
- 7a_persona_not_in_allowed_roles for Admin / Clerk
- gap_apply_story_dropped_not_allowed_persona caused by alias drift

These must remain true:

- hospital detected as hospital
- journey still sensible
- finance/ecommerce regression still pass

### Step 15 - Update Scorecard And Sign Off

In docs/debug/SPRINT2B_SCORECARD.md, score:

- DDA domain correctness
- DDA journey correctness
- canonical role preservation
- BA persona alignment
- UIUX permission alignment
- LeadDev auth alignment
- validator governance quality
- GapApply repair quality
- finance regression safety
- ecommerce regression safety
- determinism
- trace clarity

Sprint 2B complete only if:

- DDA still passes
- downstream canonical roles are preserved
- hospital benchmark no longer produces Admin/Clerk drift
- GapApply stops dropping stories for this issue class
- finance/ecommerce remain correct

## Recommended Implementation Order

Phase A - Evidence and policy:

- freeze benchmark and failing run IDs
- write SPRINT2B_BAD_BASELINE.md
- define canonical role law
- create SPRINT2B_ROLE_PROPAGATION.md

Phase B - Central fix:

- refactor ROLE_ALIAS_MAP
- add centralized canonical role resolver
- remove silent generic fallback

Phase C - Downstream enforcement:

- patch BA
- patch UIUX
- patch LeadDev
- patch Validator
- patch GapApply

Phase D - Lock with tests:

- add Sprint 2B tests
- rerun hospital benchmark
- rerun finance/ecommerce regression
- record fixed result
- sign off

## Final Judgment

Sprint 2 detector work is already done.

Remaining DDA-class bug is:

canonical business roles are detected correctly, but not preserved correctly downstream.
