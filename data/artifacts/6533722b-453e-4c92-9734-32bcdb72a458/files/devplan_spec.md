# Development Plan (Draft)

> Auto-generated from the Lead Developer agent output.
> Intended as a starting point for the development team.

## 1. Architecture Notes

- Service Boundary Definitions: The system will be designed as a modular monolith, with clear separation of concerns for core domains such as Appointments, Billing, EHR, Telemedicine, and IoT Device Management within a single FastAPI service.
- Domain-Driven Separation: Domain modules will be organized logically within the application. For example, 'appointments' will contain all related models, endpoints, and business logic for scheduling and managing appointments.
- Database Isolation Policy: A single PostgreSQL database will be used. Schema-level isolation might be considered for future modularity, but for a modular monolith, a shared schema with clear table ownership by module is preferred.
- API Versioning Strategy: All API endpoints will be prefixed with '/api/v1/', ensuring backward compatibility and allowing for future versioning.
- Audit Event Taxonomy: Standardized action names will be used: {resource}.created, {resource}.updated, {resource}.deleted, {resource}.viewed, auth.login, auth.logout, rbac.permission_denied, audit.integrity_check. Examples: 'appointment.created', 'patient.viewed'.
- Audit Log Block Signing Strategy: Audit logs will be segmented daily. Blocks of logs will be signed using RSA-2048 keys managed via a secrets vault. Public keys will be published for verification. SHA-256 will be used as the hashing algorithm.

## 2. API Endpoints

> 59 endpoint(s) defined.

### Resource: `analytics`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/analytics/dashboard` | Retrieve data for the analytics dashboard. | Admin, Auditor |

**`GET /api/v1/analytics/dashboard` schemas:**

Request:
```json
  "end_date": "datetime"
  "metrics": "array"
  "start_date": "datetime"
```

Response:
```json
  "dashboard_data": "object"
```

### Resource: `appointments`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `DELETE` | `/api/v1/appointments/{id}/cancel` | Cancel an existing appointment. | Patient, Care Coordinator |
| `GET` | `/api/v1/patients/appointments` | Retrieve a list of the patient's appointments. | Patient, Care Coordinator |
| `POST` | `/api/v1/appointments` | Book a new appointment for the patient. | Patient |
| `POST` | `/api/v1/appointments/schedule` | Schedule a new appointment for a patient. | Care Coordinator |
| `PUT` | `/api/v1/appointments/{id}/reschedule` | Reschedule an existing appointment. | Patient, Care Coordinator |

**`POST /api/v1/appointments/schedule` schemas:**

Request:
```json
  "idempotency_key": "string"
  "patient_id": "string"
  "provider_id": "string"
  "reason": "string"
  "slot_id": "string"
```

Response:
```json
  "appointment_id": "string"
  "scheduled_time": "datetime"
  "status": "string"
```

**`GET /api/v1/patients/appointments` schemas:**

Request:
```json
  "access_reason": "string"
  "cursor": "string"
  "filter": "object"
  "limit": "integer"
```

Response:
```json
  "appointments": "array"
  "next_cursor": "string"
```

**`PUT /api/v1/appointments/{id}/reschedule` schemas:**

Request:
```json
  "idempotency_key": "string"
  "new_slot_id": "string"
  "version": "integer"
```

Response:
```json
  "message": "string"
  "new_appointment_time": "datetime"
```

**`DELETE /api/v1/appointments/{id}/cancel` schemas:**

Request:
```json
  "idempotency_key": "string"
  "reason": "string"
  "version": "integer"
```

Response:
```json
  "message": "string"
  "status": "string"
```

**`POST /api/v1/appointments` schemas:**

Request:
```json
  "idempotency_key": "string"
  "provider_id": "string"
  "reason": "string"
  "slot_id": "string"
```

Response:
```json
  "appointment_id": "string"
  "scheduled_time": "datetime"
  "status": "string"
```

### Resource: `auditlogs`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/auditlogs` | Retrieve and filter audit logs. | Auditor |
| `GET` | `/api/v1/auditlogs/export` | Export audit logs in a specified format. | Auditor |
| `GET` | `/api/v1/auditlogs/verify` | Verify the integrity of audit logs. | Auditor |

**`GET /api/v1/auditlogs` schemas:**

Request:
```json
  "cursor": "string"
  "filter": "object"
  "from_datetime": "datetime"
  "limit": "integer"
  "sort": "string"
  "to_datetime": "datetime"
```

Response:
```json
  "logs": "array"
  "next_cursor": "string"
```

**`GET /api/v1/auditlogs/export` schemas:**

Request:
```json
  "format": "string"
  "from_datetime": "datetime"
  "to_datetime": "datetime"
```

Response:
```json
  "file_content": "string"
```

**`GET /api/v1/auditlogs/verify` schemas:**

Request:
```json
  "from_datetime": "datetime"
  "to_datetime": "datetime"
```

Response:
```json
  "first_broken_index": "integer"
  "integrity_status": "string"
```

### Resource: `careplans`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/patients/{id}/careplan` | Retrieve a specific patient's care plan. | Care Coordinator, Doctor, Nurse |
| `PUT` | `/api/v1/careplans/{id}` | Update an existing care plan. | Care Coordinator |

**`GET /api/v1/patients/{id}/careplan` schemas:**

Request:
```json
  "access_reason": "string"
```

Response:
```json
  "care_plan": "object"
```

**`PUT /api/v1/careplans/{id}` schemas:**

Request:
```json
  "goals": "array"
  "interventions": "array"
  "version": "integer"
```

Response:
```json
  "message": "string"
  "updated_care_plan": "object"
```

### Resource: `clinicalnotes`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/patients/{id}/clinicalnotes/{note_id}` | Retrieve a specific clinical note. | Doctor, Nurse, Care Coordinator |
| `POST` | `/api/v1/patients/{id}/clinicalnotes` | Create a new clinical note for a patient. | Doctor |

**`POST /api/v1/patients/{id}/clinicalnotes` schemas:**

Request:
```json
  "assessment": "string"
  "note_text": "string"
  "plan": "string"
```

Response:
```json
  "created_at": "datetime"
  "note_id": "string"
```

**`GET /api/v1/patients/{id}/clinicalnotes/{note_id}` schemas:**

Request:
```json
  "access_reason": "string"
```

Response:
```json
  "note": "object"
```

### Resource: `consultations`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/consultations/{id}/status` | Check the status of a video consultation. | Patient, Doctor |
| `POST` | `/api/v1/consultations/video/end` | End a video consultation session. | Doctor, Patient |
| `POST` | `/api/v1/consultations/video/join` | Join a scheduled video consultation session. | Patient |
| `POST` | `/api/v1/consultations/video/start` | Initiate or join a video consultation session. | Doctor, Patient |

**`POST /api/v1/consultations/video/start` schemas:**

Request:
```json
  "appointment_id": "string"
  "consultation_token": "string"
```

Response:
```json
  "session_id": "string"
  "webrtc_url": "string"
```

**`POST /api/v1/consultations/video/end` schemas:**

Request:
```json
  "session_id": "string"
```

Response:
```json
  "message": "string"
```

**`POST /api/v1/consultations/video/join` schemas:**

Request:
```json
  "consultation_token": "string"
  "session_id": "string"
```

Response:
```json
  "message": "string"
  "webrtc_url": "string"
```

**`GET /api/v1/consultations/{id}/status` schemas:**

Response:
```json
  "participants": "array"
  "status": "string"
```

### Resource: `devices`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/devices/{id}/status` | Check the connection status of a monitoring device. | Patient, Nurse, Care Coordinator |
| `POST` | `/api/v1/devices/{id}/setup` | Initiate and complete the setup process for a monitoring device. | Patient |

**`POST /api/v1/devices/{id}/setup` schemas:**

Request:
```json
  "device_type": "string"
  "idempotency_key": "string"
  "pairing_code": "string"
```

