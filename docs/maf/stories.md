# User Stories


## Journey: advanced_triage_and_trauma_flow

### Anesthesiologist Mass Casualty Intake
**Persona:** Anesthesiologist
**Journey:** advanced_triage_and_trauma_flow
**Tags:** persona_coverage, hospital

**Objective:** Ensure Anesthesiologist has explicit coverage for mass casualty intake.

**Story:**
As a Anesthesiologist, I want to complete mass casualty intake, so that my responsibility is represented with traceable accountability.

**Flow:**
1. Anesthesiologist opens the relevant Advanced Triage and Trauma Flow work queue.
2. Anesthesiologist reviews the required record, validation status, and audit context.
3. Anesthesiologist completes the action and the system records timestamped traceability.

**Acceptance Criteria:**
- Given Anesthesiologist has permission, when mass casualty intake is opened, then only authorized records are visible.
- Given the action is submitted, when validation passes, then the system saves actor ID, timestamp, and correlation ID.
- Given required data is missing, when submission is attempted, then the system blocks completion and shows validation errors.

### Triage Specialist Re Assesses Condition
**Persona:** Triage Specialist
**Journey:** advanced_triage_and_trauma_flow
**Tags:** acuity update, patient monitoring, re-assessment, Triage Specialist
**Linked NFRs:** NFR-AUD-001, NFR-CONF-001, NFR-PERF-001, NFR-RBAC-001, NFR-RETAIN-001

**Objective:** Continuously monitor patient status to adapt care plans based on evolving clinical needs.

**Story:**
As a Triage Specialist, I want to re-assess a patient's condition during their wait, so that their acuity can be updated if it changes.

**Flow:**
1. Perform scheduled or prompted patient re-assessment.
2. Update patient vital signs and current condition.
3. Adjust acuity level and care pathway if necessary.

**Acceptance Criteria:**
- Re-assessment data validated against expected ranges before saving, with error messages.
- Triage Specialist record status reflects updated acuity and timestamp upon re-assessment.
- Audit log entry created for re-assessment with user ID, patient ID, and UTC timestamp.

### Triage Specialist Real-Time Acuity Dashboard
**Persona:** Triage Specialist
**Journey:** advanced_triage_and_trauma_flow
**Tags:** Triage Specialist, Advanced Triage and Trauma Flow, real-time acuity dashboard, hospital
**Linked NFRs:** NFR-AUD-001, NFR-RBAC-001

**Objective:** Enable Triage Specialist to complete real-time acuity dashboard within Advanced Triage and Trauma Flow using validation, role-based access, and integration traceability.

**Story:**
As a Triage Specialist, I want to perform real-time acuity dashboard, so that Advanced Triage and Trauma Flow is completed accurately with audit traceability.

**Flow:**
1. Triage Specialist opens the Advanced Triage and Trauma Flow workspace.
2. Triage Specialist reviews the required record, status, and integration response.
3. Triage Specialist completes real-time acuity dashboard and the system records actor ID, timestamp, and correlation ID.

**Acceptance Criteria:**
- Given Triage Specialist has permission, when real-time acuity dashboard is opened, then only authorized records are visible.
- Given real-time acuity dashboard requires external verification, when the action is submitted, then the system records the integration request and response status.
- Given required information is missing, when Triage Specialist submits the action, then the system blocks completion and shows validation errors.

### Triage Specialist Trauma Bay Assignment
**Persona:** Triage Specialist
**Journey:** advanced_triage_and_trauma_flow
**Tags:** Triage Specialist, Advanced Triage and Trauma Flow, trauma bay assignment, hospital
**Linked NFRs:** NFR-AUD-001, NFR-RBAC-001

**Objective:** Enable Triage Specialist to complete trauma bay assignment within Advanced Triage and Trauma Flow using validation, role-based access, and integration traceability.

**Story:**
As a Triage Specialist, I want to perform trauma bay assignment, so that Advanced Triage and Trauma Flow is completed accurately with audit traceability.

**Flow:**
1. Triage Specialist opens the Advanced Triage and Trauma Flow workspace.
2. Triage Specialist reviews the required record, status, and integration response.
3. Triage Specialist completes trauma bay assignment and the system records actor ID, timestamp, and correlation ID.

