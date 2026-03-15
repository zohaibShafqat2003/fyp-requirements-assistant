# API Specification

> Generated from the Lead Developer agent's API endpoint definitions.
> 59 endpoint(s) across 20 resource(s).

## Resource: `analytics`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/analytics/dashboard` | Retrieve data for the analytics dashboard. | Admin, Auditor |

## Resource: `appointments`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `DELETE` | `/api/v1/appointments/{id}/cancel` | Cancel an existing appointment. | Patient, Care Coordinator |
| `GET` | `/api/v1/patients/appointments` | Retrieve a list of the patient's appointments. | Patient, Care Coordinator |
| `POST` | `/api/v1/appointments` | Book a new appointment for the patient. | Patient |
| `POST` | `/api/v1/appointments/schedule` | Schedule a new appointment for a patient. | Care Coordinator |
| `PUT` | `/api/v1/appointments/{id}/reschedule` | Reschedule an existing appointment. | Patient, Care Coordinator |

## Resource: `auditlogs`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/auditlogs` | Retrieve and filter audit logs. | Auditor |
| `GET` | `/api/v1/auditlogs/export` | Export audit logs in a specified format. | Auditor |
| `GET` | `/api/v1/auditlogs/verify` | Verify the integrity of audit logs. | Auditor |

## Resource: `careplans`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/patients/{id}/careplan` | Retrieve a specific patient's care plan. | Care Coordinator, Doctor, Nurse |
| `PUT` | `/api/v1/careplans/{id}` | Update an existing care plan. | Care Coordinator |

## Resource: `clinicalnotes`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/patients/{id}/clinicalnotes/{note_id}` | Retrieve a specific clinical note. | Doctor, Nurse, Care Coordinator |
| `POST` | `/api/v1/patients/{id}/clinicalnotes` | Create a new clinical note for a patient. | Doctor |

## Resource: `consultations`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/consultations/{id}/status` | Check the status of a video consultation. | Patient, Doctor |
| `POST` | `/api/v1/consultations/video/end` | End a video consultation session. | Doctor, Patient |
| `POST` | `/api/v1/consultations/video/join` | Join a scheduled video consultation session. | Patient |
| `POST` | `/api/v1/consultations/video/start` | Initiate or join a video consultation session. | Doctor, Patient |

## Resource: `devices`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/devices/{id}/status` | Check the connection status of a monitoring device. | Patient, Nurse, Care Coordinator |
| `POST` | `/api/v1/devices/{id}/setup` | Initiate and complete the setup process for a monitoring device. | Patient |

## Resource: `integrations`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/integrations` | Retrieve a list of configured third-party integrations. | Admin |
| `POST` | `/api/v1/integrations` | Configure a new third-party integration. | Admin |
| `POST` | `/api/v1/integrations/{id}/test` | Test the connection and functionality of an integration. | Admin |
| `PUT` | `/api/v1/integrations/{id}` | Update an existing third-party integration configuration. | Admin |

## Resource: `invoices`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/invoices/{id}` | Retrieve detailed information for a specific invoice. | Patient, Admin |
| `GET` | `/api/v1/patients/me/invoices` | Retrieve a list of the patient's invoices. | Patient |

## Resource: `iot_devices`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/iot/devices/{id}/config` | Retrieve configuration details for a device. | IoT Device Technician, Admin |
| `POST` | `/api/v1/iot/devices/configure` | Configure settings for a new IoT device. | IoT Device Technician |
| `POST` | `/api/v1/iot/devices/{id}/diagnose` | Initiate diagnostic tests on an IoT device. | IoT Device Technician |
| `POST` | `/api/v1/iot/devices/{id}/repair` | Perform repair actions on a faulty IoT device. | IoT Device Technician |

## Resource: `onboarding`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `POST` | `/api/v1/onboarding/patient` | Submit onboarding information for a new patient. | Patient |
| `POST` | `/api/v1/onboarding/verify` | Verify patient identity during onboarding. | Patient |

## Resource: `patients`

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

## Resource: `payments`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `POST` | `/api/v1/payments` | Process a payment for an invoice. | Patient |

## Resource: `prescriptions`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/prescriptions/queue` | Retrieve pending prescriptions for fulfillment. | Doctor |
| `POST` | `/api/v1/prescriptions` | Create a new prescription for a patient. | Doctor |
| `PUT` | `/api/v1/prescriptions/{id}` | Update an existing prescription. | Doctor |
| `PUT` | `/api/v1/prescriptions/{id}/status` | Update the status of a prescription (e.g., dispensed). | Doctor |

## Resource: `providers`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/providers/availability` | Fetch available appointment slots for a provider on a given date. | Care Coordinator, Patient |
| `GET` | `/api/v1/providers/availability?date={date}&service={service}` | Fetch available appointment slots based on date and service. | Patient |

## Resource: `records`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/records/archivable` | Retrieve records eligible for archiving. | Admin |
| `POST` | `/api/v1/records/archive` | Initiate the archiving process for selected patient records. | Admin |

## Resource: `reports`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/reports/available` | List available reports for generation. | Admin, Auditor |
| `GET` | `/api/v1/reports/templates` | Retrieve available report templates. | Admin |
| `POST` | `/api/v1/reports/compliance` | Generate a new compliance report. | Admin |

## Resource: `settings`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/settings` | Fetch current system configuration settings. | Admin |
| `PUT` | `/api/v1/settings` | Update system configuration settings. | Admin |

## Resource: `testing`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `POST` | `/api/v1/testing/resilience` | Initiate resilience and failover tests. | Admin |
| `POST` | `/api/v1/testing/scalability` | Initiate scalability and load tests. | Admin |

## Resource: `users`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/users` | Retrieve a list of all system users. | Admin |
| `POST` | `/api/v1/users` | Create a new user account. | Admin |
| `PUT` | `/api/v1/users/{id}` | Update an existing user's details. | Admin |
| `PUT` | `/api/v1/users/{id}/roles` | Assign or revoke roles for a user. | Admin |