Response:
```json
  "message": "string"
  "status": "string"
```

**`GET /api/v1/devices/{id}/status` schemas:**

Response:
```json
  "last_sync": "datetime"
  "status": "string"
```

### Resource: `integrations`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/integrations` | Retrieve a list of configured third-party integrations. | Admin |
| `POST` | `/api/v1/integrations` | Configure a new third-party integration. | Admin |
| `POST` | `/api/v1/integrations/{id}/test` | Test the connection and functionality of an integration. | Admin |
| `PUT` | `/api/v1/integrations/{id}` | Update an existing third-party integration configuration. | Admin |

**`GET /api/v1/integrations` schemas:**

Response:
```json
  "integrations": "array"
```

**`POST /api/v1/integrations` schemas:**

Request:
```json
  "api_key": "string"
  "api_secret": "string"
  "base_url": "string"
  "idempotency_key": "string"
  "protocol": "string"
  "service_name": "string"
```

Response:
```json
  "integration_id": "string"
  "status": "string"
```

**`PUT /api/v1/integrations/{id}` schemas:**

Request:
```json
  "api_key": "string"
  "api_secret": "string"
  "base_url": "string"
  "idempotency_key": "string"
  "is_active": "boolean"
  "version": "integer"
```

Response:
```json
  "message": "string"
  "updated_at": "datetime"
```

**`POST /api/v1/integrations/{id}/test` schemas:**

Response:
```json
  "message": "string"
  "test_result": "string"
```

### Resource: `invoices`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/invoices/{id}` | Retrieve detailed information for a specific invoice. | Patient, Admin |
| `GET` | `/api/v1/patients/me/invoices` | Retrieve a list of the patient's invoices. | Patient |

**`GET /api/v1/patients/me/invoices` schemas:**

Request:
```json
  "access_reason": "string"
  "cursor": "string"
  "limit": "integer"
  "status": "string"
```

Response:
```json
  "invoices": "array"
  "next_cursor": "string"
```

**`GET /api/v1/invoices/{id}` schemas:**

Request:
```json
  "access_reason": "string"
```

Response:
```json
  "invoice_details": "object"
```

### Resource: `iot_devices`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/iot/devices/{id}/config` | Retrieve configuration details for a device. | IoT Device Technician, Admin |
| `POST` | `/api/v1/iot/devices/configure` | Configure settings for a new IoT device. | IoT Device Technician |
| `POST` | `/api/v1/iot/devices/{id}/diagnose` | Initiate diagnostic tests on an IoT device. | IoT Device Technician |
| `POST` | `/api/v1/iot/devices/{id}/repair` | Perform repair actions on a faulty IoT device. | IoT Device Technician |

**`POST /api/v1/iot/devices/configure` schemas:**

Request:
```json
  "device_id": "string"
  "network_settings": "object"
  "patient_id": "string"
```

Response:
```json
  "message": "string"
  "status": "string"
```

**`GET /api/v1/iot/devices/{id}/config` schemas:**

Response:
```json
  "configuration": "object"
```

**`POST /api/v1/iot/devices/{id}/diagnose` schemas:**

Response:
```json
  "status": "string"
  "test_id": "string"
```

**`POST /api/v1/iot/devices/{id}/repair` schemas:**

Request:
```json
  "notes": "string"
  "repair_action": "string"
```

Response:
```json
  "message": "string"
  "status": "string"
```

### Resource: `onboarding`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `POST` | `/api/v1/onboarding/patient` | Submit onboarding information for a new patient. | Patient |
| `POST` | `/api/v1/onboarding/verify` | Verify patient identity during onboarding. | Patient |

**`POST /api/v1/onboarding/patient` schemas:**

Request:
```json
  "address": "object"
  "date_of_birth": "date"
  "email": "string"
  "full_name": "string"
  "idempotency_key": "string"
  "password": "string"
  "phone_number": "string"
```

Response:
```json
  "onboarding_id": "string"
  "status": "string"
```

**`POST /api/v1/onboarding/verify` schemas:**

Request:
```json
  "idempotency_key": "string"
  "onboarding_id": "string"
  "verification_code": "string"
```

Response:
```json
  "message": "string"
  "status": "string"
  "user_id": "string"
```

### Resource: `patients`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/patients/me/records` | Retrieve the patient's medical records. | Patient |
| `GET` | `/api/v1/patients/profile` | Retrieve the patient's profile information. | Patient |
| `GET` | `/api/v1/patients/{id}/records` | Retrieve detailed medical records for a patient. | Doctor, Nurse, Patient |
| `GET` | `/api/v1/patients/{id}/vitals` | Retrieve real-time and historical vital signs for a patient. | Nurse, Doctor, Patient |
| `POST` | `/api/v1/patients/{id}/medications/administer` | Record the administration of a medication to a patient. | Nurse |
| `POST` | `/api/v1/patients/{id}/vitals` | Log manual vital sign entries for a patient. | Nurse |
| `PUT` | `/api/v1/patients/profile` | Update the patient's profile information. | Patient |
| `PUT` | `/api/v1/patients/{id}/records` | Update patient medical record information. | Doctor, Nurse |

**`GET /api/v1/patients/{id}/records` schemas:**

Request:
```json
  "access_reason": "string"
```

Response:
```json
  "medical_records": "object"
```

**`PUT /api/v1/patients/{id}/records` schemas:**

Request:
```json
  "allergies": "array"
  "diagnoses": "array"
  "notes": "string"
  "version": "integer"
```

Response:
```json
  "message": "string"
  "updated_at": "datetime"
```

**`POST /api/v1/patients/{id}/medications/administer` schemas:**

Request:
```json
  "administration_time": "datetime"
  "idempotency_key": "string"
  "notes": "string"
  "prescription_id": "string"
```

Response:
```json
  "administration_record_id": "string"
  "message": "string"
```

**`GET /api/v1/patients/{id}/vitals` schemas:**

Request:
```json
  "access_reason": "string"
  "from_datetime": "datetime"
  "to_datetime": "datetime"
```

Response:
```json
  "vitals": "array"
```

**`POST /api/v1/patients/{id}/vitals` schemas:**

Request:
```json
  "blood_pressure_diastolic": "integer"
  "blood_pressure_systolic": "integer"
  "heart_rate": "integer"
  "idempotency_key": "string"
  "oxygen_saturation": "integer"
  "recorded_at": "datetime"
  "respiratory_rate": "integer"
  "temperature": "float"
```

Response:
```json
  "recorded_at": "datetime"
  "vital_sign_id": "string"
```

**`GET /api/v1/patients/profile` schemas:**

Request:
```json
  "access_reason": "string"
```

Response:
```json
  "profile": "object"
```

**`PUT /api/v1/patients/profile` schemas:**

Request:
```json
  "address": "object"
  "date_of_birth": "date"
  "email": "string"
  "first_name": "string"
  "gender": "string"
  "idempotency_key": "string"
  "last_name": "string"
  "phone_number": "string"
  "version": "integer"
```

Response:
```json
  "message": "string"
  "updated_at": "datetime"
```

**`GET /api/v1/patients/me/records` schemas:**

Request:
```json
  "access_reason": "string"
```

Response:
```json
  "medical_records": "object"
```

### Resource: `payments`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `POST` | `/api/v1/payments` | Process a payment for an invoice. | Patient |

**`POST /api/v1/payments` schemas:**

Request:
```json
  "amount": "float"
  "idempotency_key": "string"
  "invoice_id": "string"
  "payment_method_token": "string"
```

Response:
```json
  "payment_id": "string"
  "status": "string"
  "transaction_id": "string"
```

### Resource: `prescriptions`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/prescriptions/queue` | Retrieve pending prescriptions for fulfillment. | Doctor |
| `POST` | `/api/v1/prescriptions` | Create a new prescription for a patient. | Doctor |
| `PUT` | `/api/v1/prescriptions/{id}` | Update an existing prescription. | Doctor |
| `PUT` | `/api/v1/prescriptions/{id}/status` | Update the status of a prescription (e.g., dispensed). | Doctor |

