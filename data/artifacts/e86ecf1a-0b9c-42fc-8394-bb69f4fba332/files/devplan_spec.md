# Development Plan (Draft)

> Auto-generated from the Lead Developer agent output.
> Intended as a starting point for the development team.

## 1. Architecture Notes

- Service Boundary Definitions: The system will be structured around core healthcare domains such as Appointments, EHR/Patient Records, Telemedicine, Billing & Claims, and IoT Device Management. Each domain will encapsulate its own data models, business logic, and API endpoints within a modular monolith.
- Domain-Driven Separation Strategy: Domain modules will be clearly defined, with distinct code bases and responsibilities. Interfaces between modules will be minimized and managed through well-defined APIs to maintain loose coupling.
- Database Isolation Policy: A single relational database will be used, with schemas potentially segregated by domain to provide logical separation. This approach balances the benefits of a single service with maintainability.
- API Versioning Strategy: All API endpoints will be prefixed with a version number (e.g., /api/v1/). Future updates will increment the version number to ensure backward compatibility.
- Audit Event Taxonomy: Standardized action names will be used for audit logs: appointments.created, appointments.updated, appointments.deleted, appointments.viewed, auth.login, auth.logout, rbac.permission_denied, audit.integrity_check, patient.created, patient.updated, patient.deleted, patient.viewed, system_config.updated, system_config.viewed, user_role.created, user_role.updated, user_role.deleted, iot_device.created, iot_device.updated, iot_device.deleted, iot_device.status_viewed, telemedicine_session.created, telemedicine_session.ended, telemedicine_session.notes_saved, prescription.created, prescription.viewed, lab_result.viewed, medical_record.viewed, vital_sign.created, clinical_note.created, procedure_note.created, consultation_note.created, insurance_policy.created, insurance_policy.updated, communication_preference.updated, patient_profile.updated.
- Audit Log Block Signing Strategy: Audit logs will be segmented into daily blocks. Each block will be signed using RSA-2048 via a key managed in a secrets vault. The SHA-256 hash algorithm will be used. Public keys will be published for verification.

## 2. API Endpoints

> 47 endpoint(s) defined.

### Resource: `admin/roles`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `DELETE` | `/api/v1/admin/roles/{roleId}` | Delete a user role. | Admin |
| `GET` | `/api/v1/admin/roles` | Fetch all user roles and their permissions. | Admin |
| `POST` | `/api/v1/admin/roles` | Create a new user role. | Admin |
| `PUT` | `/api/v1/admin/roles/{roleId}` | Update an existing user role and its permissions. | Admin |

**`POST /api/v1/admin/roles` schemas:**

Request:
```json
  "permissions": "array"
  "role_name": "string"
```

Response:
```json
  "message": "string"
  "role_id": "string"
```

**`GET /api/v1/admin/roles` schemas:**

Request:
```json
  "cursor": "string"
  "filter": "string"
  "limit": "integer"
  "page": "integer"
  "sort": "string"
```

Response:
```json
  "meta": "object"
  "roles": "array"
```

**`PUT /api/v1/admin/roles/{roleId}` schemas:**

Request:
```json
  "permissions": "array"
  "roleId": "string"
  "role_name": "string"
  "version": "integer"
```

Response:
```json
  "message": "string"
```

**`DELETE /api/v1/admin/roles/{roleId}` schemas:**

Request:
```json
  "roleId": "string"
  "version": "integer"
```

Response:
```json
  "message": "string"
```

### Resource: `appointments`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `DELETE` | `/api/v1/appointments/{appointmentId}` | Cancel an existing appointment. | Nurse, Care Coordinator |
| `GET` | `/api/v1/appointments` | Fetch a list of appointments, with filtering and pagination. | Nurse, Care Coordinator, Doctor, Patient |
| `POST` | `/api/v1/appointments` | Book a new patient appointment. | Nurse, Care Coordinator |
| `PUT` | `/api/v1/appointments/{appointmentId}` | Reschedule or update an existing appointment. | Nurse, Care Coordinator |

**`POST /api/v1/appointments` schemas:**

Request:
```json
  "appointment_time": "string"
  "appointment_type": "string"
  "duration_minutes": "integer"
  "idempotency_key": "string"
  "notes": "string"
  "patient_id": "string"
  "provider_id": "string"
```

Response:
```json
  "appointment_id": "string"
  "message": "string"
```

**`GET /api/v1/appointments` schemas:**

Request:
```json
  "access_reason": "string"
  "cursor": "string"
  "end_date": "string"
  "filter": "string"
  "limit": "integer"
  "page": "integer"
  "patient_id": "string"
  "provider_id": "string"
  "sort": "string"
  "start_date": "string"
  "status": "string"
```

Response:
```json
  "appointments": "array"
  "meta": "object"
```

**`PUT /api/v1/appointments/{appointmentId}` schemas:**

Request:
```json
  "appointmentId": "string"
  "appointment_time": "string"
  "appointment_type": "string"
  "duration_minutes": "integer"
  "notes": "string"
  "status": "string"
  "version": "integer"
```

Response:
```json
  "message": "string"
```

**`DELETE /api/v1/appointments/{appointmentId}` schemas:**

Request:
```json
  "appointmentId": "string"
  "version": "integer"
```

Response:
```json
  "message": "string"
```

### Resource: `auditor/logs`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/auditor/logs` | Retrieve audit logs with filtering options. | Auditor |

**`GET /api/v1/auditor/logs` schemas:**

Request:
```json
  "action": "string"
  "cursor": "string"
  "filter": "string"
  "from_datetime": "string"
  "limit": "integer"
  "page": "integer"
  "resource_type": "string"
  "sort": "string"
  "to_datetime": "string"
  "user_id": "string"
```

Response:
```json
  "audit_logs": "array"
  "meta": "object"
```

### Resource: `auditor/logs/export`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/auditor/logs/export` | Export audit logs in a specified format. | Auditor |

**`GET /api/v1/auditor/logs/export` schemas:**

Request:
```json
  "format": "string"
  "from_datetime": "string"
  "to_datetime": "string"
```

Response:
```json
  "file_content": "string"
  "message": "string"
  "signature": "string"
```

### Resource: `auditor/logs/verify`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/auditor/logs/verify` | Verify the integrity of audit logs within a given time range. | Auditor |

**`GET /api/v1/auditor/logs/verify` schemas:**

Request:
```json
  "from_datetime": "string"
  "to_datetime": "string"
```

Response:
```json
  "first_broken_index": "integer"
  "integrity_status": "string"
  "message": "string"
```

### Resource: `care_coordinator/patients`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/care-coordinator/patients` | Fetch list of patients assigned to the care coordinator. | Care Coordinator |

**`GET /api/v1/care-coordinator/patients` schemas:**

Request:
```json
  "access_reason": "string"
  "cursor": "string"
  "filter": "string"
  "limit": "integer"
  "page": "integer"
  "sort": "string"
```

Response:
```json
  "meta": "object"
  "patients": "array"
```

### Resource: `iot/devices`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `DELETE` | `/api/v1/iot/devices/{deviceId}` | Decommission an IoT device. | IoT Device Technician |
| `GET` | `/api/v1/iot/devices` | Retrieve a list of registered IoT devices with filtering. | IoT Device Technician |
| `POST` | `/api/v1/iot/devices` | Register a new IoT device. | IoT Device Technician |
| `PUT` | `/api/v1/iot/devices/{deviceId}` | Update IoT device configuration or assignment. | IoT Device Technician |

