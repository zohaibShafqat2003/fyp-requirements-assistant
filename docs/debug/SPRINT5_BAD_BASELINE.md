# Sprint 5 Bad Baseline

Last updated: 2026-04-22

## Baseline Identity

- run_id: 9426ac8d-160b-438f-9983-827e105388bc
- branch: complete-till-sprint-3
- benchmark target: apps/api/tests/benchmarks/hospital_management_benchmark_edition.json
- env profile: apps/api/.env.benchmark

## Captured Evidence Files

- docs/debug/SPRINT5_BASELINE_BUSINESS_ANALYZE_STATE_9426ac8d.generated.json
- docs/debug/SPRINT5_BASELINE_BUSINESS_ANALYZE_DIFF_9426ac8d.generated.json
- docs/debug/SPRINT5_BASELINE_BUSINESS_ANALYZE_RAG_9426ac8d.generated.json
- docs/debug/SPRINT5_BASELINE_SYSTEM_ANALYZE_STATE_9426ac8d.generated.json
- docs/debug/SPRINT5_BASELINE_UIUX_DESIGN_STATE_9426ac8d.generated.json
- docs/debug/SPRINT5_BASELINE_LEADDEV_PLAN_STATE_9426ac8d.generated.json

## Debug Endpoint Sources Used

- GET /maf/debug/state/{run_id}/Business_Analyze
- GET /maf/debug/diff/{run_id}/Business_Analyze
- GET /maf/debug/rag/{run_id}/Business_Analyze
- GET /maf/debug/state/{run_id}/System_Analyze
- GET /maf/debug/state/{run_id}/UIUX_Design
- GET /maf/debug/state/{run_id}/LeadDev_Plan

All above endpoints returned HTTP 200 for the baseline run.

## Business_Analyze Snapshot Summary

From docs/debug/SPRINT5_BASELINE_BUSINESS_ANALYZE_STATE_9426ac8d.generated.json:

- stories_count: 20
- unique_personas (8):
  - Patient
  - Receptionist
  - Hospital Admin
  - Doctor
  - Lab Technician
  - Nurse
  - Pharmacist
  - Billing Officer
- unique_journeys (10):
  - appointment_management
  - audit_and_compliance
  - clinical_recording
  - lab_management
  - patient_monitoring
  - patient_onboarding
  - prescription_management
  - record_management
  - reporting_analytics
  - transaction_processing

Counts by persona:
- Doctor: 5
- Patient: 3
- Hospital Admin: 3
- Nurse: 3
- Lab Technician: 2
- Billing Officer: 2
- Receptionist: 1
- Pharmacist: 1

10 sample story titles:
- Patient Appointment Cancellation
- Patient Appointment Scheduling
- Receptionist Patient Check-in
- Hospital Admin Audit Log Review
- Hospital Admin User Management
- Doctor Clinical Note Entry
- Doctor Diagnosis Recording
- Doctor Order Lab Test
- Lab Technician Lab Result Reporting
- Lab Technician Sample Processing

Sample AC quality snapshot (5 sampled stories):
- AC lines are mostly measurable (validation/rbac/state-change/error wording present).
- ACs are generally bounded to 3 per story and operationally specific.

## Diff and RAG Summary

From docs/debug/SPRINT5_BASELINE_BUSINESS_ANALYZE_DIFF_9426ac8d.generated.json:
- previous node: System_Analyze
- changed fields at Business_Analyze: rag_hits, stories

From docs/debug/SPRINT5_BASELINE_BUSINESS_ANALYZE_RAG_9426ac8d.generated.json:
- hits_count: 12
- hit_ids top set:
  - US-C2-3127
  - US-C2-3063
  - US-C2-3388
  - US-C2-3391
  - US-C2-3054
  - US-C2-2650
  - US-C2-3075
  - US-C2-3376

## Baseline Weaknesses (Step 2 Findings)

- Persona balance skew: Doctor has highest concentration (5/20), while some canonical roles have minimal coverage.
- Journey spread is complete, but depth distribution per journey/persona pairing needs planned balancing.
- Some story clusters still trend toward common operational patterns and may underrepresent admin/compliance edge scenarios.
- Need stronger explicit trace from RAG evidence to objective/AC refinement quality in final stories.
