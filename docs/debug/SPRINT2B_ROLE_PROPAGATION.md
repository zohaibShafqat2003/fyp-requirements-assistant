# SPRINT2B_ROLE_PROPAGATION

Last updated: 2026-04-14
Status: Enforcement map

## Canonical Role Law

If a role appears in:
- brief roles
- rich roles
- agent_kit roles
- allowed_roles

Then downstream must preserve that canonical role label.

Allowed direction:
- admin -> Hospital Admin (hospital context)
- front desk -> Receptionist (hospital context)
- clerk -> Receptionist (hospital context when Receptionist exists in allowed roles)

Disallowed direction:
- Hospital Admin -> Admin
- Receptionist -> Clerk

## Stage-by-Stage Enforcement

1. Normalization authority
- maf.agents.normalize_guard.resolve_persona_to_canonical
- one-way alias to canonical role, reason-tagged outcomes

2. BA stage
- canonicalize story persona before accept/drop
- log canonicalized/unresolved decisions

3. UIUX stage
- canonicalize screens[].permissions_required
- canonicalize ui_contracts[].permissions_required

4. LeadDev stage
- canonicalize api_endpoints[].authz

5. Validator/governance stage
- canonicalize before persona/role violation checks

6. GapApply stage
- repair persona alias before drop

## AF Parity

AF-active path must apply the same canonicalization controls in post-processing:
- af/agents/uiux_agent.py
- af/agents/leaddev_agent.py
- af/agents/gap_agent.py

Prompt constraints are supplemental only; canonical governance must be code-enforced.

## Verification Hooks

Expected logs/events:
- story_persona_canonicalized
- uiux_permission_role_canonicalized
- leaddev_endpoint_authz_role_canonicalized
- repair_persona_alias

Expected unresolved behavior:
- unresolved role preserved as original string
- reason retained in logs
- no silent generic rewrite
