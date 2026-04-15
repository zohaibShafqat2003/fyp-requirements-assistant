# Sprint 2 Cross-Domain Regression

Last updated: 2026-04-14
Status: Passed

## Scope

Cross-domain safety validation after hospital-focused DDA hardening.

Checked domains:
- finance
- ecommerce

Evidence file:
- docs/debug/SPRINT2_CROSS_DOMAIN.generated.json

## Runs

Finance brief:
- file: apps/api/tests/sprint2/cross_domain_briefs/finance_loan_platform.json
- run_id: 20b29bd5-b4d5-44fe-89f1-9cdb59ee3f80
- detected domain_id: finance
- detected domain label: Finance Platform
- journey: lending
- confidence: 0.9

Ecommerce brief:
- file: apps/api/tests/sprint2/cross_domain_briefs/ecommerce_checkout.json
- run_id: 3f89ac63-01e2-4f2e-9a75-e3f7a573241e
- detected domain_id: ecommerce
- detected domain label: E-commerce Platform
- journey: checkout
- confidence: 0.9

## Verdict

- finance not misclassified as hospital: PASS
- ecommerce not misclassified as hospital: PASS
- hospital keyword hardening swallowing other domains: NOT observed
