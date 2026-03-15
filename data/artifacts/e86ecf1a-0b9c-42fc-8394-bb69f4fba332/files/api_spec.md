# API Specification

> Generated from the Lead Developer agent's API endpoint definitions.
> 47 endpoint(s) across 25 resource(s).

## Resource: `admin/roles`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `DELETE` | `/api/v1/admin/roles/{roleId}` | Delete a user role. | Admin |
| `GET` | `/api/v1/admin/roles` | Fetch all user roles and their permissions. | Admin |
| `POST` | `/api/v1/admin/roles` | Create a new user role. | Admin |
| `PUT` | `/api/v1/admin/roles/{roleId}` | Update an existing user role and its permissions. | Admin |

## Resource: `appointments`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `DELETE` | `/api/v1/appointments/{appointmentId}` | Cancel an existing appointment. | Nurse, Care Coordinator |
| `GET` | `/api/v1/appointments` | Fetch a list of appointments, with filtering and pagination. | Nurse, Care Coordinator, Doctor, Patient |
| `POST` | `/api/v1/appointments` | Book a new patient appointment. | Nurse, Care Coordinator |
| `PUT` | `/api/v1/appointments/{appointmentId}` | Reschedule or update an existing appointment. | Nurse, Care Coordinator |

## Resource: `auditor/logs`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/auditor/logs` | Retrieve audit logs with filtering options. | Auditor |

## Resource: `auditor/logs/export`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/auditor/logs/export` | Export audit logs in a specified format. | Auditor |

## Resource: `auditor/logs/verify`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/auditor/logs/verify` | Verify the integrity of audit logs within a given time range. | Auditor |

## Resource: `care_coordinator/patients`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/care-coordinator/patients` | Fetch list of patients assigned to the care coordinator. | Care Coordinator |

## Resource: `iot/devices`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `DELETE` | `/api/v1/iot/devices/{deviceId}` | Decommission an IoT device. | IoT Device Technician |
| `GET` | `/api/v1/iot/devices` | Retrieve a list of registered IoT devices with filtering. | IoT Device Technician |
| `POST` | `/api/v1/iot/devices` | Register a new IoT device. | IoT Device Technician |
| `PUT` | `/api/v1/iot/devices/{deviceId}` | Update IoT device configuration or assignment. | IoT Device Technician |

## Resource: `iot/devices/diagnostics`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `POST` | `/api/v1/iot/devices/{deviceId}/diagnostics` | Initiate remote diagnostics for an IoT device. | IoT Device Technician |

## Resource: `iot/devices/status`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/iot/devices/status` | Retrieve real-time status of all IoT devices. | IoT Device Technician |

## Resource: `iot/devices/troubleshooting`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `POST` | `/api/v1/iot/devices/{deviceId}/troubleshoot` | Execute troubleshooting steps for an IoT device. | IoT Device Technician |

## Resource: `medications`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/medications` | Search for available medications. | Doctor |

## Resource: `patients`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `DELETE` | `/api/v1/patients/{patientId}` | Soft-delete a patient record. | Admin |
| `GET` | `/api/v1/patients` | Search for patients by name or ID. | Care Coordinator, Doctor, Nurse, Patient |
| `POST` | `/api/v1/patients` | Create a new patient record. | Admin, Care Coordinator, Nurse |
| `PUT` | `/api/v1/patients/{patientId}` | Update an existing patient record. | Admin, Care Coordinator, Nurse |

## Resource: `patients/allergies`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/patients/{patientId}/allergies` | Fetch a patient's allergy information. | Doctor, Nurse, Patient |
| `POST` | `/api/v1/patients/{patientId}/allergies` | Add a new allergy for the patient. | Doctor |
| `PUT` | `/api/v1/patients/{patientId}/allergies/{allergyId}` | Update an existing allergy record. | Doctor |

## Resource: `patients/insurance`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `PUT` | `/api/v1/patients/{patientId}/insurance` | Update patient's insurance information. | Patient |

## Resource: `patients/lab-results`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/patients/{patientId}/lab-results` | Fetch patient's lab results. | Patient, Doctor, Nurse |

## Resource: `patients/medical-records`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/patients/{patientId}/records` | Fetch patient's medical records. | Doctor, Patient |
| `POST` | `/api/v1/patients/{patientId}/records` | Add a new medical record entry for a patient. | Doctor |
| `PUT` | `/api/v1/patients/{patientId}/records/{recordId}` | Update an existing medical record entry. | Doctor |

## Resource: `patients/preferences`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `PUT` | `/api/v1/patients/{patientId}/preferences` | Update patient's communication preferences. | Patient |

## Resource: `patients/prescriptions`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/patients/{patientId}/prescriptions` | Fetch patient's prescription history. | Doctor, Patient |
| `POST` | `/api/v1/patients/{patientId}/prescriptions` | Create a new prescription for a patient. | Doctor |

## Resource: `patients/profile`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/patients/{patientId}/profile` | Fetch patient's profile information. | Patient, Doctor, Nurse, Care Coordinator |
| `PUT` | `/api/v1/patients/{patientId}/profile` | Update patient's profile information (contact, insurance). | Patient |

## Resource: `patients/visit-history`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/patients/{patientId}/visit-history` | Fetch patient's visit history. | Patient, Doctor, Nurse |

## Resource: `patients/vitals`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/patients/{patientId}/vitals/schema` | Fetch schema for vital signs input fields and validation rules. | Nurse, Doctor, Patient |
| `POST` | `/api/v1/patients/{patientId}/vitals` | Record patient vital signs. | Nurse |

## Resource: `schedule`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/schedule` | View the schedule for a specific provider or user. | Nurse, Care Coordinator, Doctor |
| `POST` | `/api/v1/schedule/block-time` | Block a time slot in the schedule. | Nurse |

## Resource: `system_config`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `GET` | `/api/v1/system/config` | Fetch current system configuration settings. | Admin |
| `PUT` | `/api/v1/system/config` | Update system configuration settings. | Admin |

## Resource: `telemedicine/consultations`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `POST` | `/api/v1/telemedicine/consultations` | Start a new telemedicine consultation session. | Doctor, Patient |
| `POST` | `/api/v1/telemedicine/consultations/{consultationId}/end` | End a telemedicine consultation. | Doctor, Patient |

## Resource: `telemedicine/consultations/notes`

| Method | Path | Purpose | Authz |
|--------|------|---------|-------|
| `POST` | `/api/v1/telemedicine/consultations/{consultationId}/notes` | Save consultation notes for a telemedicine session. | Doctor |
