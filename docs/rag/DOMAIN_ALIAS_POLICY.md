# Domain And Alias Policy (Phase 0)

Date: 2026-03-19
Status: Approved for implementation in RAG runtime

## Canonical Domains
- hospital
- finance
- ecommerce

## Allowed Alias Mappings
- healthcare -> hospital
- e-commerce -> ecommerce

## Disallowed Behavior
- Do not map finance to hospital.
- Do not map ecommerce to hospital.
- Do not map generic or unknown domains to hospital.
- Do not use implicit fallback routing across domains.

## Runtime Enforcement Rules
1. Normalize input domain by lowercasing and trimming.
2. Apply only explicit alias mappings listed above.
3. Validate that resolved domain is in canonical domain set.
4. Reject unsupported domains with a clear error.
5. Reject canonical domains that do not have an available loaded index/glossary.

## Rationale
- Prevent cross-domain evidence leakage.
- Make missing domain indexes visible during rollout.
- Preserve deterministic behavior for run replay and debugging.
