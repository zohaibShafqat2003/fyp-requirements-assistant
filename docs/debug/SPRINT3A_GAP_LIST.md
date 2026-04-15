# Sprint 3A Gap List (From Phase 1 Audit)

Last updated: 2026-04-15

## Hospital Gaps

- Journey collapse: all rows mapped to `clinical-care` (no journey differentiation).
- Persona taxonomy drift: includes broad labels (`Medical Staff`, `Healthcare Provider`, `Caregiver`) requiring canonicalization.
- Title repetition is severe (370 duplicate-title rows, 102 duplicate groups).
- High generic-title pressure (26.14% by heuristic), reducing retrieval specificity.

## Finance Gaps

- Journey collapse: all rows mapped to `financial-services`.
- Persona taxonomy drift: includes broad/ambiguous labels (`Account Holder`, `Bank Customer`, `Investor`) requiring canonical mapping.
- Strong duplicate-title pressure (266 duplicate-title rows, 42 duplicate groups).
- Repetitive title templates (`<action> to <generic objective>`) likely inflate retrieval overlap.

## Ecommerce Gaps

- Better than other domains on duplication, but journey labels are mixed and non-canonical (`shopping`, `orders`, `search`, `management`, `reviews`).
- Persona vocabulary should still be aligned to canonical ecommerce roles.
- Some titles remain broad and could benefit from action-object-context sharpening.

## Cross-Domain Gaps

- Raw schema is complete but semantically under-structured for retrieval.
- `module` and `category` fields are absent in current rows; keyword/capability metadata needs deterministic derivation.
- Duplicate reduction policy needs to run before build with stable keys and tie-breakers.
- Journey/persona recovery must be deterministic and domain-aware.

## Priority Order

1. Canonical journey inference and mapping (hospital/finance first).
2. Canonical persona mapping with role alias tables.
3. Generic/repetitive title rewrite rules with deterministic triggers.
4. Duplicate key policy and best-candidate retention.
5. Build-time gates enforcing metadata quality thresholds.