**Acceptance Criteria:**
- Given Triage Specialist has permission, when trauma bay assignment is opened, then only authorized records are visible.
- Given trauma bay assignment requires external verification, when the action is submitted, then the system records the integration request and response status.
- Given required information is missing, when Triage Specialist submits the action, then the system blocks completion and shows validation errors.

### Triage Specialist Trauma Bay Assignment
**Persona:** Triage Specialist
**Journey:** advanced_triage_and_trauma_flow
**Tags:** bay assignment, emergency, trauma, Triage Specialist
**Linked NFRs:** NFR-AUD-001, NFR-CONF-001, NFR-RBAC-001, NFR-RETAIN-001

**Objective:** Expedite placement of critical patients in equipped trauma bays for rapid medical intervention.

**Story:**
As a Triage Specialist, I want to assign a critically injured patient to an available trauma bay, so that immediate life-saving interventions can begin.

**Flow:**
1. Identify patient requires trauma bay.
2. Locate and assign an available trauma bay.
3. Notify trauma team of patient arrival and bay assignment.

**Acceptance Criteria:**
- Trauma bay assignment blocked if no bays are available, with user notification.
- Assigned trauma bay status changes to 'Occupied' with timestamp and patient ID.
- Audit log entry created for bay assignment with user ID, patient ID, and UTC timestamp.

### Triage Specialist Updates Information For Improved Care
**Persona:** Triage Specialist
**Journey:** advanced_triage_and_trauma_flow
**Tags:** care improvement, information accuracy, patient update, Triage Specialist
**Linked NFRs:** NFR-AUD-001, NFR-CONF-001, NFR-RBAC-001, NFR-RETAIN-001

**Objective:** Provide accurate and current information to facilitate better clinical decision-making and care delivery.

**Story:**
As a Triage Specialist, I want to execute mass casualty intake workflow steps, so that mass casualty intake is completed accurately within Patient Onboarding and Registration with full audit traceability.

**Flow:**
1. Access the patient portal.
2. Modify relevant personal or health details.
3. Submit updated information for the care team.

**Acceptance Criteria:**
- Submitted patient information validated against required fields before processing.
- Triage Specialist record timestamp updated to reflect latest information submission.
- Audit log entry created for information submission with patient ID and UTC timestamp.


## Journey: bio_medical_asset_and_iot_monitoring

### Medical Bio-Engineer Critical Device Failure Alerts
**Persona:** Medical Bio-Engineer
**Journey:** bio_medical_asset_and_iot_monitoring
**Tags:** bio, security, usability, Medical Bio-Engineer
**Linked NFRs:** NFR-AUD-001, NFR-CONF-001, NFR-PERF-001, NFR-RBAC-001, NFR-RETAIN-001

**Objective:** Enable Medical Bio-Engineer to execute execute critical device failure alerts workflow steps as part of Bio-Medical Asset and IoT Monitoring workflows with full traceability.

**Story:**
As a Medical Bio-Engineer, I want to execute critical device failure alerts workflow steps, so that critical device failure alerts outcomes are validated and auditable for Medical Bio-Engineer.

**Flow:**
1. Navigate to Bio-Medical Asset and IoT Monitoring module.
2. Perform critical device failure alerts.
3. Perform preventive maintenance scheduling.
4. Perform ventilator telemetry tracking.

**Acceptance Criteria:**
- System completes critical device failure alerts with a timestamped audit entry.
- Only authorised Medical Bio-Engineer roles can initiate critical device failure alerts.

### Medical Bio-Engineer Preventive Maintenance Scheduling
**Persona:** Medical Bio-Engineer
**Journey:** bio_medical_asset_and_iot_monitoring
**Tags:** Medical Bio-Engineer, Bio-Medical Asset and IoT Monitoring, preventive maintenance scheduling, hospital
**Linked NFRs:** NFR-AUD-001, NFR-RBAC-001

**Objective:** Enable Medical Bio-Engineer to complete preventive maintenance scheduling within Bio-Medical Asset and IoT Monitoring using validation, role-based access, and integration traceability.

