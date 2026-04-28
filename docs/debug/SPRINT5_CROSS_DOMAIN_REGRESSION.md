# Sprint 5 Cross-Domain Regression

Last updated: 2026-04-22

## Scope

Step 18 verification for:
- finance
- ecommerce

Validation goals:
- no hospital persona bleed
- no hospital journey bleed
- canonical persona/journey governance holds per domain
- story quality contract remains stable outside hospital

## Automated Test Evidence

Command:
- `.venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5 -q`

Result:
- 13 passed

Relevant tests:
- `apps/api/tests/sprint5/test_business_analyst_finance_regression.py`
- `apps/api/tests/sprint5/test_business_analyst_ecommerce_regression.py`
- `apps/api/tests/sprint5/test_business_analyst_determinism.py`

## Finance Summary

- stories_count: 16
- personas_within_canonical: true
- journeys_within_canonical: true
- hospital_persona_bleed: []
- hospital_word_present: false

Counts by persona:
- Admin: 12
- Auditor: 1
- Customer: 1
- Manager: 1
- Teller: 1

Counts by journey:
- account_management: 2
- audit_and_compliance: 2
- identity_and_access_management: 2
- loan_management: 2
- record_management: 2
- reporting_analytics: 2
- transaction_management: 2
- transaction_processing: 2

Sample titles:
- Auditor Review Account Management
- Teller Manage Account Management
- Admin Approve Compliance Exception
- Admin Review Audit Log
- Admin Manage Identity And Access Management
- Admin Review Identity And Access Management
- Customer Manage Loan Management
- Manager Review Loan Management

## Ecommerce Summary

- stories_count: 16
- personas_within_canonical: true
- journeys_within_canonical: true
- hospital_persona_bleed: []
- hospital_word_present: false

Counts by persona:
- Admin: 5
- Customer: 4
- Seller: 4
- Support: 3

Counts by journey:
- audit_and_compliance: 2
- browsing: 2
- catalog_management: 2
- checkout: 2
- customer_support: 2
- order_management: 2
- postpurchase: 2
- transaction_processing: 2

Sample titles:
- Admin Approve Compliance Exception
- Admin Review Audit Log
- Customer Manage Browsing
- Customer Review Browsing
- Seller Manage Catalog Management
- Support Review Catalog Management
- Customer Manage Checkout
- Customer Review Checkout

## Conclusion

Step 18 passes: finance and ecommerce remain governance-safe and domain-specific after Sprint 5 BA refinements.