**`POST /api/v1/prescriptions` schemas:**

Request:
```json
  "dosage": "string"
  "duration": "string"
  "frequency": "string"
  "idempotency_key": "string"
  "medication": "string"
  "notes": "string"
  "patient_id": "string"
```

Response:
```json
  "created_at": "datetime"
  "prescription_id": "string"
  "status": "string"
```

**`PUT /api/v1/prescriptions/{id}` schemas:**

Request:
```json
  "idempotency_key": "string"
  "notes": "string"
  "status": "string"
  "version": "integer"
```

Response:
```json
  "message": "string"
  "updated_prescription": "object"
```

**`GET /api/v1/prescriptions/queue` schemas:**

Request:
```json
  "cursor": "string"
  "filter": "object"
  "limit": "integer"
```

Response:
```json
  "next_cursor": "string"
  "prescriptions": "array"
```

**`PUT /api/v1/prescriptions/{id}/status` schemas:**

Request:
```json
  "dispensed_at": "datetime"
  "idempotency_key": "string"
  "notes": "string"
  "status": "string"
  "version": "integer"
```

Response:
```json
  "message": "string"
  "updated_status": "string"
```

### Resource: `providers`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/providers/availability` | Fetch available appointment slots for a provider on a given date. | Care Coordinator, Patient |
| `GET` | `/api/v1/providers/availability?date={date}&service={service}` | Fetch available appointment slots based on date and service. | Patient |

**`GET /api/v1/providers/availability` schemas:**

Request:
```json
  "date": "date"
  "provider_id": "string"
  "service_type": "string"
```

Response:
```json
  "available_slots": "array"
```

**`GET /api/v1/providers/availability?date={date}&service={service}` schemas:**

Request:
```json
  "cursor": "string"
  "date": "date"
  "limit": "integer"
  "service_type": "string"
```

Response:
```json
  "available_slots": "array"
  "next_cursor": "string"
```

### Resource: `records`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/records/archivable` | Retrieve records eligible for archiving. | Admin |
| `POST` | `/api/v1/records/archive` | Initiate the archiving process for selected patient records. | Admin |

**`POST /api/v1/records/archive` schemas:**

Request:
```json
  "archive_date": "datetime"
  "record_ids": "array"
```

Response:
```json
  "archived_count": "integer"
  "message": "string"
```

**`GET /api/v1/records/archivable` schemas:**

Request:
```json
  "max_age_days": "integer"
```

Response:
```json
  "records": "array"
```

### Resource: `reports`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/reports/available` | List available reports for generation. | Admin, Auditor |
| `GET` | `/api/v1/reports/templates` | Retrieve available report templates. | Admin |
| `POST` | `/api/v1/reports/compliance` | Generate a new compliance report. | Admin |

**`POST /api/v1/reports/compliance` schemas:**

Request:
```json
  "end_date": "datetime"
  "report_type": "string"
  "start_date": "datetime"
```

Response:
```json
  "download_url": "string"
  "report_id": "string"
  "status": "string"
```

**`GET /api/v1/reports/templates` schemas:**

Response:
```json
  "templates": "array"
```

**`GET /api/v1/reports/available` schemas:**

Response:
```json
  "available_reports": "array"
```

### Resource: `settings`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/settings` | Fetch current system configuration settings. | Admin |
| `PUT` | `/api/v1/settings` | Update system configuration settings. | Admin |

**`PUT /api/v1/settings` schemas:**

Request:
```json
  "setting_key": "string"
  "setting_value": "string"
```

Response:
```json
  "message": "string"
  "updated_settings": "object"
```

**`GET /api/v1/settings` schemas:**

Response:
```json
  "current_settings": "object"
```

### Resource: `testing`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `POST` | `/api/v1/testing/resilience` | Initiate resilience and failover tests. | Admin |
| `POST` | `/api/v1/testing/scalability` | Initiate scalability and load tests. | Admin |

**`POST /api/v1/testing/scalability` schemas:**

Request:
```json
  "duration_minutes": "integer"
  "load_profile": "object"
```

Response:
```json
  "status": "string"
  "test_run_id": "string"
```

**`POST /api/v1/testing/resilience` schemas:**

Request:
```json
  "failure_scenario": "string"
  "recovery_time_target": "integer"
```

Response:
```json
  "status": "string"
  "test_run_id": "string"
```

### Resource: `users`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/users` | Retrieve a list of all system users. | Admin |
| `POST` | `/api/v1/users` | Create a new user account. | Admin |
| `PUT` | `/api/v1/users/{id}` | Update an existing user's details. | Admin |
| `PUT` | `/api/v1/users/{id}/roles` | Assign or revoke roles for a user. | Admin |

**`GET /api/v1/users` schemas:**

Request:
```json
  "cursor": "string"
  "filter": "object"
  "limit": "integer"
  "sort": "string"
```

Response:
```json
  "next_cursor": "string"
  "users": "array"
```

**`POST /api/v1/users` schemas:**

Request:
```json
  "email": "string"
  "full_name": "string"
  "idempotency_key": "string"
  "password": "string"
  "role": "string"
  "username": "string"
```

Response:
```json
  "created_at": "datetime"
  "user_id": "string"
```

**`PUT /api/v1/users/{id}` schemas:**

Request:
```json
  "email": "string"
  "full_name": "string"
  "is_active": "boolean"
  "version": "integer"
```

Response:
```json
  "message": "string"
  "updated_at": "datetime"
```

**`PUT /api/v1/users/{id}/roles` schemas:**

Request:
```json
  "roles_to_add": "array"
  "roles_to_remove": "array"
  "version": "integer"
```

Response:
```json
  "message": "string"
```

## 3. Data Models

> 21 model(s) defined.

### `Appointment`

**Primary key:** appointment_id

| Field | Type | Constraints |
|-------|------|-------------|
| `appointment_id` | uuid | PRIMARY KEY |
| `patient_id` | uuid | NOT NULL |
| `provider_id` | uuid | NOT NULL |
| `slot_id` | uuid | NOT NULL |
| `start_time` | datetime | NOT NULL |
| `end_time` | datetime | NOT NULL |
| `status` | string | NOT NULL, DEFAULT 'scheduled' |
| `reason` | text | — |
| `created_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `updated_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `deleted_at` | datetime | — |
| `version` | integer | NOT NULL, DEFAULT 0 |
| `owner_role` | string | NOT NULL |

**Relations:**
- → `Patient` (many-to-one) (FK: `patient_id`)
- → `Provider` (many-to-one) (FK: `provider_id`)
- → `Slot` (many-to-one) (FK: `slot_id`)

### `AuditLogs`

**Primary key:** log_id

| Field | Type | Constraints |
|-------|------|-------------|
| `log_id` | uuid | PRIMARY KEY |
| `timestamp` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `actor_user_id` | uuid | — |
| `actor_role` | string | — |
| `action` | string | NOT NULL |
| `resource_type` | string | — |
| `resource_id` | string | — |
| `details` | jsonb | — |
| `prev_hash` | string | — |
| `row_hash` | string | NOT NULL |
| `deleted_at` | datetime | — |
| `version` | integer | NOT NULL, DEFAULT 0 |
| `owner_role` | string | NOT NULL |

### `CarePlan`

**Primary key:** care_plan_id

| Field | Type | Constraints |
|-------|------|-------------|
| `care_plan_id` | uuid | PRIMARY KEY |
| `patient_id` | uuid | NOT NULL |
| `coordinator_id` | uuid | NOT NULL |
| `goals` | jsonb | — |
| `interventions` | jsonb | — |
| `status` | string | NOT NULL, DEFAULT 'active' |
| `created_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `updated_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `deleted_at` | datetime | — |
| `version` | integer | NOT NULL, DEFAULT 0 |
| `owner_role` | string | NOT NULL |