**Story:**
As a Medical Bio-Engineer, I want to perform preventive maintenance scheduling, so that Bio-Medical Asset and IoT Monitoring is completed accurately with audit traceability.

**Flow:**
1. Medical Bio-Engineer opens the Bio-Medical Asset and IoT Monitoring workspace.
2. Medical Bio-Engineer reviews the required record, status, and integration response.
3. Medical Bio-Engineer completes preventive maintenance scheduling and the system records actor ID, timestamp, and correlation ID.

**Acceptance Criteria:**
- Given Medical Bio-Engineer has permission, when preventive maintenance scheduling is opened, then only authorized records are visible.
- Given preventive maintenance scheduling requires external verification, when the action is submitted, then the system records the integration request and response status.
- Given required information is missing, when Medical Bio-Engineer submits the action, then the system blocks completion and shows validation errors.

### Medical Bio-Engineer Ventilator Telemetry Tracking
**Persona:** Medical Bio-Engineer
**Journey:** bio_medical_asset_and_iot_monitoring
**Tags:** Medical Bio-Engineer, Bio-Medical Asset and IoT Monitoring, ventilator telemetry tracking, hospital
**Linked NFRs:** NFR-AUD-001, NFR-RBAC-001

**Objective:** Enable Medical Bio-Engineer to complete ventilator telemetry tracking within Bio-Medical Asset and IoT Monitoring using validation, role-based access, and integration traceability.

**Story:**
As a Medical Bio-Engineer, I want to perform ventilator telemetry tracking, so that Bio-Medical Asset and IoT Monitoring is completed accurately with audit traceability.

**Flow:**
1. Medical Bio-Engineer opens the Bio-Medical Asset and IoT Monitoring workspace.
2. Medical Bio-Engineer reviews the required record, status, and integration response.
3. Medical Bio-Engineer completes ventilator telemetry tracking and the system records actor ID, timestamp, and correlation ID.

**Acceptance Criteria:**
- Given Medical Bio-Engineer has permission, when ventilator telemetry tracking is opened, then only authorized records are visible.
- Given ventilator telemetry tracking requires external verification, when the action is submitted, then the system records the integration request and response status.
- Given required information is missing, when Medical Bio-Engineer submits the action, then the system blocks completion and shows validation errors.


## Journey: donation_and_endowment_management

### Donor Relations Manager Manages Endowment Fund Utilization
**Persona:** Donor Relations Manager
**Journey:** donation_and_endowment_management
**Tags:** compliance, endowment, fund management, Donor Relations Manager
**Linked NFRs:** NFR-AUD-001, NFR-CONF-001, NFR-RETAIN-001

**Objective:** Ensure responsible and compliant allocation of endowment funds to support strategic initiatives.

**Story:**
As a Donor Relations Manager, I want to manage how endowment funds are utilized, so that funds are allocated according to donor intent and organizational needs.

**Flow:**
1. Review endowment fund status and available balance.
2. Propose utilization plans aligned with fund restrictions.
3. Obtain approval for fund allocation and disbursement.

**Acceptance Criteria:**
- Fund utilization proposals validated against endowment restrictions and organizational policies.
- Approved allocations marked with status change to 'Allocated' and timestamp.
- Audit log entry created for fund allocation approval with user ID, fund ID, and UTC timestamp.

### Donor Relations Manager Manages Naming Rights For Wards
**Persona:** Donor Relations Manager
**Journey:** donation_and_endowment_management
**Tags:** donor recognition, naming rights, philanthropy, Donor Relations Manager
**Linked NFRs:** NFR-AUD-001, NFR-CONF-001, NFR-RBAC-001, NFR-RETAIN-001

**Objective:** Formalize and track recognition agreements for significant philanthropic contributions.

**Story:**
As a Donor Relations Manager, I want to manage dedicated ward naming rights for major donors, so that their contributions are recognized and future engagement is encouraged.

**Flow:**
1. Identify eligible wards for naming rights.
2. Negotiate and document naming rights agreements.
3. Update ward information with donor recognition details.

**Acceptance Criteria:**
- Naming rights agreements validated for legal compliance and donor intent.
- Ward record status updated to 'Named' with donor details and effective date.
- Audit log entry created for naming rights management with user ID, ward ID, and UTC timestamp.

