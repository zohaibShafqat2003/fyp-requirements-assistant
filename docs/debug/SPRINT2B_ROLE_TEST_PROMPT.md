# Sprint 2B Role Verification Prompt

Last updated: 2026-04-14
Purpose: Verify canonical role propagation end-to-end and detect role drift regressions.

## Use This Prompt Exactly

You are validating Sprint 2B role governance in this repository.

Scope:
- Canonical role propagation from DDA_Prepare through downstream stages.
- Detection of disallowed canonical-to-generic role drift.
- Confirmation that AF-active and deterministic paths remain aligned on role outputs.

Do not include Sprint 3+ redesign topics.

## Required Inputs

- run_id
- session_id
- base_url

## Verification Sequence

1. Load stage states where available:
- /maf/debug/state/{run_id}/DDA_Prepare
- /maf/debug/state/{run_id}/System_Analyze
- /maf/debug/state/{run_id}/Business_Analyze
- /maf/debug/state/{run_id}/UIUX_Design
- /maf/debug/state/{run_id}/LeadDev_Plan
- /maf/debug/state/{run_id}/Validate
- /maf/debug/state/{run_id}/Gap_Apply

2. Extract authoritative allowed roles from DDA state using these fallbacks:
- domain_pack.personas
- rich_roles
- agent_kit.agents[].role

3. Extract downstream role usage:
- System_Analyze: context_pack.key_personas
- Business_Analyze: story personas
- UIUX_Design: screens[].permissions_required + ui_contracts[].permissions_required
- LeadDev_Plan: api_endpoints[].authz

4. Apply canonical role law:
- If Hospital Admin is in allowed roles, Admin must not appear downstream.
- If Receptionist is in allowed roles, Clerk must not appear downstream.
- Alias direction allowed only toward canonical labels.

5. Report unresolved roles distinctly:
- Keep unresolved role strings
- Mark with reason
- Do not silently remap to generic legacy labels

## Pass/Fail Rules

PASS only if all hold:
- No Hospital Admin -> Admin drift in downstream stages
- No Receptionist -> Clerk drift in downstream stages
- UIUX permission roles are canonical or allowed
- LeadDev endpoint auth roles are canonical or allowed
- BA story personas are canonical or allowed

FAIL if any drift/violation is found.

## Required Output Format

- Role Verification Verdict: PASS or FAIL
- Stage Findings (DDA, SA, BA, UIUX, LeadDev, Validate, Gap)
- Violations (with exact stage and role)
- Evidence (run_id, session_id, file/endpoints used)
- Recommendation: approve next sprint or block