**Relations:**
- → `Patient` (many-to-one) (FK: `patient_id`)
- → `User` (many-to-one) (FK: `coordinator_id`)

### `ClinicalNote`

**Primary key:** note_id

| Field | Type | Constraints |
|-------|------|-------------|
| `note_id` | uuid | PRIMARY KEY |
| `patient_id` | uuid | NOT NULL |
| `doctor_id` | uuid | NOT NULL |
| `note_text` | text | — |
| `assessment` | text | — |
| `plan` | text | — |
| `created_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `updated_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `deleted_at` | datetime | — |
| `version` | integer | NOT NULL, DEFAULT 0 |
| `owner_role` | string | NOT NULL |

**Relations:**
- → `Patient` (many-to-one) (FK: `patient_id`)
- → `User` (many-to-one) (FK: `doctor_id`)

### `DeviceLog`

**Primary key:** log_id

| Field | Type | Constraints |
|-------|------|-------------|
| `log_id` | uuid | PRIMARY KEY |
| `device_id` | uuid | NOT NULL |
| `timestamp` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `log_level` | string | NOT NULL |
| `message` | text | NOT NULL |
| ` technician_id` | uuid | — |
| `created_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `updated_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `deleted_at` | datetime | — |
| `version` | integer | NOT NULL, DEFAULT 0 |
| `owner_role` | string | NOT NULL |

**Relations:**
- → `IoTDevice` (many-to-one) (FK: `device_id`)
- → `User` (many-to-one) (FK: `technician_id`)

### `Integration`

**Primary key:** integration_id

| Field | Type | Constraints |
|-------|------|-------------|
| `integration_id` | uuid | PRIMARY KEY |
| `service_name` | string | NOT NULL, UNIQUE |
| `api_key` | string | NOT NULL |
| `api_secret` | string | NOT NULL |
| `base_url` | string | — |
| `protocol` | string | — |
| `is_active` | boolean | NOT NULL, DEFAULT false |
| `created_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `updated_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `deleted_at` | datetime | — |
| `version` | integer | NOT NULL, DEFAULT 0 |
| `owner_role` | string | NOT NULL |

### `Invoice`

**Primary key:** invoice_id

| Field | Type | Constraints |
|-------|------|-------------|
| `invoice_id` | uuid | PRIMARY KEY |
| `patient_id` | uuid | NOT NULL |
| `invoice_number` | string | NOT NULL, UNIQUE |
| `issue_date` | date | NOT NULL |
| `due_date` | date | NOT NULL |
| `total_amount` | decimal | NOT NULL |
| `amount_paid` | decimal | NOT NULL, DEFAULT 0.00 |
| `status` | string | NOT NULL, DEFAULT 'due' |
| `created_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `updated_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `deleted_at` | datetime | — |
| `version` | integer | NOT NULL, DEFAULT 0 |
| `owner_role` | string | NOT NULL |

**Relations:**
- → `Patient` (many-to-one) (FK: `patient_id`)

### `IoTDevice`

**Primary key:** device_id

| Field | Type | Constraints |
|-------|------|-------------|
| `device_id` | uuid | PRIMARY KEY |
| `patient_id` | uuid | — |
| `device_type` | string | NOT NULL |
| `serial_number` | string | UNIQUE |
| `status` | string | NOT NULL, DEFAULT 'inactive' |
| `configuration` | jsonb | — |
| `last_sync_time` | datetime | — |
| `created_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `updated_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `deleted_at` | datetime | — |
| `version` | integer | NOT NULL, DEFAULT 0 |
| `owner_role` | string | NOT NULL |

**Relations:**
- → `Patient` (many-to-one) (FK: `patient_id`)

### `Location`

**Primary key:** location_id

| Field | Type | Constraints |
|-------|------|-------------|
| `location_id` | uuid | PRIMARY KEY |
| `name` | string | NOT NULL |
| `address` | jsonb | NOT NULL |
| `phone_number` | string | — |
| `created_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `updated_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `deleted_at` | datetime | — |
| `version` | integer | NOT NULL, DEFAULT 0 |
| `owner_role` | string | NOT NULL |

**Relations:**
- → `Provider` (one-to-many) (FK: `location_id`)

### `MedicalRecord`

**Primary key:** record_id