### Donor Relations Manager Tracks Private Donor Contributions
**Persona:** Donor Relations Manager
**Journey:** donation_and_endowment_management
**Tags:** donor tracking, fundraising, relationship management, Donor Relations Manager
**Linked NFRs:** NFR-AUD-001

**Objective:** Maintain accurate donor records and engagement history for effective philanthropic development.

**Story:**
As a Donor Relations Manager, I want to track contributions from private donors, so that I can manage relationships and acknowledge their generosity effectively.

**Flow:**
1. Record new private donor information.
2. Log all incoming donations and pledges.
3. Update donor contact and engagement history.

**Acceptance Criteria:**
- Donor information validated for completeness and accuracy before saving to system.
- Donation records associated with correct donor ID and timestamped upon entry.
- Audit log entry created for donor record update with user ID, donor ID, and UTC timestamp.

### Patient Experience Advocate Dedicated Ward Naming Rights Management
**Persona:** Patient Experience Advocate
**Journey:** donation_and_endowment_management
**Tags:** persona_coverage, hospital
**Linked NFRs:** NFR-AUD-001, NFR-CONF-001, NFR-RBAC-001, NFR-RETAIN-001

**Objective:** Ensure Patient Experience Advocate has explicit coverage for dedicated ward naming rights management.

**Story:**
As a Patient Experience Advocate, I want to complete dedicated ward naming rights management, so that my responsibility is represented with traceable accountability.

**Flow:**
1. Patient Experience Advocate Experience Advocate opens the relevant Donation and Endowment Management work queue.
2. Patient Experience Advocate Experience Advocate reviews the required record, validation status, and audit context.
3. Patient Experience Advocate Experience Advocate completes the action and the system records timestamped traceability.

**Acceptance Criteria:**
- Given Patient Experience Advocate has permission, when dedicated ward naming rights management is opened, then only authorized records are visible.
- Given the action is submitted, when validation passes, then the system saves actor ID, timestamp, and correlation ID.
- Given required data is missing, when submission is attempted, then the system blocks completion and shows validation errors.


## Journey: epidemiology_and_infection_control

### Epidemiologist Detects Outbreak Clusters
**Persona:** Epidemiologist
**Journey:** epidemiology_and_infection_control
**Tags:** cluster analysis, outbreak detection, surveillance, Epidemiologist
**Linked NFRs:** NFR-AUD-001, NFR-CONF-001, NFR-RETAIN-001

**Objective:** Identify and investigate disease patterns indicative of potential outbreaks for rapid public health response.

**Story:**
As a Epidemiologist, I want to execute outbreak cluster detection workflow steps, so that outbreak cluster detection is completed accurately within Epidemiology and Infection Control with full audit traceability.

**Flow:**
1. Analyze patient data for unusual disease aggregation.
2. Flag potential outbreak clusters for further review.
3. Initiate preliminary investigation of flagged clusters.

**Acceptance Criteria:**
- Cluster detection algorithms validated for accuracy and sensitivity to minimize false positives.
- Potential clusters marked with status change to 'Investigating' and assigned to an epidemiologist.
- Audit log entry created for cluster detection and flagging with user ID and UTC timestamp.

### Epidemiologist Reports Notifiable Diseases
**Persona:** Epidemiologist
**Journey:** epidemiology_and_infection_control
**Tags:** compliance, disease reporting, public health, Epidemiologist
**Linked NFRs:** NFR-AUD-001, NFR-CONF-001, NFR-PERF-001, NFR-RBAC-001, NFR-RETAIN-001

**Objective:** Ensure compliance with public health reporting mandates for communicable diseases.

**Story:**
As a Epidemiologist, I want to execute notifiable disease reporting workflow steps, so that notifiable disease reporting is completed accurately within Epidemiology and Infection Control with full audit traceability.

**Flow:**
1. Identify a confirmed case of a notifiable disease.
2. Compile required patient and case details for reporting.
3. Submit report to the designated public health agency.