**`POST /api/v1/iot/devices` schemas:**

Request:
```json
  "device_id": "string"
  "device_type": "string"
  "idempotency_key": "string"
  "location": "string"
  "model": "string"
  "network_info": "object"
  "patient_id": "string"
  "serial_number": "string"
```

Response:
```json
  "device_id": "string"
  "message": "string"
```

**`GET /api/v1/iot/devices` schemas:**

Request:
```json
  "cursor": "string"
  "filter": "string"
  "limit": "integer"
  "page": "integer"
  "sort": "string"
```

Response:
```json
  "devices": "array"
  "meta": "object"
```

**`PUT /api/v1/iot/devices/{deviceId}` schemas:**

Request:
```json
  "deviceId": "string"
  "location": "string"
  "network_info": "object"
  "patient_id": "string"
  "version": "integer"
```

Response:
```json
  "message": "string"
```

**`DELETE /api/v1/iot/devices/{deviceId}` schemas:**

Request:
```json
  "deviceId": "string"
  "version": "integer"
```

Response:
```json
  "message": "string"
```

### Resource: `iot/devices/diagnostics`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `POST` | `/api/v1/iot/devices/{deviceId}/diagnostics` | Initiate remote diagnostics for an IoT device. | IoT Device Technician |

**`POST /api/v1/iot/devices/{deviceId}/diagnostics` schemas:**

Request:
```json
  "deviceId": "string"
  "diagnostic_type": "string"
```

Response:
```json
  "diagnostic_id": "string"
  "message": "string"
```

### Resource: `iot/devices/status`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/iot/devices/status` | Retrieve real-time status of all IoT devices. | IoT Device Technician |

**`GET /api/v1/iot/devices/status` schemas:**

Request:
```json
  "cursor": "string"
  "filter": "string"
  "limit": "integer"
  "page": "integer"
  "sort": "string"
```

Response:
```json
  "devices_status": "array"
  "meta": "object"
```

### Resource: `iot/devices/troubleshooting`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `POST` | `/api/v1/iot/devices/{deviceId}/troubleshoot` | Execute troubleshooting steps for an IoT device. | IoT Device Technician |

**`POST /api/v1/iot/devices/{deviceId}/troubleshoot` schemas:**

Request:
```json
  "deviceId": "string"
  "step": "string"
```

Response:
```json
  "message": "string"
  "outcome": "string"
```

### Resource: `medications`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/medications` | Search for available medications. | Doctor |

**`GET /api/v1/medications` schemas:**

Request:
```json
  "cursor": "string"
  "filter": "string"
  "limit": "integer"
  "page": "integer"
  "search": "string"
  "sort": "string"
```

Response:
```json
  "medications": "array"
  "meta": "object"
```

### Resource: `patients`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `DELETE` | `/api/v1/patients/{patientId}` | Soft-delete a patient record. | Admin |
| `GET` | `/api/v1/patients` | Search for patients by name or ID. | Care Coordinator, Doctor, Nurse, Patient |
| `POST` | `/api/v1/patients` | Create a new patient record. | Admin, Care Coordinator, Nurse |
| `PUT` | `/api/v1/patients/{patientId}` | Update an existing patient record. | Admin, Care Coordinator, Nurse |

**`GET /api/v1/patients` schemas:**

Request:
```json
  "access_reason": "string"
  "cursor": "string"
  "filter": "string"
  "limit": "integer"
  "page": "integer"
  "search": "string"
  "sort": "string"
```

Response:
```json
  "meta": "object"
  "patients": "array"
```

**`POST /api/v1/patients` schemas:**

Request:
```json
  "address": "string"
  "contact_number": "string"
  "date_of_birth": "string"
  "email": "string"
  "emergency_contact_name": "string"
  "emergency_contact_number": "string"
  "first_name": "string"
  "gender": "string"
  "idempotency_key": "string"
  "last_name": "string"
```

Response:
```json
  "message": "string"
  "patient_id": "string"
```

**`PUT /api/v1/patients/{patientId}` schemas:**

Request:
```json
  "address": "string"
  "contact_number": "string"
  "date_of_birth": "string"
  "email": "string"
  "emergency_contact_name": "string"
  "emergency_contact_number": "string"
  "first_name": "string"
  "gender": "string"
  "last_name": "string"
  "patient_id": "string"
  "version": "integer"
```

Response:
```json
  "message": "string"
```

**`DELETE /api/v1/patients/{patientId}` schemas:**

Request:
```json
  "patient_id": "string"
  "version": "integer"
```

Response:
```json
  "message": "string"
```

### Resource: `patients/allergies`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/patients/{patientId}/allergies` | Fetch a patient's allergy information. | Doctor, Nurse, Patient |
| `POST` | `/api/v1/patients/{patientId}/allergies` | Add a new allergy for the patient. | Doctor |
| `PUT` | `/api/v1/patients/{patientId}/allergies/{allergyId}` | Update an existing allergy record. | Doctor |

**`POST /api/v1/patients/{patientId}/allergies` schemas:**

Request:
```json
  "allergen": "string"
  "onset_date": "string"
  "patient_id": "string"
  "reaction": "string"
  "severity": "string"
```

Response:
```json
  "allergy_id": "string"
  "message": "string"
```

**`GET /api/v1/patients/{patientId}/allergies` schemas:**

Request:
```json
  "access_reason": "string"
  "patient_id": "string"
```

Response:
```json
  "allergies": "array"
```

**`PUT /api/v1/patients/{patientId}/allergies/{allergyId}` schemas:**

Request:
```json
  "allergen": "string"
  "allergyId": "string"
  "onset_date": "string"
  "reaction": "string"
  "severity": "string"
  "version": "integer"
```

Response:
```json
  "message": "string"
```

### Resource: `patients/insurance`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `PUT` | `/api/v1/patients/{patientId}/insurance` | Update patient's insurance information. | Patient |

**`PUT /api/v1/patients/{patientId}/insurance` schemas:**

Request:
```json
  "effective_date": "string"
  "expiration_date": "string"
  "group_number": "string"
  "patient_id": "string"
  "policy_number": "string"
  "provider_name": "string"
  "version": "integer"
```

Response:
```json
  "message": "string"
```

### Resource: `patients/lab-results`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/patients/{patientId}/lab-results` | Fetch patient's lab results. | Patient, Doctor, Nurse |

**`GET /api/v1/patients/{patientId}/lab-results` schemas:**

Request:
```json
  "access_reason": "string"
  "cursor": "string"
  "filter": "string"
  "limit": "integer"
  "page": "integer"
  "patient_id": "string"
  "sort": "string"
```

Response:
```json
  "lab_results": "array"
  "meta": "object"
```

### Resource: `patients/medical-records`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/patients/{patientId}/records` | Fetch patient's medical records. | Doctor, Patient |
| `POST` | `/api/v1/patients/{patientId}/records` | Add a new medical record entry for a patient. | Doctor |
| `PUT` | `/api/v1/patients/{patientId}/records/{recordId}` | Update an existing medical record entry. | Doctor |

**`POST /api/v1/patients/{patientId}/records` schemas:**

Request:
```json
  "content": "object"
  "patient_id": "string"
  "record_type": "string"
  "timestamp": "string"
```

Response:
```json
  "message": "string"
  "record_id": "string"
```

**`GET /api/v1/patients/{patientId}/records` schemas:**

