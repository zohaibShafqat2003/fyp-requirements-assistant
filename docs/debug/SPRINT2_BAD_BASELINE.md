# Sprint 2 Bad Baseline

Last updated: 2026-04-14
Status: Captured before Sprint 2 code changes

## Baseline Context

Before hardening detector/catalog/journeys, a pre-fix DDA sweep over the 10 hospital stress briefs was run.

## Pre-Fix Observations

Hospital domain detection:
- All hospital stress briefs mapped to domain_id=hospital.

Journey quality issues observed:
- hospital_admin_erp.json mapped to journey=pharmacy.
- hospital_compliance.json mapped to journey=opd.
- hospital_discharge_followup.json mapped to journey=pharmacy.

Interpretation:
- Domain classification was stable.
- Journey specificity for compliance/admin/follow-up intents was weak and over-reused generic journeys.

Cross-domain pre-fix risk:
- Finance was not represented in domain_catalog.yaml scoring catalog.
- This risked weak/no-keyword fallback behavior outside hint-driven routing.

## Baseline Debug Targets

The following endpoint evidence was selected for comparison:
- GET /maf/debug/state/{run_id}/DDA_Prepare
- GET /maf/debug/diff/{run_id}/DDA_Prepare
- GET /maf/debug/state/{run_id}/System_Analyze

Reference baseline run before Sprint 2 signoff comparison:
- run_id: 416219ea-385e-4f27-9963-62aa7caf2af4
