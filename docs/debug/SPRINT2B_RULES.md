# SPRINT2B_RULES

Last updated: 2026-04-14
Status: Authoritative policy

## Rule 1 - Canonical Role Preservation

If a role exists in any authoritative source:
- brief roles
- rich roles
- agent kit roles
- allowed roles

Downstream stages must preserve the canonical label.

## Rule 2 - One-Way Alias Direction

Aliases may only map toward canonical labels.

Allowed examples:
- admin -> Hospital Admin
- front desk -> Receptionist
- clerk -> Receptionist (hospital context, when Receptionist is in allowed roles)

Forbidden examples:
- Hospital Admin -> Admin
- Receptionist -> Clerk

## Rule 3 - Canonicalization Before Governance

Before any role-based failure decision:
- canonicalize role using centralized resolver
- compare against canonical allowed role set
- fail only when still unresolved or not allowed

## Rule 4 - Unresolved Role Handling

When role cannot be resolved safely:
- preserve original role string
- attach unresolved reason in logs
- do not silently rewrite to legacy generic label

## Rule 5 - AF Parity Requirement

AF-active output must be canonicalized in code post-processing.
Prompt-only controls are insufficient.

Required AF parity scope:
- AF BA persona handling
- AF UIUX permission roles
- AF LeadDev endpoint auth roles
- AF Gap patch persona handling

## Rule 6 - Cross-Domain Safety

Hospital alias hardening must not break finance/ecommerce runs.
Cross-domain tests are mandatory for sign-off.