Request:
```json
  "access_reason": "string"
  "cursor": "string"
  "filter": "string"
  "limit": "integer"
  "page": "integer"
  "patient_id": "string"
  "sort": "string"
```

Response:
```json
  "meta": "object"
  "records": "array"
```

**`PUT /api/v1/patients/{patientId}/records/{recordId}` schemas:**

Request:
```json
  "content": "object"
  "recordId": "string"
  "version": "integer"
```

Response:
```json
  "message": "string"
```

### Resource: `patients/preferences`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `PUT` | `/api/v1/patients/{patientId}/preferences` | Update patient's communication preferences. | Patient |

**`PUT /api/v1/patients/{patientId}/preferences` schemas:**

Request:
```json
  "communication_preferences": "object"
  "patient_id": "string"
  "version": "integer"
```

Response:
```json
  "message": "string"
```

### Resource: `patients/prescriptions`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/patients/{patientId}/prescriptions` | Fetch patient's prescription history. | Doctor, Patient |
| `POST` | `/api/v1/patients/{patientId}/prescriptions` | Create a new prescription for a patient. | Doctor |

**`POST /api/v1/patients/{patientId}/prescriptions` schemas:**

Request:
```json
  "dosage": "string"
  "duration": "string"
  "frequency": "string"
  "idempotency_key": "string"
  "medication_id": "string"
  "notes": "string"
  "patient_id": "string"
  "prescribing_doctor_id": "string"
  "quantity": "integer"
  "refills": "integer"
```

Response:
```json
  "message": "string"
  "prescription_id": "string"
```

**`GET /api/v1/patients/{patientId}/prescriptions` schemas:**

Request:
```json
  "access_reason": "string"
  "cursor": "string"
  "filter": "string"
  "limit": "integer"
  "page": "integer"
  "patient_id": "string"
  "sort": "string"
```

Response:
```json
  "meta": "object"
  "prescriptions": "array"
```

### Resource: `patients/profile`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/patients/{patientId}/profile` | Fetch patient's profile information. | Patient, Doctor, Nurse, Care Coordinator |
| `PUT` | `/api/v1/patients/{patientId}/profile` | Update patient's profile information (contact, insurance). | Patient |

**`GET /api/v1/patients/{patientId}/profile` schemas:**

Request:
```json
  "access_reason": "string"
  "patient_id": "string"
```

Response:
```json
  "profile": "object"
```

**`PUT /api/v1/patients/{patientId}/profile` schemas:**

Request:
```json
  "address": "string"
  "contact_number": "string"
  "date_of_birth": "string"
  "email": "string"
  "emergency_contact_name": "string"
  "emergency_contact_number": "string"
  "first_name": "string"
  "gender": "string"
  "last_name": "string"
  "patient_id": "string"
  "version": "integer"
```

Response:
```json
  "message": "string"
```

### Resource: `patients/visit-history`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/patients/{patientId}/visit-history` | Fetch patient's visit history. | Patient, Doctor, Nurse |

**`GET /api/v1/patients/{patientId}/visit-history` schemas:**

Request:
```json
  "access_reason": "string"
  "cursor": "string"
  "filter": "string"
  "limit": "integer"
  "page": "integer"
  "patient_id": "string"
  "sort": "string"
```

Response:
```json
  "meta": "object"
  "visit_history": "array"
```

### Resource: `patients/vitals`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/patients/{patientId}/vitals/schema` | Fetch schema for vital signs input fields and validation rules. | Nurse, Doctor, Patient |
| `POST` | `/api/v1/patients/{patientId}/vitals` | Record patient vital signs. | Nurse |

**`POST /api/v1/patients/{patientId}/vitals` schemas:**

Request:
```json
  "blood_pressure": "object"
  "patient_id": "string"
  "pulse": "object"
  "respiration_rate": "object"
  "spo2": "object"
  "temperature": "object"
  "timestamp": "string"
```

Response:
```json
  "message": "string"
```

**`GET /api/v1/patients/{patientId}/vitals/schema` schemas:**

Response:
```json
  "schema": "object"
```

### Resource: `schedule`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/schedule` | View the schedule for a specific provider or user. | Nurse, Care Coordinator, Doctor |
| `POST` | `/api/v1/schedule/block-time` | Block a time slot in the schedule. | Nurse |

**`POST /api/v1/schedule/block-time` schemas:**

Request:
```json
  "end_time": "string"
  "reason": "string"
  "start_time": "string"
```

Response:
```json
  "block_id": "string"
  "message": "string"
```

**`GET /api/v1/schedule` schemas:**

Request:
```json
  "access_reason": "string"
  "end_date": "string"
  "start_date": "string"
  "user_id": "string"
```

Response:
```json
  "message": "string"
  "schedule": "array"
```

### Resource: `system_config`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/system/config` | Fetch current system configuration settings. | Admin |
| `PUT` | `/api/v1/system/config` | Update system configuration settings. | Admin |

**`GET /api/v1/system/config` schemas:**

Response:
```json
  "config_key": "string"
  "config_value": "string"
```

**`PUT /api/v1/system/config` schemas:**

Request:
```json
  "config_key": "string"
  "config_value": "string"
```

Response:
```json
  "message": "string"
```

### Resource: `telemedicine/consultations`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `POST` | `/api/v1/telemedicine/consultations` | Start a new telemedicine consultation session. | Doctor, Patient |
| `POST` | `/api/v1/telemedicine/consultations/{consultationId}/end` | End a telemedicine consultation. | Doctor, Patient |

**`POST /api/v1/telemedicine/consultations` schemas:**

Request:
```json
  "appointment_id": "string"
  "doctor_id": "string"
  "idempotency_key": "string"
  "patient_id": "string"
```

Response:
```json
  "consultation_id": "string"
  "meeting_link": "string"
  "message": "string"
```

**`POST /api/v1/telemedicine/consultations/{consultationId}/end` schemas:**

Request:
```json
  "consultationId": "string"
  "version": "integer"
```

Response:
```json
  "message": "string"
```

### Resource: `telemedicine/consultations/notes`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `POST` | `/api/v1/telemedicine/consultations/{consultationId}/notes` | Save consultation notes for a telemedicine session. | Doctor |

**`POST /api/v1/telemedicine/consultations/{consultationId}/notes` schemas:**

Request:
```json
  "consultationId": "string"
  "notes": "string"
  "version": "integer"
```

Response:
```json
  "message": "string"
```

## 3. Data Models

> 22 model(s) defined.

### `Allergy`

**Primary key:** allergy_id

| Field | Type | Constraints |
|-------|------|-------------|
| `allergy_id` | uuid | PRIMARY KEY |
| `patient_id` | uuid | NOT NULL |
| `allergen` | string | NOT NULL |
| `reaction` | string | — |
| `severity` | string | — |
| `onset_date` | date | — |
| `created_at` | timestamp | NOT NULL |
| `updated_at` | timestamp | NOT NULL |
| `deleted_at` | timestamp | — |
| `version` | integer | NOT NULL |
| `owner_role` | string | NOT NULL |

**Relations:**
- → `Patient` (many-to-one) (FK: `patient_id`)

### `Appointment`

**Primary key:** appointment_id

