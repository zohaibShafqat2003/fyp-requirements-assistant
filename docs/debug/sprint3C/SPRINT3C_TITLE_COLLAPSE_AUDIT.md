# Sprint 3C Title Collapse Audit

## Purpose
Track where specific source titles are rewritten/collapsed into generic repeated families.

## Audit Table (Phase A Sample)
| Story ID | Raw Title | Normalized Title | Rewritten? | Should Rewrite? | Notes |
|---|---|---|---|---|---|
| US-C2-2342 | Clinical Safety Logic & Guardrails | Schedule outpatient consultation | Yes | No | Safety intent collapsed into consultation family |
| US-C2-2343 | Automated Medical Information Processing | Schedule outpatient consultation | Yes | No | Information-processing intent lost |
| US-C2-2350 | Concurrency-Validated Appointment Scheduling | Validate appointment for opd consultation | Yes | Yes (guarded) | Rewrite acceptable due explicit appointment signal |
| US-C2-2352 | Role-Based Secure Record Access | Schedule outpatient consultation | Yes | No | Record-access/compliance story should not become consultation template |
| US-C2-2354 | Patient-Led Data Correction Requests | Schedule outpatient consultation | Yes | No | Data correction request intent collapsed |
| US-C2-2414 | Automated Lab Report Generation | Schedule outpatient consultation | Yes | No | Lab/report intent collapsed into consultation family |
| US-C2-2419 | Medication Prescribing Safeguards | Schedule outpatient consultation | Yes | No | Medication safety intent collapsed |
| US-C2-2660 | Medical Record Viewing to Reduce Errors | Medical Record Viewing to Reduce Errors | No | No | Specific source title correctly preserved |
| US-C2-3270 | Role-Based Access Control (RBAC) for Records | Role-Based Access Control (RBAC) for Records | No | No | Specific title preserved; journey still collapsed (separate issue) |
| US-C2-2564 | Patient Care Handling for Safety | Schedule outpatient consultation | Yes | Yes (only with strong OPD evidence) | Generic template title currently over-rewritten |

## Sample Family Distribution (30 hospital OPD rows)
- `schedule outpatient consultation`: 24
- `record patient record for opd consultation`: 3
- `validate appointment for opd consultation`: 1
- `schedule appointment for opd consultation`: 1
- `automated lab result analysis & reporting`: 1

## Raw vs Normalized Snippet Evidence
- `US-C2-2352`
	- Raw body: "As a user, I want to access records efficiently..."
	- Normalized story: unchanged body text
	- Normalized title: `Schedule outpatient consultation`
- `US-C2-2414`
	- Raw body: "...generate lab reports..."
	- Normalized story: unchanged body text
	- Normalized title: `Schedule outpatient consultation`
- `US-C2-2419`
	- Raw body: "...prescribe medication..."
	- Normalized story: unchanged body text
	- Normalized title: `Schedule outpatient consultation`

These examples confirm title rewrite (not source body change) is a major collapse driver.

## Rewrite Guardrail Rules
- Rewrite only if title is clearly generic and low-specificity.
- Preserve titles that already identify concrete business object/action.
- Keep both `original_title` and rewritten `title` for traceability.

## Families to Monitor
- `schedule outpatient consultation`
- `record patient record for opd consultation`
- other high-frequency templates discovered in baseline sample
