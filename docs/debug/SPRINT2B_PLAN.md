# SPRINT2B_PLAN

Last updated: 2026-04-14
Status: In implementation

## Step 0 - Sprint2B Intent Lock

Primary defect class:
- DDA produces correct hospital canonical roles, but downstream stages drift to generic aliases (`Hospital Admin -> Admin`, `Receptionist -> Clerk`).

Primary objective:
- Preserve canonical role labels end-to-end across both deterministic MAF path and AF-active path.

## Step 1 - Benchmark and Environment Freeze

Benchmark:
- apps/api/tests/benchmarks/hospital_management_benchmark_edition.json

Environment:
- apps/api/.env.benchmark

Reference baseline:
- docs/debug/SPRINT2B_BAD_BASELINE.md

## Step 2 - Canonical Role Law (Must Precede Code Changes)

Authoritative policy:
- If a role exists in brief roles, rich roles, agent kit roles, or allowed roles, downstream stages must preserve that canonical label.

Allowed alias direction:
- `admin -> Hospital Admin` (hospital context)
- `front desk -> Receptionist` (hospital context)

Disallowed alias direction:
- `Hospital Admin -> Admin`
- `Receptionist -> Clerk`

Unresolved behavior:
- Keep original role string.
- Mark unresolved with reason.
- Never silently rewrite to legacy generic role.

## Step 3 - Core Enforcement Sequence

1. normalize_guard
- one-way alias map to canonical role labels
- centralized resolver (`resolve_persona_to_canonical`)

2. business_analyst
- canonicalize story persona before accept/drop

3. uiux_agent
- canonicalize screen/ui-contract permission roles

4. leaddev_agent
- canonicalize endpoint auth roles

5. validator + cross_checks
- canonicalize before role governance failure

6. runner GapApply path
- repair alias before drop in AF-active path

## Step 4 - AF Parity Requirement

Scope includes AF wrappers and AF-active runtime behavior:
- apps/api/af/agents/business_analyst.py
- apps/api/af/agents/uiux_agent.py
- apps/api/af/agents/leaddev_agent.py
- apps/api/af/agents/gap_agent.py

Requirement:
- AF prompt constraints are not sufficient alone.
- AF outputs must be canonicalized in post-processing so role governance does not depend only on model compliance.

## Step 5 - Verification Sequence

1. Focused Sprint2B tests
- canonical alias direction only
- BA/UIUX/LeadDev/Validator/GapApply role checks
- cross-domain regression checks

2. Hospital benchmark rerun
- no Admin/Clerk drift where allowed roles include Hospital Admin/Receptionist

3. Cross-domain rerun
- finance and ecommerce remain safe

## Step 6 - Closeout Artifacts

- docs/debug/SPRINT2B_BAD_BASELINE.md
- docs/debug/SPRINT2B_ROLE_PROPAGATION.md
- docs/debug/SPRINT2B_FIXED_RESULT.md
- docs/debug/SPRINT2B_SCORECARD.md