| Field | Type | Constraints |
|-------|------|-------------|
| `appointment_id` | uuid | PRIMARY KEY |
| `patient_id` | uuid | NOT NULL |
| `provider_id` | uuid | NOT NULL |
| `appointment_time` | timestamp | NOT NULL |
| `duration_minutes` | integer | NOT NULL |
| `appointment_type` | string | — |
| `status` | string | NOT NULL |
| `notes` | text | — |
| `created_at` | timestamp | NOT NULL |
| `updated_at` | timestamp | NOT NULL |
| `deleted_at` | timestamp | — |
| `version` | integer | NOT NULL |
| `owner_role` | string | NOT NULL |

**Relations:**
- → `Patient` (many-to-one) (FK: `patient_id`)
- → `User` (many-to-one) (FK: `provider_id`)

### `AuditLogs`

**Primary key:** log_id

| Field | Type | Constraints |
|-------|------|-------------|
| `log_id` | bigint | PRIMARY KEY |
| `timestamp` | timestamp | NOT NULL |
| `user_id` | uuid | — |
| `action` | string | NOT NULL |
| `resource_type` | string | — |
| `resource_id` | string | — |
| `details` | jsonb | — |
| `prev_hash` | string | NOT NULL |
| `row_hash` | string | NOT NULL |
| `version` | integer | NOT NULL |
| `owner_role` | string | NOT NULL |

### `ClinicalNote`

**Primary key:** clinical_note_id

| Field | Type | Constraints |
|-------|------|-------------|
| `clinical_note_id` | uuid | PRIMARY KEY |
| `patient_id` | uuid | NOT NULL |
| `encounter_id` | uuid | — |
| `provider_id` | uuid | NOT NULL |
| `note_text` | text | NOT NULL |
| `created_at` | timestamp | NOT NULL |
| `updated_at` | timestamp | NOT NULL |
| `version` | integer | NOT NULL |
| `owner_role` | string | NOT NULL |

**Relations:**
- → `Patient` (many-to-one) (FK: `patient_id`)
- → `Visit` (many-to-one) (FK: `encounter_id`)
- → `User` (many-to-one) (FK: `provider_id`)

### `CommunicationPreference`

**Primary key:** preference_id

| Field | Type | Constraints |
|-------|------|-------------|
| `preference_id` | uuid | PRIMARY KEY |
| `patient_id` | uuid | NOT NULL |
| `preferred_channels` | array | NOT NULL |
| `created_at` | timestamp | NOT NULL |
| `updated_at` | timestamp | NOT NULL |
| `version` | integer | NOT NULL |
| `owner_role` | string | NOT NULL |

**Relations:**
- → `Patient` (one-to-one) (FK: `patient_id`)

### `ConsultationNote`

**Primary key:** note_id

| Field | Type | Constraints |
|-------|------|-------------|
| `note_id` | uuid | PRIMARY KEY |
| `session_id` | uuid | NOT NULL |
| `user_id` | uuid | NOT NULL |
| `notes` | text | — |
| `created_at` | timestamp | NOT NULL |
| `updated_at` | timestamp | NOT NULL |
| `version` | integer | NOT NULL |
| `owner_role` | string | NOT NULL |

**Relations:**
- → `TelemedicineSession` (many-to-one) (FK: `session_id`)
- → `User` (many-to-one) (FK: `user_id`)

### `DiagnosticLog`

**Primary key:** diagnostic_id

| Field | Type | Constraints |
|-------|------|-------------|
| `diagnostic_id` | uuid | PRIMARY KEY |
| `device_id` | uuid | NOT NULL |
| `diagnostic_type` | string | NOT NULL |
| `results` | jsonb | — |
| `logged_at` | timestamp | NOT NULL |
| `created_at` | timestamp | NOT NULL |
| `version` | integer | NOT NULL |
| `owner_role` | string | NOT NULL |

**Relations:**
- → `IoTDevice` (many-to-one) (FK: `device_id`)

### `InsurancePolicy`

**Primary key:** policy_id

| Field | Type | Constraints |
|-------|------|-------------|
| `policy_id` | uuid | PRIMARY KEY |
| `patient_id` | uuid | NOT NULL |
| `provider_name` | string | NOT NULL |
| `policy_number` | string | NOT NULL |
| `group_number` | string | — |
| `effective_date` | date | — |
| `expiration_date` | date | — |
| `created_at` | timestamp | NOT NULL |
| `updated_at` | timestamp | NOT NULL |
| `version` | integer | NOT NULL |
| `owner_role` | string | NOT NULL |

**Relations:**
- → `Patient` (many-to-one) (FK: `patient_id`)

### `IoTDevice`

**Primary key:** device_id

| Field | Type | Constraints |
|-------|------|-------------|
| `device_id` | uuid | PRIMARY KEY |
| `device_type` | string | NOT NULL |
| `model` | string | — |
| `serial_number` | string | NOT NULL, UNIQUE |
| `patient_id` | uuid | — |
| `location` | string | — |
| `network_info` | jsonb | — |
| `status` | string | NOT NULL |
| `created_at` | timestamp | NOT NULL |
| `updated_at` | timestamp | NOT NULL |
| `deleted_at` | timestamp | — |
| `version` | integer | NOT NULL |
| `owner_role` | string | NOT NULL |

**Relations:**
- → `Patient` (many-to-one) (FK: `patient_id`)

### `LabResult`

**Primary key:** lab_result_id

| Field | Type | Constraints |
|-------|------|-------------|
| `lab_result_id` | uuid | PRIMARY KEY |
| `patient_id` | uuid | NOT NULL |
| `test_name` | string | NOT NULL |
| `result_value` | string | — |
| `units` | string | — |
| `reference_range` | string | — |
| `collection_date` | date | — |
| `result_date` | date | — |
| `status` | string | NOT NULL |
| `created_at` | timestamp | NOT NULL |
| `updated_at` | timestamp | NOT NULL |
| `version` | integer | NOT NULL |
| `owner_role` | string | NOT NULL |

**Relations:**
- → `Patient` (many-to-one) (FK: `patient_id`)

### `MedicalRecord`

**Primary key:** record_id

| Field | Type | Constraints |
|-------|------|-------------|
| `record_id` | uuid | PRIMARY KEY |
| `patient_id` | uuid | NOT NULL |
| `record_type` | string | NOT NULL |
| `content` | jsonb | — |
| `recorded_at` | timestamp | NOT NULL |
| `created_at` | timestamp | NOT NULL |
| `updated_at` | timestamp | NOT NULL |
| `deleted_at` | timestamp | — |
| `version` | integer | NOT NULL |
| `owner_role` | string | NOT NULL |

**Relations:**
- → `Patient` (many-to-one) (FK: `patient_id`)

### `Medication`

**Primary key:** medication_id

| Field | Type | Constraints |
|-------|------|-------------|
| `medication_id` | uuid | PRIMARY KEY |
| `name` | string | NOT NULL, UNIQUE |
| `description` | text | — |
| `dosage_forms` | array | — |
| `created_at` | timestamp | NOT NULL |
| `updated_at` | timestamp | NOT NULL |
| `version` | integer | NOT NULL |
| `owner_role` | string | NOT NULL |

### `Notification`

**Primary key:** notification_id

| Field | Type | Constraints |
|-------|------|-------------|
| `notification_id` | uuid | PRIMARY KEY |
| `user_id` | uuid | NOT NULL |
| `message` | string | NOT NULL |
| `type` | string | NOT NULL |
| `status` | string | NOT NULL |
| `created_at` | timestamp | NOT NULL |
| `read_at` | timestamp | — |
| `version` | integer | NOT NULL |
| `owner_role` | string | NOT NULL |

**Relations:**
- → `User` (many-to-one) (FK: `user_id`)

