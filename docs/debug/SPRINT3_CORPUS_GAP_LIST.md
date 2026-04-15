# Sprint 3 Corpus Gap List

Last updated: 2026-04-14
Status: Step 5-7 audit captured

## Purpose

Track missing, weak, duplicate, or low-signal corpus coverage by domain and journey.

## Hospital Gaps

- Journey: clinical-care only (single-journey concentration)
  - Missing evidence areas:
    - explicit journey segmentation for appointment, emergency, admission/discharge, lab, pharmacy, billing
  - Weak/templated chunks:
    - repeated templated titles observed (e.g., "Patient Care Handling to Reduce Errors")
  - Duplicate clusters:
    - exact duplicate content removed during Step 7 rebuild (31 exact duplicates skipped)
  - Required source additions:
    - add explicit journey labels for sub-flows currently collapsed into clinical-care

## Finance Gaps

- Journey: financial-services only (single-journey concentration)
  - Missing evidence areas:
    - stronger separation between account management, loan, payments, compliance flows
  - Weak/templated chunks:
    - repeated title/body templates around "save time / improve security / track spending"
  - Duplicate clusters:
    - exact duplicate content removed during Step 7 rebuild (29 exact duplicates skipped)
  - Required source additions:
    - enrich with non-template, scenario-rich flows per sub-journey

## Ecommerce Gaps

- Journey: better spread than other domains, but low volume in some journeys
  - Missing evidence areas:
    - low counts for inventory, catalog-management, dashboard, payments
  - Weak/templated chunks:
    - minor repeated templates in search and reviews stories
  - Duplicate clusters:
    - duplicate source ID (`US-C3-4484`) detected and filtered in Step 7 rebuild
  - Required source additions:
    - expand inventory/payment/admin operations with richer acceptance criteria

## Quality Signals

- Exact duplicate ratio: 0.069705 (normalized audit baseline)
- Near-duplicate ratio: 0.024015 (normalized audit baseline)
- Low-information chunk count: 0 rows with body < 12 words in current domain JSONL files
- Domain label consistency issues: none in latest build metadata (domain labels match each build domain)
- Persona/role metadata gaps: none detected (missing persona count = 0 across all domain stories)

## Action Queue

1. Create journey-aware probe assertions from Step 4 fixtures into retrieval tests.
2. Increase journey granularity in hospital and finance corpora (avoid single-journey collapse).
3. Add source-level guard to reject duplicate IDs before build (currently filtered at build time).
4. Expand low-volume ecommerce journeys (inventory/payments/admin) to improve coverage balance.
5. Run retrieval sweep and compute redundancy metrics with new Step 4 probe set.
