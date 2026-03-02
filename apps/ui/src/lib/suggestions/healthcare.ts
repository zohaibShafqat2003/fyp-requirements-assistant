// apps/ui/src/lib/suggestions/healthcare.ts
export const healthcareSuggestions = {
    primaryUsers: ["Patient", "Doctor", "Nurse", "Pharmacist", "Lab Technician"],
    operatorRoles: ["Ward Admin", "Hospital Admin", "Billing Clerk"],
    externalStakeholders: ["Regulator", "Insurance Provider", "Lab Partner", "Pharmacy Network"],
    customRoleHints: "e.g. Lab Technician, Radiologist, Physiotherapist",
    complianceHints: ["Patient data confidentiality", "Audit trails required", "Retention ≥ 7 years"],
    integrationHints: ["Lab systems", "Pharmacy API", "Insurance gateway", "HL7 / FHIR"],
    defaultDataClasses: ["pii", "health_data"],
    defaultCapabilities: ["identity_access", "records_management"],
};