### `Patient`

**Primary key:** patient_id

| Field | Type | Constraints |
|-------|------|-------------|
| `patient_id` | uuid | PRIMARY KEY |
| `first_name` | string | NOT NULL |
| `last_name` | string | NOT NULL |
| `date_of_birth` | date | NOT NULL |
| `gender` | string | — |
| `contact_number` | string | ENCRYPTED_PII |
| `email` | string | ENCRYPTED_PII |
| `address` | string | ENCRYPTED_PII |
| `emergency_contact_name` | string | ENCRYPTED_PII |
| `emergency_contact_number` | string | ENCRYPTED_PII |
| `created_at` | timestamp | NOT NULL |
| `updated_at` | timestamp | NOT NULL |
| `deleted_at` | timestamp | — |
| `version` | integer | NOT NULL |
| `owner_role` | string | NOT NULL |

### `Prescription`

**Primary key:** prescription_id

| Field | Type | Constraints |
|-------|------|-------------|
| `prescription_id` | uuid | PRIMARY KEY |
| `patient_id` | uuid | NOT NULL |
| `medication_id` | uuid | NOT NULL |
| `dosage` | string | NOT NULL |
| `frequency` | string | NOT NULL |
| `duration` | string | — |
| `quantity` | integer | — |
| `refills` | integer | — |
| `notes` | text | — |
| `prescribing_doctor_id` | uuid | NOT NULL |
| `created_at` | timestamp | NOT NULL |
| `updated_at` | timestamp | NOT NULL |
| `deleted_at` | timestamp | — |
| `version` | integer | NOT NULL |
| `owner_role` | string | NOT NULL |

**Relations:**
- → `Patient` (many-to-one) (FK: `patient_id`)
- → `User` (many-to-one) (FK: `medication_id`)
- → `User` (many-to-one) (FK: `prescribing_doctor_id`)

### `ProcedureNote`

**Primary key:** procedure_note_id

| Field | Type | Constraints |
|-------|------|-------------|
| `procedure_note_id` | uuid | PRIMARY KEY |
| `patient_id` | uuid | NOT NULL |
| `procedure_code` | string | NOT NULL |
| `procedure_name` | string | — |
| `procedure_date` | timestamp | NOT NULL |
| `notes` | text | — |
| `provider_id` | uuid | NOT NULL |
| `created_at` | timestamp | NOT NULL |
| `updated_at` | timestamp | NOT NULL |
| `version` | integer | NOT NULL |
| `owner_role` | string | NOT NULL |

**Relations:**
- → `Patient` (many-to-one) (FK: `patient_id`)
- → `User` (many-to-one) (FK: `provider_id`)

### `SystemSetting`

**Primary key:** setting_id

| Field | Type | Constraints |
|-------|------|-------------|
| `setting_id` | uuid | PRIMARY KEY |
| `setting_key` | string | NOT NULL, UNIQUE |
| `setting_value` | string | NOT NULL |
| `description` | string | — |
| `created_at` | timestamp | NOT NULL |
| `updated_at` | timestamp | NOT NULL |
| `version` | integer | NOT NULL |
| `owner_role` | string | NOT NULL |

### `TelemedicineSession`

**Primary key:** session_id

| Field | Type | Constraints |
|-------|------|-------------|
| `session_id` | uuid | PRIMARY KEY |
| `patient_id` | uuid | NOT NULL |
| `doctor_id` | uuid | NOT NULL |
| `appointment_id` | uuid | — |
| `start_time` | timestamp | NOT NULL |
| `end_time` | timestamp | — |
| `meeting_link` | string | — |
| `status` | string | NOT NULL |
| `created_at` | timestamp | NOT NULL |
| `updated_at` | timestamp | NOT NULL |
| `deleted_at` | timestamp | — |
| `version` | integer | NOT NULL |
| `owner_role` | string | NOT NULL |

**Relations:**
- → `Patient` (many-to-one) (FK: `patient_id`)
- → `User` (many-to-one) (FK: `doctor_id`)
- → `Appointment` (one-to-one) (FK: `appointment_id`)

### `User`

**Primary key:** user_id

| Field | Type | Constraints |
|-------|------|-------------|
| `user_id` | uuid | PRIMARY KEY |
| `username` | string | NOT NULL, UNIQUE |
| `email` | string | NOT NULL, UNIQUE |
| `password_hash` | string | NOT NULL |
| `first_name` | string | — |
| `last_name` | string | — |
| `role` | string | NOT NULL |
| `created_at` | timestamp | NOT NULL |
| `updated_at` | timestamp | NOT NULL |
| `deleted_at` | timestamp | — |
| `version` | integer | NOT NULL |
| `owner_role` | string | NOT NULL |

### `UserRole`

**Primary key:** role_id

| Field | Type | Constraints |
|-------|------|-------------|
| `role_id` | uuid | PRIMARY KEY |
| `role_name` | string | NOT NULL, UNIQUE |
| `permissions` | array | NOT NULL |
| `created_at` | timestamp | NOT NULL |
| `updated_at` | timestamp | NOT NULL |
| `version` | integer | NOT NULL |
| `owner_role` | string | NOT NULL |

### `Visit`

**Primary key:** visit_id

| Field | Type | Constraints |
|-------|------|-------------|
| `visit_id` | uuid | PRIMARY KEY |
| `patient_id` | uuid | NOT NULL |
| `appointment_id` | uuid | — |
| `visit_type` | string | — |
| `visit_date` | timestamp | NOT NULL |
| `provider_id` | uuid | — |
| `reason_for_visit` | text | — |
| `status` | string | NOT NULL |
| `created_at` | timestamp | NOT NULL |
| `updated_at` | timestamp | NOT NULL |
| `version` | integer | NOT NULL |
| `owner_role` | string | NOT NULL |

**Relations:**
- → `Patient` (many-to-one) (FK: `patient_id`)
- → `Appointment` (one-to-one) (FK: `appointment_id`)
- → `User` (many-to-one) (FK: `provider_id`)

### `VitalSign`

**Primary key:** vitals_id

| Field | Type | Constraints |
|-------|------|-------------|
| `vitals_id` | uuid | PRIMARY KEY |
| `patient_id` | uuid | NOT NULL |
| `temperature` | object | — |
| `pulse` | object | — |
| `respiration_rate` | object | — |
| `blood_pressure` | object | — |
| `spo2` | object | — |
| `recorded_at` | timestamp | NOT NULL |
| `created_at` | timestamp | NOT NULL |
| `updated_at` | timestamp | NOT NULL |
| `version` | integer | NOT NULL |
| `owner_role` | string | NOT NULL |

**Relations:**
- → `Patient` (many-to-one) (FK: `patient_id`)

## 4. Development Tasks

> 72 task(s) defined.

### Documentation

- **task_docs**: Generate API and User Documentation (depends on: task_tests)

### Feature

