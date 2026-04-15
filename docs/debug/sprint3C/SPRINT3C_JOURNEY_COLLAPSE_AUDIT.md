# Sprint 3C Journey Collapse Audit

## Purpose
Document over-mapping into `opd_consultation` and recover journey precision.

## Precision Audit Table (Phase A)
| Story ID | Raw Journey | Normalized Journey | Expected Journey | Evidence Keywords | Notes |
|---|---|---|---|---|---|
| US-C2-2660 | clinical-care | opd_consultation | approvals_compliance (candidate) | record viewing, reduce errors, access control context | Title preserved but journey still over-caught by OPD |
| US-C2-3270 | clinical-care | opd_consultation | approvals_compliance | RBAC, role-based access, access logs | Strong compliance story incorrectly mapped to OPD |
| US-C2-2352 | clinical-care | opd_consultation | approvals_compliance (candidate) | secure record access, role-based, access | Security/records flow not consultation-centric |
| US-C2-2414 | clinical-care | opd_consultation | diagnostics_lab | lab, report generation | Lab story should map to diagnostics_lab |
| US-C2-2419 | clinical-care | opd_consultation | pharmacy_dispense (candidate) | medication, prescribing safeguards | Medication safety flow is not OPD consultation |
| US-C2-2342 | clinical-care | opd_consultation | grievance_support or approvals_compliance (candidate) | safety, risk reduction | Generic safety story should not default to OPD |
| US-C2-2343 | clinical-care | opd_consultation | approvals_compliance (candidate) | information processing, consistency, safety | Administrative safety/compliance signal |
| US-C2-2443 | clinical-care | opd_consultation | approvals_compliance (candidate) | update patient information accurately | Data integrity/update flow over-caught by OPD |
| US-C2-2444 | clinical-care | opd_consultation | opd_consultation | schedule appointments | Correct OPD mapping example |
| US-C2-2350 | clinical-care | opd_consultation | opd_consultation | schedule appointments | Correct OPD mapping example |

## Collapse Pattern Findings
- Pattern 1: clinical-care default plus weak OPD guard causes broad over-catch into `opd_consultation`.
- Pattern 2: compliance/security/record-access stories are absorbed by OPD despite non-consultation evidence.
- Pattern 3: diagnostics/pharmacy signals in body text are not given enough precedence before OPD fallback.
- Pattern 4: OPD mapping works for explicit appointment stories, but currently catches many non-appointment stories too.

## Planned Hospital Journey Precedence
1. approvals_compliance
2. diagnostics_lab
3. pharmacy_dispense
4. billing_insurance
5. bed_ward_transfer
6. followup_referral
7. emergency_intake
8. inpatient_admission_discharge
9. grievance_support
10. opd_consultation

## Mapping Guardrails
- Do not let generic tokens (`patient`, `care`, `record`) force OPD.
- Require stronger consultation/outpatient signals before OPD assignment.
- Prefer specific journey cues from process flow + AC + tags.