| Field | Type | Constraints |
|-------|------|-------------|
| `record_id` | uuid | PRIMARY KEY |
| `patient_id` | uuid | NOT NULL |
| `record_type` | string | NOT NULL |
| `record_data` | jsonb | NOT NULL |
| `recorded_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `created_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `updated_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `deleted_at` | datetime | — |
| `version` | integer | NOT NULL, DEFAULT 0 |
| `owner_role` | string | NOT NULL |

**Relations:**
- → `Patient` (many-to-one) (FK: `patient_id`)

### `Notification`

**Primary key:** notification_id

| Field | Type | Constraints |
|-------|------|-------------|
| `notification_id` | uuid | PRIMARY KEY |
| `recipient_user_id` | uuid | NOT NULL |
| `message` | text | NOT NULL |
| `type` | string | NOT NULL |
| `status` | string | NOT NULL, DEFAULT 'unread' |
| `created_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `updated_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `deleted_at` | datetime | — |
| `version` | integer | NOT NULL, DEFAULT 0 |
| `owner_role` | string | NOT NULL |

**Relations:**
- → `User` (many-to-one) (FK: `recipient_user_id`)

### `Patient`

**Primary key:** patient_id

| Field | Type | Constraints |
|-------|------|-------------|
| `patient_id` | uuid | PRIMARY KEY |
| `user_id` | uuid | NOT NULL, UNIQUE |
| `first_name` | string | ENCRYPTED_PII |
| `last_name` | string | ENCRYPTED_PII |
| `date_of_birth` | date | ENCRYPTED_PII |
| `gender` | string | ENCRYPTED_PII |
| `address` | jsonb | ENCRYPTED_PII |
| `phone_number` | string | ENCRYPTED_PII |
| `email` | string | UNIQUE |
| `created_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `updated_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `deleted_at` | datetime | — |
| `version` | integer | NOT NULL, DEFAULT 0 |
| `owner_role` | string | NOT NULL |

**Relations:**
- → `User` (one-to-one) (FK: `user_id`)
- → `Appointment` (one-to-many) (FK: `patient_id`)

### `Payment`

**Primary key:** payment_id

| Field | Type | Constraints |
|-------|------|-------------|
| `payment_id` | uuid | PRIMARY KEY |
| `invoice_id` | uuid | NOT NULL |
| `payment_method` | string | NOT NULL |
| `transaction_id` | string | NOT NULL, UNIQUE |
| `amount` | decimal | NOT NULL |
| `payment_status` | string | NOT NULL, DEFAULT 'pending' |
| `payment_time` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `created_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `updated_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `deleted_at` | datetime | — |
| `version` | integer | NOT NULL, DEFAULT 0 |
| `owner_role` | string | NOT NULL |

**Relations:**
- → `Invoice` (many-to-one) (FK: `invoice_id`)

### `Prescription`

**Primary key:** prescription_id

| Field | Type | Constraints |
|-------|------|-------------|
| `prescription_id` | uuid | PRIMARY KEY |
| `patient_id` | uuid | NOT NULL |
| `doctor_id` | uuid | NOT NULL |
| `medication` | string | NOT NULL |
| `dosage` | string | NOT NULL |
| `frequency` | string | NOT NULL |
| `duration` | string | — |
| `notes` | text | — |
| `status` | string | NOT NULL, DEFAULT 'active' |
| `created_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `updated_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `deleted_at` | datetime | — |
| `version` | integer | NOT NULL, DEFAULT 0 |
| `owner_role` | string | NOT NULL |

**Relations:**
- → `Patient` (many-to-one) (FK: `patient_id`)
- → `User` (many-to-one) (FK: `doctor_id`)

### `Provider`

**Primary key:** provider_id

| Field | Type | Constraints |
|-------|------|-------------|
| `provider_id` | uuid | PRIMARY KEY |
| `full_name` | string | NOT NULL |
| `specialty` | string | NOT NULL |
| `contact_number` | string | — |
| `email` | string | UNIQUE |
| `location_id` | uuid | — |
| `created_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `updated_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `deleted_at` | datetime | — |
| `version` | integer | NOT NULL, DEFAULT 0 |
| `owner_role` | string | NOT NULL |

**Relations:**
- → `Appointment` (one-to-many) (FK: `provider_id`)
- → `Location` (many-to-one) (FK: `location_id`)

### `Role`

**Primary key:** role_id

| Field | Type | Constraints |
|-------|------|-------------|
| `role_id` | uuid | PRIMARY KEY |
| `role_name` | string | NOT NULL, UNIQUE |
| `description` | string | — |
| `created_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `updated_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `deleted_at` | datetime | — |
| `version` | integer | NOT NULL, DEFAULT 0 |
| `owner_role` | string | NOT NULL |

**Relations:**
- → `User` (many-to-many)

### `Slot`

**Primary key:** slot_id

| Field | Type | Constraints |
|-------|------|-------------|
| `slot_id` | uuid | PRIMARY KEY |
| `provider_id` | uuid | NOT NULL |
| `start_time` | datetime | NOT NULL |
| `end_time` | datetime | NOT NULL |
| `is_available` | boolean | NOT NULL, DEFAULT true |
| `created_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `updated_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `deleted_at` | datetime | — |
| `version` | integer | NOT NULL, DEFAULT 0 |
| `owner_role` | string | NOT NULL |

**Relations:**
- → `Provider` (many-to-one) (FK: `provider_id`)
- → `Appointment` (one-to-many) (FK: `slot_id`)

### `SystemSetting`

**Primary key:** setting_id

| Field | Type | Constraints |
|-------|------|-------------|
| `setting_id` | uuid | PRIMARY KEY |
| `setting_key` | string | NOT NULL, UNIQUE |
| `setting_value` | text | NOT NULL |
| `description` | string | — |
| `created_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `updated_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `deleted_at` | datetime | — |
| `version` | integer | NOT NULL, DEFAULT 0 |
| `owner_role` | string | NOT NULL |

### `User`

**Primary key:** user_id

| Field | Type | Constraints |
|-------|------|-------------|
| `user_id` | uuid | PRIMARY KEY |
| `username` | string | NOT NULL, UNIQUE |
| `email` | string | NOT NULL, UNIQUE |
| `password_hash` | string | NOT NULL |
| `full_name` | string | — |
| `is_active` | boolean | NOT NULL, DEFAULT false |
| `created_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `updated_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `deleted_at` | datetime | — |
| `version` | integer | NOT NULL, DEFAULT 0 |
| `owner_role` | string | NOT NULL |

**Relations:**
- → `Role` (many-to-many)

### `VideoConsultation`

**Primary key:** consultation_id

| Field | Type | Constraints |
|-------|------|-------------|
| `consultation_id` | uuid | PRIMARY KEY |
| `appointment_id` | uuid | NOT NULL, UNIQUE |
| `doctor_id` | uuid | NOT NULL |
| `patient_id` | uuid | NOT NULL |
| `start_time` | datetime | — |
| `end_time` | datetime | — |
| `session_id` | string | — |
| `status` | string | NOT NULL, DEFAULT 'scheduled' |
| `created_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `updated_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `deleted_at` | datetime | — |
| `version` | integer | NOT NULL, DEFAULT 0 |
| `owner_role` | string | NOT NULL |

**Relations:**
- → `Appointment` (one-to-one) (FK: `appointment_id`)
- → `User` (many-to-one) (FK: `doctor_id`)
- → `Patient` (many-to-one) (FK: `patient_id`)

### `VitalSign`

**Primary key:** vital_sign_id

| Field | Type | Constraints |
|-------|------|-------------|
| `vital_sign_id` | uuid | PRIMARY KEY |
| `patient_id` | uuid | NOT NULL |
| `recorded_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `heart_rate` | integer | — |
| `blood_pressure_systolic` | integer | — |
| `blood_pressure_diastolic` | integer | — |
| `temperature` | float | — |
| `respiratory_rate` | integer | — |
| `oxygen_saturation` | integer | — |
| `created_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `updated_at` | datetime | NOT NULL, DEFAULT CURRENT_TIMESTAMP |
| `deleted_at` | datetime | — |
| `version` | integer | NOT NULL, DEFAULT 0 |
| `owner_role` | string | NOT NULL |

**Relations:**
- → `Patient` (many-to-one) (FK: `patient_id`)

## 4. Development Tasks

> 61 task(s) defined.

### Documentation

- **task_docs**: Generate API and User Documentation (depends on: task_tests)

### Feature

- **task_api_settings_crud**: Implement Settings CRUD API Endpoints (depends on: task_rbac_middleware, task_audit_infra, task_db_setup) [stories: story_85b25f80]
- **task_api_reports_compliance**: Implement Compliance Reporting API Endpoints (depends on: task_rbac_middleware, task_audit_infra, task_db_setup) [stories: story_74d3c433]
- **task_api_auditlogs_management**: Implement Audit Log Management API Endpoints (depends on: task_rbac_middleware, task_audit_infra, task_db_setup) [stories: story_0e445579]
- **task_api_careplans**: Implement Care Plan API Endpoints (depends on: task_rbac_middleware, task_audit_infra, task_db_setup) [stories: story_58394931]
- **task_api_appointments_scheduling**: Implement Appointment Scheduling API Endpoints (depends on: task_rbac_middleware, task_audit_infra, task_db_setup) [stories: story_2a2a946f, story_3db01c88, story_3db01c88]
- **task_api_clinical_notes**: Implement Clinical Notes API Endpoints (depends on: task_rbac_middleware, task_audit_infra, task_db_setup) [stories: story_9c3a28bf]
- **task_api_video_consultations**: Implement Video Consultation API Endpoints (depends on: task_rbac_middleware, task_audit_infra, task_db_setup) [stories: story_78d4319a, story_02f52946]
- **task_api_prescriptions**: Implement Prescription API Endpoints (depends on: task_rbac_middleware, task_audit_infra, task_db_setup) [stories: aa0377c8, story_a20d2dba]
- **task_api_patient_records**: Implement Patient Medical Records API Endpoints (depends on: task_rbac_middleware, task_audit_infra, task_db_setup) [stories: story_0aafa2ae, story_d924b1b9, story_7947ed56]
- **task_api_user_management**: Implement User Management API Endpoints (depends on: task_rbac_middleware, task_audit_infra, task_db_setup) [stories: story_9aea5691]
- **task_api_iot_device_setup**: Implement IoT Device Setup API Endpoints (depends on: task_rbac_middleware, task_audit_infra, task_db_setup) [stories: story_9972c3b0]
- **task_api_iot_device_troubleshoot**: Implement IoT Device Troubleshooting API Endpoints (depends on: task_rbac_middleware, task_audit_infra, task_db_setup) [stories: story_a7a65a62]
- **task_api_nurse_medication_admin**: Implement Nurse Medication Administration API Endpoints (depends on: task_rbac_middleware, task_audit_infra, task_db_setup) [stories: story_acdd5ba6]
- **task_api_nurse_vitals_monitor**: Implement Nurse Vital Signs Monitoring API Endpoints (depends on: task_rbac_middleware, task_audit_infra, task_db_setup) [stories: story_5147c291]
- **task_api_patient_profile**: Implement Patient Profile Management API Endpoints (depends on: task_rbac_middleware, task_audit_infra, task_db_setup) [stories: story_94226df2]
- **task_api_patient_monitoring_setup**: Implement Patient Monitoring Device Setup API Endpoints (depends on: task_rbac_middleware, task_audit_infra, task_db_setup) [stories: story_b47bc8a5]
- **task_api_patient_onboarding**: Implement Patient Onboarding API Endpoints (depends on: task_rbac_middleware, task_audit_infra, task_db_setup) [stories: story_366686dd]
- **task_api_patient_payment**: Implement Patient Payment API Endpoints (depends on: task_rbac_middleware, task_audit_infra, task_db_setup) [stories: story_0bd8d769]
- **task_api_patient_invoices**: Implement Patient Invoice Viewing API Endpoints (depends on: task_rbac_middleware, task_audit_infra, task_db_setup) [stories: story_207d2ed2]
- **task_api_record_management_archive**: Implement Record Archiving API Endpoints (depends on: task_rbac_middleware, task_audit_infra, task_db_setup) [stories: story_eda2af80]
- **task_api_reporting_analytics**: Implement Reporting and Analytics API Endpoints (depends on: task_rbac_middleware, task_audit_infra, task_db_setup) [stories: story_f48af434]
- **task_api_scalability_resilience**: Implement Scalability and Resilience Testing API Endpoints (depends on: task_rbac_middleware, task_audit_infra, task_db_setup) [stories: story_fe863ae2]
- **task_api_third_party_integration**: Implement Third-Party Integration API Endpoints (depends on: task_rbac_middleware, task_audit_infra, task_db_setup) [stories: story_c6a46520]
- **task_api_patient_appointments**: Implement Patient Appointment Management API Endpoints (depends on: task_rbac_middleware, task_audit_infra, task_db_setup) [stories: story_4f71b70d]
- **task_ui_integration_settings**: Integrate System Settings UI (depends on: task_api_settings_crud) [stories: story_85b25f80]
- **task_ui_integration_reports**: Integrate Report Generator UI (depends on: task_api_reports_compliance) [stories: story_74d3c433]
- **task_ui_integration_auditlogs**: Integrate Audit Log Viewer UI (depends on: task_api_auditlogs_management) [stories: story_0e445579]
- **task_ui_integration_careplans**: Integrate Patient Care Plan UI (depends on: task_api_careplans) [stories: story_58394931]
- **task_ui_integration_appointment_scheduling**: Integrate Appointment Scheduling UI (depends on: task_api_appointments_scheduling) [stories: story_2a2a946f, story_3db01c88]
- **task_ui_integration_clinical_notes**: Integrate Clinical Notes Editor UI (depends on: task_api_clinical_notes) [stories: story_9c3a28bf]
- **task_ui_integration_video_call**: Integrate Video Call Interface UI (depends on: task_api_video_consultations) [stories: story_78d4319a, story_02f52946]
- **task_ui_integration_prescriptions**: Integrate Prescription Management UI (depends on: task_api_prescriptions) [stories: aa0377c8, story_a20d2dba]
- **task_ui_integration_patient_records**: Integrate Patient Records UI (depends on: task_api_patient_records) [stories: story_0aafa2ae, story_d924b1b9, story_7947ed56]
- **task_ui_integration_user_management**: Integrate User Management UI (depends on: task_api_user_management) [stories: story_9aea5691]
- **task_ui_integration_iot_setup**: Integrate IoT Device Setup UI (depends on: task_api_iot_device_setup) [stories: story_9972c3b0]
- **task_ui_integration_iot_troubleshoot**: Integrate IoT Device Troubleshooting UI (depends on: task_api_iot_device_troubleshoot) [stories: story_a7a65a62]
- **task_ui_integration_nurse_medication**: Integrate Nurse Medication Administration UI (depends on: task_api_nurse_medication_admin) [stories: story_acdd5ba6]
- **task_ui_integration_nurse_vitals**: Integrate Nurse Vital Signs Monitoring UI (depends on: task_api_nurse_vitals_monitor) [stories: story_5147c291]
- **task_ui_integration_patient_profile**: Integrate Patient Profile Management UI (depends on: task_api_patient_profile) [stories: story_94226df2]
- **task_ui_integration_patient_monitoring**: Integrate Patient Monitoring Setup UI (depends on: task_api_patient_monitoring_setup) [stories: story_b47bc8a5]
- **task_ui_integration_patient_onboarding**: Integrate Patient Onboarding UI (depends on: task_api_patient_onboarding) [stories: story_366686dd]
- **task_ui_integration_patient_payment**: Integrate Patient Payment UI (depends on: task_api_patient_payment) [stories: story_0bd8d769]
- **task_ui_integration_patient_invoices**: Integrate Patient Invoice Viewing UI (depends on: task_api_patient_invoices) [stories: story_207d2ed2]
- **task_ui_integration_record_archiving**: Integrate Record Archiving Tool UI (depends on: task_api_record_management_archive) [stories: story_eda2af80]
- **task_ui_integration_analytics**: Integrate Analytics Dashboard UI (depends on: task_api_reporting_analytics) [stories: story_f48af434]
- **task_ui_integration_testing_console**: Integrate Performance Testing Console UI (depends on: task_api_scalability_resilience) [stories: story_fe863ae2]
- **task_ui_integration_integrations**: Integrate Integration Settings UI (depends on: task_api_third_party_integration) [stories: story_c6a46520]
- **task_ui_integration_patient_appointments**: Integrate Patient Appointment Management UI (depends on: task_api_patient_appointments) [stories: story_4f71b70d]

### Infrastructure

- **task_db_setup**: Database Setup
- **task_rbac_middleware**: RBAC Middleware Implementation (depends on: task_db_setup)
- **task_encryption_setup**: Field-Level Encryption Setup (depends on: task_db_setup)
- **task_secrets_management**: Secrets Management Setup (Vault Integration) (depends on: task_db_setup)
- **task_audit_infra**: Audit Log Infrastructure Setup (depends on: task_db_setup, task_encryption_setup)
- **task_pagination**: Implement Cursor-Based Pagination Framework (depends on: task_db_setup)
- **task_error_middleware**: Implement Centralized Error Middleware (depends on: task_db_setup)
- **task_api_gateway**: Configure API Gateway (CORS, Versioning) (depends on: task_db_setup)
- **task_rate_limiting**: Implement Rate Limiting Middleware (depends on: task_db_setup, task_secrets_management)
- **task_caching**: Implement Caching Layer (Redis) (depends on: task_db_setup)
- **task_compliance_scheduler**: Implement Compliance Scheduler (Data Retention, Archival) (depends on: task_db_setup, task_secrets_management)

### Testing

- **task_tests**: Implement Comprehensive Test Suites (depends on: task_ui_integration_integrations)

## 5. Non-Functional Requirements

### Audit

**Maintain tamper-evident, non-repudiable audit logs for all critical operations.**
  - Implement hash chaining for audit log entries to ensure tamper-evidence.
  - Perform regular integrity checks on audit logs.
  - Securely sign audit log blocks daily using vault-managed keys.
  - Log all access to sensitive Patient Health Information (PHI).

### Compliance

**Adhere to relevant healthcare regulations (e.g., HIPAA) and data retention policies.**
  - Implement a data retention scheduler based on legal and organizational requirements.
  - Establish secure archival procedures for long-term data storage (e.g., encrypted cold storage).
  - Implement log export signing using SHA-256 and RSA for compliance reporting.
  - Regularly review and update compliance policies based on regulatory changes.

### Concurrency

**Handle concurrent user access and modifications gracefully.**
  - Implement optimistic locking using a version field for most resources.
  - Implement resource-level locking (e.g., using advisory locks) for time-sensitive resources like appointment slots.
  - Ensure transactional integrity for critical operations involving multiple data entities.

### Data Protection

**Ensure confidentiality and integrity of sensitive and protected health information (PHI).**
  - Implement field-level encryption for sensitive PII and PHI fields.
  - Define and enforce a key rotation policy for encryption keys.
  - Map sensitive data fields to specific encryption mechanisms and access controls.
  - Implement data masking for non-production environments.

### Error Handling

**Provide clear, consistent, and informative error messages to users and logs.**
  - Implement a centralized error handling middleware for global exception management.
  - Define a standardized error response envelope including error codes, messages, details, and correlation IDs.
  - Log errors with sufficient context (e.g., stack traces, request details, correlation IDs) for debugging.

### Performance

**Guarantee responsive user experience and system stability under load.**
  - Optimize database queries and implement indexing strategies.
  - Implement caching mechanisms (e.g., Redis) for frequently accessed data.
  - Utilize asynchronous task processing for non-critical operations.
  - Set performance targets (e.g., API response times < 200ms P95).

### Secrets Management

**Securely manage and rotate all sensitive credentials and keys.**
  - Integrate with a secrets management solution (e.g., HashiCorp Vault).
  - Utilize environment variable injection for injecting secrets into the application.
  - Implement an automatic rotation schedule for API keys, database credentials, and certificates.
  - Audit all access to secrets and credentials.

### Security

**Ensure robust protection against unauthorized access and data breaches.**
  - Implement token-based authentication with short-lived access tokens and refresh token strategy.
  - Enforce Role-Based Access Control (RBAC) at the API and data level.
  - Define and implement a secure key management strategy for encryption keys, integrating with a secrets vault.
  - Conduct regular security audits and penetration testing.

## 6. UI Contracts (Screen → API Mapping)

> 29 contract(s) defined.

### Analytics Dashboard

**Stories:** story_f48af434

**Permissions:** Admin, Auditor

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/api/v1/analytics/dashboard` | Retrieve data for the analytics dashboard. |
| `GET` | `/api/v1/reports/available` | List available reports for generation. |

**Audit events:** ANALYTICS_DATA_ACCESSED, REPORTS_ACCESSED, RBAC.PERMISSION_DENIED

### Audit Log Viewer

**Stories:** story_0e445579

**Permissions:** Auditor

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/api/v1/auditlogs` | Retrieve and filter audit logs. |
| `GET` | `/api/v1/auditlogs/export` | Export audit logs in a specified format. |

**Audit events:** AUDIT_LOGS_VIEWED, AUDIT_LOGS_EXPORTED, RBAC.PERMISSION_DENIED

### Book Appointment

**Stories:** story_3db01c88

**Permissions:** Patient

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/api/v1/providers/availability?date={date}&service={service}` | Fetch available appointment slots based on date and service. |
| `POST` | `/api/v1/appointments` | Book a new appointment for the patient. |

**Audit events:** APPOINTMENT_BOOKED, AVAILABILITY_CHECKED, RBAC.PERMISSION_DENIED

### Clinical Notes Editor

**Stories:** story_9c3a28bf

**Permissions:** Doctor

| Method | Path | Purpose |
|--------|------|---------|
| `POST` | `/api/v1/patients/{id}/clinicalnotes` | Create a new clinical note for a patient. |
| `GET` | `/api/v1/patients/{id}/clinicalnotes/{note_id}` | Retrieve a specific clinical note. |

**Audit events:** CLINICAL_NOTE_CREATED, CLINICAL_NOTE_UPDATED, RBAC.PERMISSION_DENIED

### Device Configuration Tool

**Stories:** story_9972c3b0

**Permissions:** IoT Device Technician

| Method | Path | Purpose |
|--------|------|---------|
| `POST` | `/api/v1/iot/devices/configure` | Configure settings for a new IoT device. |
| `GET` | `/api/v1/iot/devices/{id}/config` | Retrieve configuration details for a device. |

**Audit events:** IOT_DEVICE_CONFIGURED, IOT_DEVICE_SETUP_SUCCESS, RBAC.PERMISSION_DENIED

### Device Diagnostics

**Stories:** story_a7a65a62

**Permissions:** IoT Device Technician

| Method | Path | Purpose |
|--------|------|---------|
| `POST` | `/api/v1/iot/devices/{id}/diagnose` | Initiate diagnostic tests on an IoT device. |
| `POST` | `/api/v1/iot/devices/{id}/repair` | Perform repair actions on a faulty IoT device. |

**Audit events:** IOT_DEVICE_DIAGNOSTIC_STARTED, IOT_DEVICE_REPAIRED, RBAC.PERMISSION_DENIED

### Device Setup Guide

**Stories:** story_b47bc8a5

**Permissions:** Patient

| Method | Path | Purpose |
|--------|------|---------|
| `POST` | `/api/v1/devices/{id}/setup` | Initiate and complete the setup process for a monitoring device. |
| `GET` | `/api/v1/devices/{id}/status` | Check the connection status of a monitoring device. |

**Audit events:** MONITORING_DEVICE_SETUP, DEVICE_CONNECTION_STATUS_CHECKED, RBAC.PERMISSION_DENIED

### Integration Settings

**Stories:** story_c6a46520

**Permissions:** Admin

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/api/v1/integrations` | Retrieve a list of configured third-party integrations. |
| `POST` | `/api/v1/integrations` | Configure a new third-party integration. |
| `PUT` | `/api/v1/integrations/{id}` | Update an existing third-party integration configuration. |
| `POST` | `/api/v1/integrations/{id}/test` | Test the connection and functionality of an integration. |

**Audit events:** INTEGRATION_CONFIGURED, INTEGRATION_TESTED, RBAC.PERMISSION_DENIED

### Join Video Call

**Stories:** story_02f52946

**Permissions:** Patient

| Method | Path | Purpose |
|--------|------|---------|
| `POST` | `/api/v1/consultations/video/join` | Join a scheduled video consultation session. |
| `GET` | `/api/v1/consultations/{id}/status` | Check the status of a video consultation. |

**Audit events:** VIDEO_SESSION_JOINED, WAITING_ROOM_ENTERED, RBAC.PERMISSION_DENIED

### Medication Administration Record

**Stories:** story_acdd5ba6

**Permissions:** Nurse

| Method | Path | Purpose |
|--------|------|---------|
| `POST` | `/api/v1/patients/{id}/medications/administer` | Record the administration of a medication to a patient. |
| `GET` | `/api/v1/patients/{id}/medications/pending` | Retrieve pending medications for a patient. |

**Audit events:** MEDICATION_ADMINISTERED, PATIENT_STATUS_UPDATED, RBAC.PERMISSION_DENIED

### My Appointments

**Stories:** story_4f71b70d

**Permissions:** Patient

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/api/v1/patients/appointments` | Retrieve a list of the patient's appointments. |
| `PUT` | `/api/v1/appointments/{id}/reschedule` | Reschedule an existing appointment. |
| `DELETE` | `/api/v1/appointments/{id}/cancel` | Cancel an existing appointment. |

**Audit events:** APPOINTMENT_VIEWED, APPOINTMENT_RESCHEDULED, APPOINTMENT_CANCELLED, RBAC.PERMISSION_DENIED

### My Invoices

**Stories:** story_207d2ed2

**Permissions:** Patient

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/api/v1/patients/me/invoices` | Retrieve a list of the patient's invoices. |
| `GET` | `/api/v1/invoices/{id}` | Retrieve detailed information for a specific invoice. |

**Audit events:** INVOICES_VIEWED, INVOICE_DETAILS_ACCESSED, RBAC.PERMISSION_DENIED

### My Medical Records

**Stories:** story_7947ed56

**Permissions:** Patient

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/api/v1/patients/me/records` | Retrieve the patient's medical records. |

**Audit events:** MEDICAL_RECORDS_ACCESSED, RBAC.PERMISSION_DENIED

### Onboarding Wizard

**Stories:** story_366686dd

**Permissions:** Patient

| Method | Path | Purpose |
|--------|------|---------|
| `POST` | `/api/v1/onboarding/patient` | Submit onboarding information for a new patient. |
| `POST` | `/api/v1/onboarding/verify` | Verify patient identity during onboarding. |