- **task_api_system_config_get**: Implement GET /system/config API endpoint (depends on: task_db_setup, task_rbac_middleware) [stories: story_40290333]
- **task_api_system_config_put**: Implement PUT /system/config API endpoint (depends on: task_db_setup, task_rbac_middleware, task_audit_infra) [stories: story_40290333, story_87be569f, story_61a38149]
- **task_api_patient_search**: Implement GET /patients API endpoint (depends on: task_db_setup, task_rbac_middleware, task_pagination) [stories: story_65df5550, story_fea99219]
- **task_api_care_coordinator_patients_get**: Implement GET /care-coordinator/patients API endpoint (depends on: task_db_setup, task_rbac_middleware, task_pagination) [stories: story_65df5550]
- **task_api_patient_create**: Implement POST /patients API endpoint (depends on: task_db_setup, task_rbac_middleware, task_encryption, task_audit_infra) [stories: story_e0a1b2c3d4]
- **task_api_patient_update**: Implement PUT /patients/{patientId} API endpoint (depends on: task_db_setup, task_rbac_middleware, task_encryption, task_audit_infra) [stories: story_e0a1b2c3d4]
- **task_api_patient_delete**: Implement DELETE /patients/{patientId} API endpoint (depends on: task_db_setup, task_rbac_middleware, task_audit_infra) [stories: story_e0a1b2c3d4]
- **task_api_vitals_post**: Implement POST /patients/{patientId}/vitals API endpoint (depends on: task_db_setup, task_rbac_middleware, task_audit_infra) [stories: story_3a532365]
- **task_api_vitals_schema_get**: Implement GET /patients/{patientId}/vitals/schema API endpoint (depends on: task_db_setup, task_rbac_middleware) [stories: story_3a532365]
- **task_api_medical_record_create**: Implement POST /patients/{patientId}/records API endpoint (depends on: task_db_setup, task_rbac_middleware, task_audit_infra, task_encryption) [stories: story_9b1811e8]
- **task_api_medical_records_get**: Implement GET /patients/{patientId}/records API endpoint (depends on: task_db_setup, task_rbac_middleware, task_pagination, task_encryption) [stories: story_9b1811e8, story_4ce1fa17]
- **task_api_medical_record_update**: Implement PUT /patients/{patientId}/records/{recordId} API endpoint (depends on: task_db_setup, task_rbac_middleware, task_audit_infra, task_encryption) [stories: story_9b1811e8]
- **task_api_allergy_create**: Implement POST /patients/{patientId}/allergies API endpoint (depends on: task_db_setup, task_rbac_middleware, task_audit_infra, task_encryption) [stories: story_9d951800]
- **task_api_allergy_get**: Implement GET /patients/{patientId}/allergies API endpoint (depends on: task_db_setup, task_rbac_middleware, task_encryption) [stories: story_9d951800]
- **task_api_allergy_update**: Implement PUT /patients/{patientId}/allergies/{allergyId} API endpoint (depends on: task_db_setup, task_rbac_middleware, task_audit_infra, task_encryption) [stories: story_9d951800]
- **task_api_role_create**: Implement POST /admin/roles API endpoint (depends on: task_db_setup, task_rbac_middleware, task_audit_infra) [stories: story_32b726f2]
- **task_api_roles_get**: Implement GET /admin/roles API endpoint (depends on: task_db_setup, task_rbac_middleware, task_pagination) [stories: story_32b726f2]
- **task_api_role_update**: Implement PUT /admin/roles/{roleId} API endpoint (depends on: task_db_setup, task_rbac_middleware, task_audit_infra) [stories: story_32b726f2]
- **task_api_role_delete**: Implement DELETE /admin/roles/{roleId} API endpoint (depends on: task_db_setup, task_rbac_middleware, task_audit_infra) [stories: story_32b726f2]
- **task_api_iot_devices_status_get**: Implement GET /iot/devices/status API endpoint (depends on: task_db_setup, task_rbac_middleware, task_pagination) [stories: story_3408b520]
- **task_api_iot_device_create**: Implement POST /iot/devices API endpoint (depends on: task_db_setup, task_rbac_middleware, task_audit_infra) [stories: story_a98f449c]
- **task_api_iot_devices_get**: Implement GET /iot/devices API endpoint (depends on: task_db_setup, task_rbac_middleware, task_pagination) [stories: story_a98f449c]
- **task_api_iot_device_update**: Implement PUT /iot/devices/{deviceId} API endpoint (depends on: task_db_setup, task_rbac_middleware, task_audit_infra) [stories: story_a98f449c]
- **task_api_iot_device_delete**: Implement DELETE /iot/devices/{deviceId} API endpoint (depends on: task_db_setup, task_rbac_middleware, task_audit_infra) [stories: story_a98f449c]
- **task_api_iot_diagnostics_post**: Implement POST /iot/devices/{deviceId}/diagnostics API endpoint (depends on: task_db_setup, task_rbac_middleware, task_audit_infra) [stories: story_0a41cdcb]
- **task_api_iot_troubleshoot_post**: Implement POST /iot/devices/{deviceId}/troubleshoot API endpoint (depends on: task_db_setup, task_rbac_middleware, task_audit_infra) [stories: story_0a41cdcb]
- **task_api_appointment_create**: Implement POST /appointments API endpoint (depends on: task_db_setup, task_rbac_middleware, task_audit_infra) [stories: story_fea99219]
- **task_api_appointments_get**: Implement GET /appointments API endpoint (depends on: task_db_setup, task_rbac_middleware, task_pagination) [stories: story_4b19640f]
- **task_api_appointment_update**: Implement PUT /appointments/{appointmentId} API endpoint (depends on: task_db_setup, task_rbac_middleware, task_audit_infra) [stories: story_fea99219]
- **task_api_appointment_delete**: Implement DELETE /appointments/{appointmentId} API endpoint (depends on: task_db_setup, task_rbac_middleware, task_audit_infra) [stories: story_fea99219]
- **task_api_block_time_post**: Implement POST /schedule/block-time API endpoint (depends on: task_db_setup, task_rbac_middleware, task_audit_infra) [stories: story_b2521f09]
- **task_api_schedule_get**: Implement GET /schedule API endpoint (depends on: task_db_setup, task_rbac_middleware) [stories: story_4b19640f]
- **task_api_patient_profile_get**: Implement GET /patients/{patientId}/profile API endpoint (depends on: task_db_setup, task_rbac_middleware, task_encryption) [stories: story_231d85a3]
- **task_api_patient_profile_update**: Implement PUT /patients/{patientId}/profile API endpoint (depends on: task_db_setup, task_rbac_middleware, task_audit_infra, task_encryption) [stories: story_231d85a3]
- **task_api_patient_preferences_update**: Implement PUT /patients/{patientId}/preferences API endpoint (depends on: task_db_setup, task_rbac_middleware, task_audit_infra, task_encryption) [stories: story_66d9ec68]
- **task_api_patient_insurance_update**: Implement PUT /patients/{patientId}/insurance API endpoint (depends on: task_db_setup, task_rbac_middleware, task_audit_infra, task_encryption) [stories: story_708bd586]
- **task_api_lab_results_get**: Implement GET /patients/{patientId}/lab-results API endpoint (depends on: task_db_setup, task_rbac_middleware, task_pagination, task_encryption) [stories: story_0f315a38]
- **task_api_visit_history_get**: Implement GET /patients/{patientId}/visit-history API endpoint (depends on: task_db_setup, task_rbac_middleware, task_pagination, task_encryption) [stories: story_05bf4271]
- **task_api_prescription_create**: Implement POST /patients/{patientId}/prescriptions API endpoint (depends on: task_db_setup, task_rbac_middleware, task_audit_infra) [stories: story_773fc722]
- **task_api_prescriptions_get**: Implement GET /patients/{patientId}/prescriptions API endpoint (depends on: task_db_setup, task_rbac_middleware, task_pagination, task_encryption) [stories: story_773fc722]
- **task_api_medication_search**: Implement GET /medications API endpoint (depends on: task_db_setup, task_rbac_middleware, task_pagination) [stories: story_773fc722]
- **task_api_telemedicine_session_create**: Implement POST /telemedicine/consultations API endpoint (depends on: task_db_setup, task_rbac_middleware, task_audit_infra) [stories: story_f5510348]
- **task_api_telemedicine_notes_save**: Implement POST /telemedicine/consultations/{consultationId}/notes API endpoint (depends on: task_db_setup, task_rbac_middleware, task_audit_infra) [stories: story_f5510348]
- **task_api_telemedicine_session_end**: Implement POST /telemedicine/consultations/{consultationId}/end API endpoint (depends on: task_db_setup, task_rbac_middleware, task_audit_infra) [stories: story_f5510348]
- **task_api_audit_logs_get**: Implement GET /auditor/logs API endpoint (depends on: task_db_setup, task_rbac_middleware, task_pagination) [stories: story_87be569f]
- **task_api_audit_logs_verify_get**: Implement GET /auditor/logs/verify API endpoint (depends on: task_db_setup, task_rbac_middleware)
- **task_api_audit_logs_export_get**: Implement GET /auditor/logs/export API endpoint (depends on: task_db_setup, task_rbac_middleware, task_compliance)
- **task_ui_admin_config**: Develop Admin System Configuration UI (depends on: task_api_system_config_get, task_api_system_config_put) [stories: story_40290333]
- **task_ui_care_coordinator_patient_list**: Develop Care Coordinator Patient List UI (depends on: task_api_care_coordinator_patients_get, task_api_patient_search) [stories: story_65df5550]
- **task_ui_vitals_input**: Develop Clinical Recording - Vitals Input UI (depends on: task_api_vitals_post, task_api_vitals_schema_get) [stories: story_3a532365]
- **task_ui_telemedicine_consultation**: Develop Telemedicine Consultation UI (depends on: task_api_telemedicine_session_create, task_api_telemedicine_notes_save, task_api_telemedicine_session_end) [stories: story_f5510348]
- **task_ui_doctor_patient_record_management**: Develop Doctor Patient Record Management UI (depends on: task_api_medical_record_get, task_api_medical_record_update, task_api_allergy_get, task_api_allergy_create) [stories: story_9b1811e8, story_9d951800]
- **task_ui_admin_user_roles**: Develop Admin User Roles Configuration UI (depends on: task_api_roles_get, task_api_role_create, task_api_role_update) [stories: story_32b726f2]
- **task_ui_iot_device_monitoring**: Develop IoT Device Technician Device Monitoring UI (depends on: task_api_iot_devices_status_get) [stories: story_3408b520]
- **task_ui_nurse_appointment_management**: Develop Nurse Appointment Management UI (depends on: task_api_appointment_create, task_api_appointment_update, task_api_appointment_delete, task_api_patient_search) [stories: story_fea99219]
- **task_ui_patient_profile_management**: Develop Patient Profile Management UI (depends on: task_api_patient_profile_get, task_api_patient_profile_update, task_api_patient_preferences_update, task_api_patient_insurance_update) [stories: story_231d85a3, story_66d9ec68, story_708bd586]
- **task_ui_patient_view_medical_records**: Develop Patient View Medical Records UI (depends on: task_api_medical_records_get, task_api_lab_results_get, task_api_visit_history_get) [stories: story_4ce1fa17, story_0f315a38, story_05bf4271]
- **task_ui_doctor_prescription_management**: Develop Doctor Prescription Management UI (depends on: task_api_prescription_create, task_api_prescriptions_get, task_api_medication_search) [stories: story_773fc722]
- **task_ui_auditor_log_review**: Develop Auditor Log Review UI (depends on: task_api_audit_logs_get) [stories: story_87be569f]

