# Sprint 3 Cross-Domain Regression

Last updated: 2026-04-14
Status: Pending validation runs

## Objective

Validate finance and ecommerce retrieval quality and build/manifest correctness after Sprint 3 RAG refactor, without hospital contamination.

## Finance Run

- run_id:
- /rag/ready hash at run time:
- node-level manifest hashes:
- retrieval quality summary:
- hospital bleed detected: YES/NO
- fail-open dependency observed: YES/NO

## Ecommerce Run

- run_id:
- /rag/ready hash at run time:
- node-level manifest hashes:
- retrieval quality summary:
- hospital bleed detected: YES/NO
- fail-open dependency observed: YES/NO

## Test Evidence

- test_rag_finance_account_management_coverage.py:
- test_rag_finance_loan_workflow_coverage.py:
- test_rag_ecommerce_checkout_coverage.py:
- test_rag_ecommerce_fulfillment_coverage.py:

## Verdict

- Finance regression-safe: NO/YES
- Ecommerce regression-safe: NO/YES
- Additional corpus/index work needed:
