# Sprint 2 Fixed Result

Last updated: 2026-04-14
Status: Completed

## Post-Fix Main Run

Canonical hospital benchmark run:
- benchmark file: apps/api/tests/benchmarks/hospital_management_benchmark_edition.json
- run_id: 28027d47-7557-47a6-b843-b66f24663154
- session_id: 55bc6fa4-c3ed-4608-b1ce-b91580bbb230
- checkpoints: last_node=Compose (count=13)
- download status: completed

## Endpoint Evidence

Collected and saved in:
- docs/debug/SPRINT2_MAIN_RUN_DEBUG.generated.json

Endpoint outcomes:
- GET /maf/debug/state/{run_id}/DDA_Prepare -> ok=true
- GET /maf/debug/diff/{run_id}/DDA_Prepare -> ok=true
- GET /maf/debug/state/{run_id}/System_Analyze -> ok=true
- GET /maf/debug/rag/{run_id}/DDA_Prepare -> ok=true

Key DDA outputs in run state:
- domain_id: hospital
- journey: ipd (for canonical benchmark brief)
- ontology_ref: hospital-v1
- role set preserved from benchmark roles including Receptionist, Nurse, Lab Technician, Pharmacist, Billing Officer, Hospital Admin.

## Post-Fix Hospital Stress Sweep

Evidence file:
- docs/debug/SPRINT2_HOSPITAL_DDA_SWEEP.generated.json

Notable improvements vs baseline:
- hospital_admin_erp.json -> hospital_admin_erp (improved from pharmacy)
- hospital_compliance.json -> approvals_compliance (improved from opd)
- hospital_discharge_followup.json -> followup_referral (improved from pharmacy)

## Test Validation

Command:
- pytest tests/sprint2 -q

Result:
- 12 passed
- 0 failed

## Overall Outcome

Sprint 2 objectives achieved:
- Hospital-first DDA behavior hardened.
- Journey specificity improved for compliance/admin/follow-up intents.
- Cross-domain safety preserved for finance/ecommerce.
- Deterministic, endpoint-backed evidence saved.