### Infrastructure

- **task_db_setup**: Database Setup
- **task_rbac_middleware**: Implement RBAC Middleware (depends on: task_db_setup)
- **task_encryption**: Implement Field-Level Encryption (depends on: task_db_setup)
- **task_secrets_management**: Implement Secrets Management (Vault Integration) (depends on: task_db_setup)
- **task_audit_infra**: Implement Audit Log Infrastructure (depends on: task_db_setup)
- **task_pagination**: Implement Cursor-Based Pagination Framework (depends on: task_db_setup)
- **task_error_middleware**: Implement Centralized Error Middleware (depends on: task_db_setup)
- **task_api_gateway**: Implement API Gateway (CORS, Versioning) (depends on: task_db_setup)
- **task_rate_limiting**: Implement Rate Limiting (depends on: task_db_setup)
- **task_caching**: Implement Caching Strategy (Redis) (depends on: task_db_setup)
- **task_compliance**: Implement Compliance Controls (Data Retention, Archival) (depends on: task_db_setup)

### Testing

- **task_tests**: Implement Unit, Integration, and E2E Tests (depends on: task_ui_auditor_log_review)

## 5. Non-Functional Requirements

- Security: Implement robust authentication and authorization mechanisms, encrypt sensitive data at rest and in transit, and conduct regular security audits.
- Performance: Optimize database queries, implement caching strategies, and ensure efficient API response times to handle peak loads.
- Auditability: Maintain comprehensive, tamper-evident audit logs for all critical actions and access events.
- Error Handling: Implement a centralized error handling middleware to provide consistent and informative error responses to clients.
- Data Protection: Enforce strict data privacy policies, including field-level encryption and role-based access controls, compliant with HIPAA.
- Concurrency: Utilize optimistic locking for concurrent updates and implement resource-level locking for critical time-slot resources.
- Secrets Management: Securely manage all sensitive credentials and API keys using a dedicated secrets management system.
- Compliance: Adhere to all relevant healthcare regulations (HIPAA), implement data retention policies, and ensure secure data archival.
- Availability: Design for high availability with redundancy and automated failover mechanisms to ensure 24/7 operation.
- Scalability: Ensure the system can scale horizontally to accommodate increasing user load and data volume.

### Audit

**Maintain a complete and tamper-evident audit trail of all significant system activities.**
  - Implement tamper-proof hash chaining for audit log entries.
  - Provide an integrity verification endpoint (GET /audit-logs/verify) for auditors.
  - Standardize audit event taxonomy with clear resource and action names.

### Compliance

**Adhere to healthcare regulations (HIPAA) and data lifecycle management policies.**
  - Implement a data retention scheduler to enforce data lifecycle policies.
  - Define procedures for secure archival of data in encrypted cold storage.
  - Implement log export signing using SHA-256 with RSA for tamper-evident evidence.

### Concurrency

**Manage concurrent access to resources safely and prevent data corruption.**
  - Implement optimistic locking using a version field on critical data models.
  - Implement resource-level locking for time-slot resources to prevent double-booking.
  - Handle race conditions gracefully in API endpoints.

### Data Protection

**Ensure confidentiality and integrity of sensitive patient data.**
  - Map sensitive PII/PHI fields for field-level encryption.
  - Define a key rotation policy for encryption keys.
  - Implement strict role-based access controls (RBAC) to limit data exposure.

### Error Handling

**Provide clear, consistent, and actionable error feedback to users and downstream systems.**
  - Implement a centralized error handling middleware with a standard error envelope.
  - Include correlation IDs in all error responses for easier debugging.
  - Define specific error codes for common issues (e.g., validation errors, resource not found, permission denied).

### Performance

**Ensure responsive user experience and efficient system operation under peak load.**
  - Implement caching strategies for frequently accessed data using Redis.
  - Optimize database queries and indexing for common access patterns.
  - Set performance targets for API response times (e.g., P95 < 200ms).

### Secrets Management

**Securely store and manage all sensitive credentials and keys.**
  - Integrate with a secrets management solution (e.g., HashiCorp Vault).
  - Utilize environment variable injection for secrets in deployment.
  - Schedule automatic rotation for API keys and database credentials.

### Security

**Protect sensitive health information (PHI) and prevent unauthorized access.**
  - Implement multi-factor authentication (MFA) for all administrative and privileged user accounts.
  - Define a token refresh strategy to ensure secure session management.
  - Establish a robust key management policy for encryption keys, including rotation and secure storage.
  - Conduct regular vulnerability scanning and penetration testing.

## 6. UI Contracts (Screen → API Mapping)

> 12 contract(s) defined.

### Admin System Configuration Screen

**Stories:** story_40290333

**Permissions:** Admin

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/api/v1/system/config` | Fetch current system configuration settings. |
| `PUT` | `/api/v1/system/config` | Update system configuration settings. |

**Audit events:** system_config_viewed, system_config_updated, rbac.permission_denied

### Admin User Roles Configuration Screen

**Stories:** story_32b726f2

**Permissions:** Admin

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/api/v1/admin/roles` | Fetch all user roles and their permissions. |
| `POST` | `/api/v1/admin/roles` | Create a new user role. |
| `PUT` | `/api/v1/admin/roles/{roleId}` | Update an existing user role and its permissions. |

**Audit events:** user_role_viewed, user_role_created, user_role_updated, rbac.permission_denied

### Auditor Log Review Screen

**Stories:** story_87be569f

**Permissions:** Auditor

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/api/v1/auditor/logs` | Retrieve audit logs with filtering options. |
| `GET` | `/api/v1/auditor/logs/export` | Export audit logs in a specified format. |

**Audit events:** audit_logs_viewed, audit_logs_exported, rbac.permission_denied

### Care Coordinator Patient List Screen

**Stories:** story_65df5550

**Permissions:** Care Coordinator

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/api/v1/care-coordinator/patients` | Fetch list of patients assigned to the care coordinator. |
| `GET` | `/api/v1/patients?search=<query>` | Search for patients by name or ID. |

**Audit events:** patient_list_viewed, patient_search_performed, rbac.permission_denied

### Clinical Recording - Vitals Input Screen

**Stories:** story_3a532365

**Permissions:** Nurse

| Method | Path | Purpose |
|--------|------|---------|
| `POST` | `/api/v1/patients/{patientId}/vitals` | Record patient vital signs. |
| `GET` | `/api/v1/patients/{patientId}/vitals/schema` | Fetch schema for vital signs input fields and validation rules. |

**Audit events:** patient_vitals_recorded, rbac.permission_denied

### Doctor Patient Record Management Screen

**Stories:** story_9b1811e8, story_9d951800

**Permissions:** Doctor

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/api/v1/patients/{patientId}/records` | Fetch patient's medical record. |
| `PUT` | `/api/v1/patients/{patientId}/records/{recordId}` | Update patient's medical record entries (diagnoses, notes, etc.). |
| `POST` | `/api/v1/patients/{patientId}/allergies` | Add a new allergy for the patient. |

**Audit events:** patient_record_viewed, patient_record_updated, patient_allergy_added, rbac.permission_denied

### Doctor Prescription Management Screen

**Stories:** story_773fc722

**Permissions:** Doctor

| Method | Path | Purpose |
|--------|------|---------|
| `POST` | `/api/v1/patients/{patientId}/prescriptions` | Create a new prescription for a patient. |
| `GET` | `/api/v1/patients/{patientId}/prescriptions` | Fetch patient's prescription history. |
| `GET` | `/api/v1/medications?search=<query>` | Search for available medications. |

**Audit events:** patient_prescription_created, patient_prescription_history_viewed, medication_searched, rbac.permission_denied

### IoT Device Technician Device Monitoring Screen

**Stories:** story_3408b520

**Permissions:** IoT Device Technician

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/api/v1/iot/devices/status` | Retrieve real-time status of all IoT devices. |
| `GET` | `/api/v1/iot/devices?filter=<criteria>` | Filter and search IoT devices based on various criteria. |

**Audit events:** iot_device_status_viewed, iot_device_filtered, rbac.permission_denied

### Nurse Appointment Management Screen

**Stories:** story_fea99219

**Permissions:** Nurse

| Method | Path | Purpose |
|--------|------|---------|
| `POST` | `/api/v1/appointments` | Book a new patient appointment. |
| `PUT` | `/api/v1/appointments/{appointmentId}` | Reschedule or update an existing appointment. |
| `DELETE` | `/api/v1/appointments/{appointmentId}` | Cancel an existing appointment. |
| `GET` | `/api/v1/patients?search=<query>` | Search for patients by name or ID. |

**Audit events:** appointment_booked, appointment_rescheduled, appointment_cancelled, rbac.permission_denied

### Patient Profile Management Screen

**Stories:** story_231d85a3, story_66d9ec68, story_708bd586

**Permissions:** Patient

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/api/v1/patients/{patientId}/profile` | Fetch patient's profile information. |
| `PUT` | `/api/v1/patients/{patientId}/profile` | Update patient's profile information (contact, insurance). |
| `PUT` | `/api/v1/patients/{patientId}/preferences` | Update patient's communication preferences. |

**Audit events:** patient_profile_viewed, patient_profile_updated, patient_preferences_updated, rbac.permission_denied

### Patient View Medical Records Screen

**Stories:** story_4ce1fa17, story_0f315a38, story_05bf4271

**Permissions:** Patient

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/api/v1/patients/{patientId}/medical-records` | Fetch patient's medical records. |
| `GET` | `/api/v1/patients/{patientId}/lab-results` | Fetch patient's lab results. |
| `GET` | `/api/v1/patients/{patientId}/visit-history` | Fetch patient's visit history. |

**Audit events:** patient_medical_records_viewed, patient_lab_results_viewed, patient_visit_history_viewed, rbac.permission_denied

### Telemedicine Consultation Screen

**Stories:** story_f5510348

**Permissions:** Doctor, Patient

| Method | Path | Purpose |
|--------|------|---------|
| `POST` | `/api/v1/telemedicine/consultations/{consultationId}/notes` | Save consultation notes for a telemedicine session. |
| `POST` | `/api/v1/telemedicine/consultations/{consultationId}/end` | End a telemedicine consultation. |

**Audit events:** telemedicine_consultation_notes_saved, telemedicine_consultation_ended, rbac.permission_denied

## 7. Error Envelope

Standard API error response template:

```json
{
  "success_response": {
    "data": "object"
  },
  "error_response": {
    "code": "string",
    "message": "string",
    "details": "array",
    "correlation_id": "string"
  }
}
```

## 8. Deployment Notes

- Architecture: Modular Monolith - single FastAPI service with domain-level separation.
- Database: PostgreSQL, with schema potentially partitioned by domain for logical isolation.
- Authentication: JWT-based authentication with refresh tokens.
- CI/CD: Automated pipelines for build, test, and deployment to staging and production environments.
- Monitoring: Prometheus and Grafana for metrics collection and dashboarding, ELK stack for log aggregation and analysis.
- Caching: Redis for caching frequently accessed data and session information.
- Disaster Recovery: Regular automated backups with tested restore procedures. Defined RPO/RTO targets.