**Audit events:** PATIENT_ONBOARDING_STARTED, PATIENT_ONBOARDING_COMPLETED, RBAC.PERMISSION_DENIED

### Patient Care Plan

**Stories:** story_58394931

**Permissions:** Care Coordinator, Doctor, Nurse

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/api/v1/patients/{id}/careplan` | Retrieve a specific patient's care plan. |
| `PUT` | `/api/v1/careplans/{id}` | Update an existing care plan. |

**Audit events:** CARE_PLAN_UPDATED, CARE_PLAN_ACCESSED, RBAC.PERMISSION_DENIED

### Patient Prescriptions

**Stories:** aa0377c8

**Permissions:** Doctor

| Method | Path | Purpose |
|--------|------|---------|
| `POST` | `/api/v1/prescriptions` | Create a new prescription for a patient. |
| `PUT` | `/api/v1/prescriptions/{id}` | Update an existing prescription. |
| `GET` | `/api/v1/patients/{id}/prescriptions` | Retrieve all prescriptions for a patient. |

**Audit events:** PRESCRIPTION_CREATED, PRESCRIPTION_UPDATED, RBAC.PERMISSION_DENIED

### Patient Profile

**Stories:** story_94226df2

**Permissions:** Patient

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/api/v1/patients/profile` | Retrieve the patient's profile information. |
| `PUT` | `/api/v1/patients/profile` | Update the patient's profile information. |

**Audit events:** PATIENT_PROFILE_VIEWED, PATIENT_PROFILE_UPDATED, RBAC.PERMISSION_DENIED

### Patient Record Edit

**Stories:** story_d924b1b9

**Permissions:** Nurse

| Method | Path | Purpose |
|--------|------|---------|
| `PUT` | `/api/v1/patients/{id}/records` | Update patient medical record information. |
| `GET` | `/api/v1/patients/{id}/records` | Retrieve patient medical records for editing. |

**Audit events:** PATIENT_RECORD_UPDATED, RBAC.PERMISSION_DENIED

### Patient Record View

**Stories:** story_0aafa2ae

**Permissions:** Doctor

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/api/v1/patients/{id}/records` | Retrieve detailed medical records for a patient. |

**Audit events:** PATIENT_RECORD_ACCESSED, RBAC.PERMISSION_DENIED

### Patient Vitals Dashboard

**Stories:** story_5147c291

**Permissions:** Nurse

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/api/v1/patients/{id}/vitals` | Retrieve real-time and historical vital signs for a patient. |
| `POST` | `/api/v1/patients/{id}/vitals` | Log manual vital sign entries for a patient. |

**Audit events:** PATIENT_VITALS_VIEWED, PATIENT_VITALS_LOGGED, RBAC.PERMISSION_DENIED

### Pay Invoice

**Stories:** story_0bd8d769

**Permissions:** Patient

| Method | Path | Purpose |
|--------|------|---------|
| `POST` | `/api/v1/payments` | Process a payment for an invoice. |
| `GET` | `/api/v1/invoices/{id}` | Retrieve details of a specific invoice. |

**Audit events:** PAYMENT_SUBMITTED, INVOICE_STATUS_UPDATED, RBAC.PERMISSION_DENIED

### Performance Testing Console

**Stories:** story_fe863ae2

**Permissions:** Admin

| Method | Path | Purpose |
|--------|------|---------|
| `POST` | `/api/v1/testing/scalability` | Initiate scalability and load tests. |
| `POST` | `/api/v1/testing/resilience` | Initiate resilience and failover tests. |

**Audit events:** SCALABILITY_TEST_STARTED, RESILIENCE_TEST_STARTED, RBAC.PERMISSION_DENIED

### Prescription Queue

**Stories:** story_a20d2dba

**Permissions:** Doctor, Pharmacist

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/api/v1/prescriptions/queue` | Retrieve pending prescriptions for fulfillment. |
| `PUT` | `/api/v1/prescriptions/{id}/status` | Update the status of a prescription (e.g., dispensed). |

**Audit events:** PRESCRIPTION_STATUS_UPDATED, PRESCRIPTION_FULFILLED, RBAC.PERMISSION_DENIED

### Record Archiving Tool

**Stories:** story_eda2af80

**Permissions:** Admin

| Method | Path | Purpose |
|--------|------|---------|
| `POST` | `/api/v1/records/archive` | Initiate the archiving process for selected patient records. |
| `GET` | `/api/v1/records/archivable` | Retrieve records eligible for archiving. |

**Audit events:** PATIENT_RECORDS_ARCHIVED, ARCHIVING_PROCESS_INITIATED, RBAC.PERMISSION_DENIED

### Report Generator

**Stories:** story_74d3c433

**Permissions:** Admin

| Method | Path | Purpose |
|--------|------|---------|
| `POST` | `/api/v1/reports/compliance` | Generate a new compliance report. |
| `GET` | `/api/v1/reports/templates` | Retrieve available report templates. |

**Audit events:** COMPLIANCE_REPORT_GENERATED, RBAC.PERMISSION_DENIED

### Schedule Appointment

**Stories:** story_2a2a946f

**Permissions:** Care Coordinator

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/api/v1/providers/{id}/availability?date={date}` | Fetch available appointment slots for a provider on a given date. |
| `POST` | `/api/v1/appointments/schedule` | Schedule a new appointment for a patient. |

**Audit events:** APPOINTMENT_SCHEDULED, AVAILABILITY_CHECKED, RBAC.PERMISSION_DENIED

### System Settings Page

**Stories:** story_85b25f80

**Permissions:** Admin

| Method | Path | Purpose |
|--------|------|---------|
| `PUT` | `/api/v1/settings` | Update system configuration settings. |
| `GET` | `/api/v1/settings` | Fetch current system configuration settings. |

**Audit events:** SYSTEM_SETTINGS_UPDATED, SYSTEM_SETTINGS_ACCESSED, RBAC.PERMISSION_DENIED

### User Management

**Stories:** story_9aea5691

**Permissions:** Admin

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/api/v1/users` | Retrieve a list of all system users. |
| `POST` | `/api/v1/users` | Create a new user account. |
| `PUT` | `/api/v1/users/{id}` | Update an existing user's details. |
| `PUT` | `/api/v1/users/{id}/roles` | Assign or revoke roles for a user. |

**Audit events:** USER_CREATED, USER_UPDATED, USER_ROLE_ASSIGNED, RBAC.PERMISSION_DENIED

### Video Call Interface

**Stories:** story_78d4319a

**Permissions:** Doctor, Patient

| Method | Path | Purpose |
|--------|------|---------|
| `POST` | `/api/v1/consultations/video/start` | Initiate or join a video consultation session. |
| `POST` | `/api/v1/consultations/video/end` | End a video consultation session. |

**Audit events:** VIDEO_CONSULTATION_STARTED, VIDEO_CONSULTATION_ENDED, RBAC.PERMISSION_DENIED

## 7. Error Envelope

Standard API error response template:

```json
{
  "success_response": {
    "status": "success",
    "data": "object"
  },
  "error_response": {
    "status": "error",
    "code": "string",
    "message": "string",
    "details": "array",
    "correlation_id": "string"
  }
}
```

## 8. Deployment Notes

- Architecture: Modular monolith deployed as a single FastAPI service.
- Database: PostgreSQL, with appropriate indexing and connection pooling.
- Authentication: JWT-based authentication with RBAC middleware.
- CI/CD: Automated pipelines for build, test, and deployment to staging and production environments.
- Monitoring: Prometheus and Grafana for metrics collection and dashboarding, ELK stack for logging.
- Caching: Redis for caching frequently accessed data and session management.
- Disaster Recovery: Regular automated backups stored offsite, with a documented recovery plan and tested RTO/RPO targets.