**Acceptance Criteria:**
- Disease reports validated against reporting requirements before submission, with error messages.
- Report status changes to 'Submitted' with timestamp and recipient agency recorded.
- Audit log entry created for disease report submission with user ID and UTC timestamp.

### Waste Management Supervisor Logs Sterilization Cycles
**Persona:** Waste Management Supervisor
**Journey:** epidemiology_and_infection_control
**Tags:** compliance, medical waste, sterilization, Waste Management Supervisor
**Linked NFRs:** NFR-AUD-001, NFR-CONF-001, NFR-RBAC-001, NFR-RETAIN-001

**Objective:** Document and verify sterilization processes for medical waste to meet safety and regulatory standards.

**Story:**
As a Waste Management Supervisor, I want to log sterilization cycles for medical waste, so that compliance with disposal regulations is maintained and safety is ensured.

**Flow:**
1. Record details of each sterilization cycle.
2. Input temperature, time, and pressure readings.
3. Confirm cycle completion and log for audit.

**Acceptance Criteria:**
- Sterilization cycle parameters validated against defined safety thresholds before logging.
- Logged cycle status changes to 'Completed' with timestamp and supervisor verification.
- Audit log entry created for sterilization cycle logging with user ID and UTC timestamp.


## Journey: legal_and_risk_governance

### Hospital Legal Counsel Documents Malpractice Claims
**Persona:** Hospital Legal Counsel
**Journey:** legal_and_risk_governance
**Tags:** claims management, legal documentation, malpractice, Hospital Legal Counsel
**Linked NFRs:** NFR-AUD-001, NFR-CONF-001, NFR-RBAC-001, NFR-RETAIN-001

**Objective:** Create and manage a complete, accurate, and auditable record for all malpractice claims.

**Story:**
As a Hospital Legal Counsel, I want to document all aspects of malpractice claims, so that comprehensive records are maintained for defense and legal proceedings.

**Flow:**
1. Initiate documentation for a new malpractice claim.
2. Attach all relevant evidence, statements, and legal documents.
3. Track claim status and deadlines for legal actions.

**Acceptance Criteria:**
- Malpractice claim documentation validated for adherence to legal record-keeping standards.
- Claim status updated to 'Under Review' with timestamp and assigned legal team.
- Audit log entry created for claim documentation with user ID and UTC timestamp.

### Hospital Legal Counsel Files Incident Reports
**Persona:** Hospital Legal Counsel
**Journey:** legal_and_risk_governance
**Tags:** incident reporting, legal, risk management, Hospital Legal Counsel
**Linked NFRs:** NFR-AUD-001, NFR-PERF-001

**Objective:** Ensure all incidents are systematically recorded to facilitate legal assessment and risk mitigation.

**Story:**
As a Hospital Legal Counsel, I want to file incident reports electronically, so that all legal and risk-related events are documented for review and action.

**Flow:**
1. Initiate a new incident report.
2. Complete incident details, including root cause and impact.
3. Submit report for review and archival.

**Acceptance Criteria:**
- Incident report submission blocked if mandatory fields are incomplete, with inline error messages.
- Submitted incident report status changes to 'Filed' with submission timestamp and unique ID.
- Audit log entry created for incident report filing with user ID and UTC timestamp.

### Hospital Legal Counsel Tags Medico Legal Cases
**Persona:** Hospital Legal Counsel
**Journey:** legal_and_risk_governance
**Tags:** case tagging, classification, medico-legal, Hospital Legal Counsel

**Objective:** Systematically classify cases to streamline legal research, reporting, and case management.

**Story:**
As a Hospital Legal Counsel, I want to tag medico-legal cases, so that they can be easily categorized and retrieved for specific legal reviews.

**Flow:**
1. Select a medico-legal case for categorization.
2. Apply relevant tags based on case type and legal area.
3. Save tags for future search and reporting.

**Acceptance Criteria:**
- Case tagging validated against predefined tag schema to ensure consistency.
- Tagged case information updated with selected tags and timestamp.
- Audit log entry created for case tagging with user ID and UTC timestamp.

### QA Specialist Incident Report Filing
**Persona:** QA Specialist
**Journey:** legal_and_risk_governance
**Tags:** persona_coverage, hospital

**Objective:** Ensure QA Specialist has explicit coverage for incident report filing.

