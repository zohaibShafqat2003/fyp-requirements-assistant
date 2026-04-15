# Sprint 2 DDA Baseline Verification Prompt

Last updated: 2026-04-14
Purpose: Final go/no-go check to confirm Sprint 2 DDA work is complete and stable before moving to next sprint.

## How To Use

Run this prompt against the current codebase and test evidence. Require explicit PASS/FAIL per check.

## Verification Prompt

You are validating Sprint 2 DDA completion in this repository.

Scope strictly to Sprint 2 DDA objectives:
- domain detection correctness (hospital benchmark)
- journey detection quality for hospital briefs
- hospital role vocabulary correctness
- rationale/trace quality
- cross-domain safety for finance and ecommerce

Do not include Sprint 3+ redesign topics.

Follow this sequence exactly.

1. Baseline Context Lock
- Confirm benchmark file: apps/api/tests/benchmarks/hospital_management_benchmark_edition.json
- Confirm env profile: apps/api/.env.benchmark
- Confirm Sprint 2 guide baseline: docs/sprint/sprint 2 guide.md
- Confirm Sprint 2 completion doc: docs/sprint/complete/sprint 2 complete.md

2. Required Test Evidence
- Run and report:
  - pytest tests/sprint2 -q
- If available, also report:
  - pytest tests/test_maf_phase8_rag_provider.py -q
- Return exact pass/fail counts.

3. Hospital DDA Functional Checks
For hospital benchmark and hospital briefs, verify:
- domain_id resolves to hospital
- journey selection is sensible and not generic/noisy
- role set includes expected hospital actors (Patient, Doctor, Nurse, Receptionist/Front Desk, Lab Technician, Pharmacist, Billing/Finance Officer, Hospital Admin)
- ontology enriches but does not silently replace brief roles

4. Cross-Domain Safety Checks
For finance and ecommerce briefs, verify:
- not misclassified as hospital
- rationale/evidence aligns with true domain
- no hospital keyword hardening regression

5. Determinism and Trace Quality
Verify:
- repeated DDA run behavior is stable
- DDA trace/rationale includes why-domain and key evidence terms
- debug read path usable for DDA_Prepare state/diff where applicable

6. Sprint 2 Acceptance Gate
Evaluate PASS only if all are true:
- Hospital domain correctness: PASS
- Hospital journey correctness: PASS
- Hospital role correctness: PASS
- Cross-domain finance safety: PASS
- Cross-domain ecommerce safety: PASS
- Determinism: PASS
- Trace clarity: PASS

7. Output Format
Return in this exact structure:
- Sprint 2 Completion Verdict: PASS or FAIL
- Findings (ordered by severity)
- Evidence (tests/run IDs/files)
- Open Risks
- Recommendation: “Move to next sprint” or “Do not move”

## Expected Result For Move-Forward

If all checks are green, final line must be:
Move to next sprint: APPROVED
