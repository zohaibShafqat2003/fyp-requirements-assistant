# SPRINT2B_BAD_BASELINE

Last updated: 2026-04-14
Status: Baseline locked

## Step 1 - Pre-Fix Signal

DDA remains correct:
- domain_id = hospital
- journey detection remains stable
- agent kit includes hospital business role set

## Step 2 - Downstream Drift Pattern

Observed drift classes:
- Receptionist rewritten to Clerk
- Hospital Admin rewritten to Admin

Observed impact:
- UIUX permission lists include non-canonical role strings
- LeadDev endpoint auth lists include non-canonical role strings
- Validator emits persona_not_in_allowed_roles for resolvable aliases
- GapApply drops stories affected by alias drift instead of repair-first behavior

## Step 3 - Failure Mechanics

The issue is not in DDA detection quality.

The issue is post-DDA canonical contract breakage:
- alias handling was not consistently one-way to canonical
- some downstream checks compared raw/generic role strings before canonicalization
- AF path relied heavily on prompt compliance without strict post-parse canonical clamp

## Step 4 - Required Remediation

Before passing Sprint2B gate:
- one-way canonical alias governance must be enforced centrally
- every downstream stage must canonicalize roles before acceptance/failure
- AF-active output path must be canonicalized in code, not prompt-only