**Story:**
As a QA Specialist, I want to complete incident report filing, so that my responsibility is represented with traceable accountability.

**Flow:**
1. QA Specialist opens the relevant Legal and Risk Governance work queue.
2. QA Specialist reviews the required record, validation status, and audit context.
3. QA Specialist completes the action and the system records timestamped traceability.

**Acceptance Criteria:**
- Given QA Specialist has permission, when incident report filing is opened, then only authorized records are visible.
- Given the action is submitted, when validation passes, then the system saves actor ID, timestamp, and correlation ID.
- Given required data is missing, when submission is attempted, then the system blocks completion and shows validation errors.


## Journey: nutrition_and_dietary_management

### Dietician Calculates Nasogastric Feed Regimens
**Persona:** Dietician
**Journey:** nutrition_and_dietary_management
**Tags:** critical care, nasogastric feed, nutrition support, Dietician
**Linked NFRs:** NFR-AUD-001, NFR-CONF-001, NFR-RBAC-001, NFR-RETAIN-001

**Objective:** Ensure accurate and safe administration of specialized nutritional support for critically ill patients.

**Story:**
As a Dietician, I want to calculate precise nasogastric feed regimens, so that patients receive appropriate nutrition and hydration safely.

**Flow:**
1. Assess patient's caloric and fluid needs.
2. Select appropriate feed formula and delivery method.
3. Calculate feed rate and volume for administration.

**Acceptance Criteria:**
- NG feed calculations validated against patient's metabolic needs and formula guidelines.
- Calculated feed regimen marked as 'Finalized' with timestamp and responsible Dietician.
- Audit log entry created for NG feed calculation with user ID and UTC timestamp.

### Dietician Manages Allergen Safe Kitchen Orders
**Persona:** Dietician
**Journey:** nutrition_and_dietary_management
**Tags:** allergy, food safety, kitchen operations, Dietician
**Linked NFRs:** NFR-AUD-001, NFR-CONF-001, NFR-RBAC-001, NFR-RETAIN-001

**Objective:** Prevent adverse allergic reactions by ensuring strict adherence to allergen protocols in food preparation.

**Story:**
As a Dietician, I want to execute allergen-safe kitchen orders workflow steps, so that patients with allergies receive food that is safe for consumption.

**Flow:**
1. Receive dietary orders flagged with specific allergens.
2. Communicate allergen information clearly to kitchen staff.
3. Verify allergen protocols are followed during preparation.

**Acceptance Criteria:**
- Allergen information validated against patient's allergy profile before order transmission.
- Kitchen order status updated to 'Allergen-Alert' with flag for special handling.
- Audit log entry created for allergen order management with user ID and UTC timestamp.

### Dietician Patient Meal Plan Creation
**Persona:** Dietician
**Journey:** nutrition_and_dietary_management
**Tags:** Dietician, Nutrition and Dietary Management, patient meal plan creation, hospital
**Linked NFRs:** NFR-AUD-001, NFR-RBAC-001

**Objective:** Enable Dietician to complete patient meal plan creation within Nutrition and Dietary Management using validation, role-based access, and integration traceability.

**Story:**
As a Dietician, I want to perform patient meal plan creation, so that Nutrition and Dietary Management is completed accurately with audit traceability.

**Flow:**
1. Dietician opens the Nutrition and Dietary Management workspace.
2. Dietician reviews the required record, status, and integration response.
3. Dietician completes patient meal plan creation and the system records actor ID, timestamp, and correlation ID.

**Acceptance Criteria:**
- Given Dietician has permission, when patient meal plan creation is opened, then only authorized records are visible.
- Given patient meal plan creation requires external verification, when the action is submitted, then the system records the integration request and response status.
- Given required information is missing, when Dietician submits the action, then the system blocks completion and shows validation errors.


## Journey: physical_and_mental_rehabilitation

### Mental Health Counselor Logs Psychological Assessments
**Persona:** Mental Health Counselor
**Journey:** physical_and_mental_rehabilitation
**Tags:** counseling, mental health, psychological assessment, Mental Health Counselor
**Linked NFRs:** NFR-AUD-001, NFR-CONF-001, NFR-RBAC-001, NFR-RETAIN-001

**Objective:** Maintain a comprehensive record of patient psychological evaluations and treatment interventions.

**Story:**
As a Mental Health Counselor, I want to log psychological assessments for patients, so that their mental health status and treatment progress are accurately documented.

**Flow:**
1. Administer standard psychological assessment tools.
2. Record assessment findings and patient responses.
3. Document interpretation and treatment recommendations.

**Acceptance Criteria:**
- Psychological assessment entries validated for completeness and adherence to diagnostic criteria.
- Assessment record status changes to 'Completed' with timestamp and counselor ID.
- Audit log entry created for assessment logging with user ID and UTC timestamp.

### Physiotherapist Long-Term Rehab Scheduling
**Persona:** Physiotherapist
**Journey:** physical_and_mental_rehabilitation
**Tags:** Physiotherapist, Physical and Mental Rehabilitation, long-term rehab scheduling, hospital
**Linked NFRs:** NFR-AUD-001, NFR-RBAC-001

**Objective:** Enable Physiotherapist to complete long-term rehab scheduling within Physical and Mental Rehabilitation using validation, role-based access, and integration traceability.

**Story:**
As a Physiotherapist, I want to perform long-term rehab scheduling, so that Physical and Mental Rehabilitation is completed accurately with audit traceability.

**Flow:**
1. Physiotherapist opens the Physical and Mental Rehabilitation workspace.
2. Physiotherapist reviews the required record, status, and integration response.
3. Physiotherapist completes long-term rehab scheduling and the system records actor ID, timestamp, and correlation ID.

**Acceptance Criteria:**
- Given Physiotherapist has permission, when long-term rehab scheduling is opened, then only authorized records are visible.
- Given long-term rehab scheduling requires external verification, when the action is submitted, then the system records the integration request and response status.
- Given required information is missing, when Physiotherapist submits the action, then the system blocks completion and shows validation errors.

### Physiotherapist Mobility Goal Tracking
**Persona:** Physiotherapist
**Journey:** physical_and_mental_rehabilitation
**Tags:** Physiotherapist, Physical and Mental Rehabilitation, mobility goal tracking, hospital
**Linked NFRs:** NFR-AUD-001, NFR-RBAC-001

**Objective:** Enable Physiotherapist to complete mobility goal tracking within Physical and Mental Rehabilitation using validation, role-based access, and integration traceability.

**Story:**
As a Physiotherapist, I want to perform mobility goal tracking, so that Physical and Mental Rehabilitation is completed accurately with audit traceability.

**Flow:**
1. Physiotherapist opens the Physical and Mental Rehabilitation workspace.
2. Physiotherapist reviews the required record, status, and integration response.
3. Physiotherapist completes mobility goal tracking and the system records actor ID, timestamp, and correlation ID.

**Acceptance Criteria:**
- Given Physiotherapist has permission, when mobility goal tracking is opened, then only authorized records are visible.
- Given mobility goal tracking requires external verification, when the action is submitted, then the system records the integration request and response status.
- Given required information is missing, when Physiotherapist submits the action, then the system blocks completion and shows validation errors.


# Non-Functional Requirements

## Dietician Creates Patient Meal Plans
**Category:** reliability

**Statement:**
The system shall enforce non-functional controls with measurable thresholds for reliability, monitoring, and operational resilience.

## Medical Bio-Engineer Schedules Preventive Maintenance
**Category:** reliability

**Statement:**
The system shall enforce non-functional controls with measurable thresholds for reliability, monitoring, and operational resilience.

## Medical Bio-Engineer Tracks Ventilator Telemetry
**Category:** reliability

**Statement:**
The system shall enforce non-functional controls with measurable thresholds for reliability, monitoring, and operational resilience.

## Physiotherapist Schedules Long Term Rehabilitation
**Category:** reliability

**Statement:**
The system shall enforce non-functional controls with measurable thresholds for reliability, monitoring, and operational resilience.

## Physiotherapist Tracks Mobility Goals
**Category:** reliability

**Statement:**
The system shall enforce non-functional controls with measurable thresholds for reliability, monitoring, and operational resilience.
