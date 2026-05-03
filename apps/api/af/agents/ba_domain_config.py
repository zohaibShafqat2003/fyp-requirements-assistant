from __future__ import annotations

import logging
import re
from typing import Any

logger = logging.getLogger(__name__)


_CANONICAL_BA_DOMAINS: set[str] = {"hospital", "finance", "ecommerce", "school", "generic"}
_BA_DOMAIN_ALIASES: dict[str, str] = {
    "education": "school",
    "healthcare": "hospital",
    "health": "hospital",
    "medical": "hospital",
    "hospital_management": "hospital",
    "e-commerce": "ecommerce",
    "e_commerce": "ecommerce",
    "shop": "ecommerce",
    "unknown": "generic",
}


def canonical_ba_domain(domain: str | None) -> str:
    raw = str(domain or "").strip().lower()
    if not raw:
        logger.debug("[ba_domain_config] requested=%r resolved=%r", domain, "generic")
        return "generic"
    normalized = re.sub(r"[\s\-]+", "_", raw)
    normalized = _BA_DOMAIN_ALIASES.get(normalized, normalized)
    if normalized in _CANONICAL_BA_DOMAINS:
        logger.debug("[ba_domain_config] requested=%r resolved=%r", domain, normalized)
        return normalized
    if "hospital" in normalized or "clinical" in normalized or "medical" in normalized:
        logger.debug("[ba_domain_config] requested=%r resolved=%r", domain, "hospital")
        return "hospital"
    if "finance" in normalized or "bank" in normalized or "lending" in normalized:
        logger.debug("[ba_domain_config] requested=%r resolved=%r", domain, "finance")
        return "finance"
    if "ecommerce" in normalized or "commerce" in normalized or "retail" in normalized or "shop" in normalized:
        logger.debug("[ba_domain_config] requested=%r resolved=%r", domain, "ecommerce")
        return "ecommerce"
    if "school" in normalized or "education" in normalized or "university" in normalized or "college" in normalized:
        logger.debug("[ba_domain_config] requested=%r resolved=%r", domain, "school")
        return "school"
    logger.debug("[ba_domain_config] requested=%r resolved=%r", domain, "generic")
    return "generic"


def _norm_text(value: str) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip().lower())


BA_CRITICAL_FLOWS: dict[str, set[str]] = {
    "hospital": {
        "walk-in patient handling",
        "returning patient lookup",
        "cancel appointment",
        "reschedule appointment",
        "consent tracking",
        "discharge processing",
        "insurance claim tagging",
        "substitution warning",
        "critical result flagging",
        "appointment reminders",
        "pre-op checklist completion",
        "post-op monitoring handoff",
    },
    "finance": set(),
    "ecommerce": set(),
    "school": set(),
    "generic": set(),
}


BA_NORMAL_PRIORITY_FLOWS: dict[str, set[str]] = {
    "hospital": {
        "dispense history",
        "payment receipt generation",
        "follow-up recommendation",
        "token and queue management",
        "operation theatre scheduling",
        "inpatient medication tracking",
        "discharge bill clearance",
    },
    "finance": set(),
    "ecommerce": set(),
    "school": set(),
    "generic": set(),
}


BA_REQUIRED_STORY_SLOTS: dict[str, list[dict[str, str]]] = {
    "hospital": [],
    "finance": [],
    "ecommerce": [],
    "school": [],
    "generic": [],
}


BA_JOURNEY_PERSONA_MAP: dict[str, dict[str, list[str]]] = {
    "hospital": {
        "appointment_management": ["Patient", "Receptionist", "Doctor"],
        "audit_and_compliance": ["Hospital Admin", "Auditor", "Data Protection Officer"],
        "clinical_recording": ["Doctor", "Nurse", "Data Protection Officer"],
        "lab_management": ["Doctor", "Lab Technician", "Radiologist", "Nurse"],
        "patient_monitoring": ["Nurse", "Doctor", "Surgical Lead"],
        "surgery_and_inpatient_care": ["Surgical Lead", "Surgical Coordinator", "Doctor", "Nurse"],
        "patient_onboarding": ["Receptionist", "Nurse", "Patient"],
        "prescription_management": ["Doctor", "Pharmacist", "Nurse"],
        "record_management": ["Doctor", "Hospital Admin", "Data Protection Officer", "Auditor"],
        "reporting_analytics": ["Hospital Admin", "Auditor", "Data Protection Officer"],
        "transaction_processing": ["Welfare Officer", "Hospital Admin", "Patient"],
        "identity_and_access_management": ["Hospital Admin", "Data Protection Officer", "Auditor"],
        "system_administration": ["Hospital Admin", "Auditor"],
    },
    "finance": {
        "account_management": ["Customer", "Teller", "Officer", "Manager"],
        "transaction_management": ["Customer", "Teller", "Officer", "Manager"],
        "lending": ["Customer", "Officer", "Manager"],
        "loan_management": ["Customer", "Officer", "Manager"],
        "finance_compliance": ["Auditor", "Manager", "Admin", "Officer"],
        "reporting_analytics": ["Auditor", "Manager", "Admin"],
        "transaction_processing": ["Customer", "Teller", "Officer", "Manager"],
    },
    "ecommerce": {
        "browsing": ["Customer"],
        "checkout": ["Customer"],
        "postpurchase": ["Customer", "Support", "Seller"],
        "seller_management": ["Seller", "Support", "Admin"],
        "transaction_processing": ["Customer", "Admin"],
    },
    "school": {
        "admissions": ["Student", "SchoolAdmin"],
        "academics": ["Student", "Teacher", "SchoolAdmin"],
        "fees": ["Student", "SchoolAdmin"],
        "reporting_analytics": ["SchoolAdmin"],
    },
    "generic": {},
}


BA_TRACE_DEFAULTS: dict[str, dict[str, dict[str, list[str]]]] = {
    "hospital": {
        "appointment_management": {
            "api_hints": ["/appointments/create", "/appointments/{id}/reschedule", "/appointments/{id}/cancel"],
            "screen_hints": ["Appointment Booking Screen", "Appointment Management Dashboard"],
            "entity_hints": ["Appointment", "Schedule", "Patient", "Doctor"],
        },
        "audit_and_compliance": {
            "api_hints": ["/audit/logs", "/audit/logs/verify", "/compliance/exceptions/{id}/approve"],
            "screen_hints": ["Audit Log Dashboard", "Compliance Exception Review Screen"],
            "entity_hints": ["AuditLog", "ComplianceException", "PolicyControl", "User"],
        },
        "clinical_recording": {
            "api_hints": ["/encounters/{id}/notes", "/clinical-records/{id}/update", "/clinical-records/{id}/sign"],
            "screen_hints": ["Clinical Encounter Screen", "Clinical Notes Composer"],
            "entity_hints": ["Encounter", "ClinicalRecord", "Patient", "Doctor"],
        },
        "lab_management": {
            "api_hints": ["/labs/samples/{id}/process", "/labs/results/{id}/release", "/labs/critical-alerts/{id}/acknowledge"],
            "screen_hints": ["Lab Processing Workbench", "Lab Result Release Screen"],
            "entity_hints": ["LabOrder", "LabSample", "LabResult", "CriticalAlert"],
        },
        "patient_monitoring": {
            "api_hints": ["/monitoring/vitals/{patientId}", "/monitoring/alerts/{id}/acknowledge", "/monitoring/alerts/{id}/escalate"],
            "screen_hints": ["Patient Monitoring Dashboard", "Critical Alerts Queue Screen"],
            "entity_hints": ["VitalReading", "Alert", "Patient", "CareTeam"],
        },
        "surgery_and_inpatient_care": {
            "api_hints": [
                "/surgery/theatre-slots",
                "/surgery/pre-op-checklists/{encounterId}/complete",
                "/surgery/post-op-handoffs/{encounterId}",
            ],
            "screen_hints": ["Surgery Coordination Board", "Pre-Op Checklist Screen", "Post-Op Handoff Screen"],
            "entity_hints": ["SurgeryCase", "OperationTheatreSlot", "PreOpChecklist", "PostOpHandoff", "InpatientMedicationPlan"],
        },
        "patient_onboarding": {
            "api_hints": ["/patients/admissions/register", "/patients/{id}/onboarding", "/patients/{id}/discharge"],
            "screen_hints": ["Admission Registration Screen", "Discharge Readiness Checklist"],
            "entity_hints": ["Patient", "Admission", "BedAssignment", "DischargePlan"],
        },
        "prescription_management": {
            "api_hints": ["/prescriptions/{id}/validate", "/prescriptions/{id}/renew", "/prescriptions/{id}/dispense"],
            "screen_hints": ["Prescription Verification Screen", "Pharmacy Dispense Workbench"],
            "entity_hints": ["Prescription", "Medication", "AllergyProfile", "DispenseRecord"],
        },
        "record_management": {
            "api_hints": ["/medical-records/{id}", "/medical-records/{id}/update", "/medical-records/{id}/history"],
            "screen_hints": ["Medical Record Overview Screen", "Record Version History Screen"],
            "entity_hints": ["MedicalRecord", "RecordVersion", "Patient", "AuditLog"],
        },
        "reporting_analytics": {
            "api_hints": ["/reports/operational/generate", "/reports/performance/trends", "/reports/dashboard"],
            "screen_hints": ["Operational Reports Screen", "Performance Dashboard Screen"],
            "entity_hints": ["OperationalReport", "KPI", "DashboardSnapshot", "AuditLog"],
        },
        "transaction_processing": {
            "api_hints": ["/billing/invoices/generate", "/billing/payments/process", "/billing/claims/{id}/reconcile"],
            "screen_hints": ["Billing Settlement Screen", "Claim Exception Workbench"],
            "entity_hints": ["Invoice", "Payment", "InsuranceClaim", "AuditLog"],
        },
    },
    "finance": {
        "account_management": {
            "api_hints": ["/accounts", "/accounts/{id}", "/accounts/{id}/status"],
            "screen_hints": ["Account Management Screen"],
            "entity_hints": ["Account", "CustomerProfile", "AuditLog"],
        },
        "transaction_management": {
            "api_hints": ["/transactions", "/transactions/{id}", "/transactions/{id}/settlement"],
            "screen_hints": ["Transaction Operations Screen"],
            "entity_hints": ["Transaction", "Settlement", "AuditLog"],
        },
        "lending": {
            "api_hints": ["/loans", "/loans/{id}", "/loans/{id}/decisions"],
            "screen_hints": ["Loan Processing Screen"],
            "entity_hints": ["LoanApplication", "RiskAssessment", "AuditLog"],
        },
        "finance_compliance": {
            "api_hints": ["/compliance/checks", "/audit/logs"],
            "screen_hints": ["Compliance Review Screen"],
            "entity_hints": ["ComplianceCheck", "AuditLog", "PolicyControl"],
        },
    },
    "ecommerce": {
        "browsing": {
            "api_hints": ["/catalog/search", "/catalog/products/{id}"],
            "screen_hints": ["Product Catalog Screen"],
            "entity_hints": ["Product", "Catalog", "InventoryItem"],
        },
        "checkout": {
            "api_hints": ["/cart", "/checkout", "/orders"],
            "screen_hints": ["Checkout Screen"],
            "entity_hints": ["Cart", "Order", "Payment"],
        },
        "postpurchase": {
            "api_hints": ["/orders/{id}/tracking", "/returns", "/refunds"],
            "screen_hints": ["Post Purchase Support Screen"],
            "entity_hints": ["Order", "Shipment", "ReturnRequest"],
        },
    },
    "school": {
        "admissions": {
            "api_hints": ["/admissions/applications", "/admissions/applications/{id}"],
            "screen_hints": ["Admissions Screen"],
            "entity_hints": ["Application", "Student", "AuditLog"],
        },
        "academics": {
            "api_hints": ["/classes", "/exams", "/grades"],
            "screen_hints": ["Academic Operations Screen"],
            "entity_hints": ["Course", "Exam", "Grade"],
        },
        "fees": {
            "api_hints": ["/fees/invoices", "/fees/payments"],
            "screen_hints": ["Fee Management Screen"],
            "entity_hints": ["FeeInvoice", "Payment", "Student"],
        },
    },
    "generic": {},
}


BA_ACTION_API_HINTS: dict[str, dict[str, dict[str, list[str]]]] = {
    "hospital": {
        "appointment_management": {
            "create": ["/appointments/create"],
            "reschedule": ["/appointments/{id}/reschedule"],
            "cancel": ["/appointments/{id}/cancel"],
            "review": ["/appointments/{id}", "/appointments/queue"],
        },
        "audit_and_compliance": {
            "review": ["/audit/logs/query"],
            "approve": ["/audit/logs/verify", "/compliance/exceptions/{id}/approve"],
            "access": ["/audit/logs/{id}"],
        },
        "clinical_recording": {
            "review": ["/encounters/{id}", "/clinical-records/{id}"],
            "update": ["/encounters/{id}/notes", "/clinical-records/{id}/update"],
            "approve": ["/clinical-records/{id}/sign"],
        },
        "lab_management": {
            "process": ["/labs/samples/{id}/process"],
            "report": ["/labs/results/{id}/release"],
            "review": ["/labs/results/{id}"],
            "acknowledge": ["/labs/critical-alerts/{id}/acknowledge"],
        },
        "patient_monitoring": {
            "monitor": ["/monitoring/vitals/{patientId}"],
            "acknowledge": ["/monitoring/alerts/{id}/acknowledge"],
            "review": ["/monitoring/alerts/{id}"],
        },
        "surgery_and_inpatient_care": {
            "schedule": ["/surgery/theatre-slots", "/surgery/theatre-slots/{id}/book"],
            "complete": ["/surgery/pre-op-checklists/{encounterId}/complete"],
            "handoff": ["/surgery/post-op-handoffs/{encounterId}"],
            "track": ["/surgery/inpatient-medication/{encounterId}"],
            "record": ["/surgery/consultant-round-notes/{encounterId}"],
            "review": ["/surgery/cases/{id}"],
        },
        "patient_onboarding": {
            "register": ["/patients/admissions/register", "/patients/{id}/onboarding"],
            "discharge": ["/patients/{id}/discharge"],
            "update": ["/patients/{id}/demographics/update"],
        },
        "prescription_management": {
            "approve": ["/prescriptions/{id}/validate"],
            "renew": ["/prescriptions/{id}/renew"],
            "dispense": ["/prescriptions/{id}/dispense"],
            "review": ["/prescriptions/{id}"],
        },
        "record_management": {
            "access": ["/medical-records/{id}"],
            "review": ["/medical-records/{id}/history"],
            "update": ["/medical-records/{id}/update"],
        },
        "reporting_analytics": {
            "review": ["/reports/dashboard"],
            "generate": ["/reports/operational/generate", "/reports/performance/trends"],
        },
        "transaction_processing": {
            "generate": ["/billing/invoices/generate"],
            "process": ["/billing/payments/process", "/billing/claims/{id}/reconcile"],
            "review": ["/billing/accounts/{id}"],
        },
    },
    "finance": {
        "account_management": {
            "create": ["/accounts"],
            "update": ["/accounts/{id}"],
            "review": ["/accounts/{id}"],
        },
        "transaction_management": {
            "process": ["/transactions", "/transactions/{id}/settlement"],
            "review": ["/transactions/{id}"],
        },
        "lending": {
            "create": ["/loans"],
            "approve": ["/loans/{id}/decision"],
            "review": ["/loans/{id}"],
        },
        "finance_compliance": {
            "review": ["/compliance/checks", "/audit/logs"],
            "approve": ["/compliance/checks/{id}/approve"],
        },
    },
    "ecommerce": {
        "browsing": {
            "review": ["/catalog/products/{id}", "/catalog/search"],
        },
        "checkout": {
            "create": ["/cart", "/orders"],
            "process": ["/checkout", "/payments"],
        },
        "postpurchase": {
            "review": ["/orders/{id}", "/orders/{id}/tracking"],
            "process": ["/returns", "/refunds"],
        },
    },
    "school": {
        "admissions": {
            "create": ["/admissions/applications"],
            "review": ["/admissions/applications/{id}"],
        },
        "academics": {
            "review": ["/classes", "/grades"],
            "update": ["/grades/{id}"],
        },
        "fees": {
            "generate": ["/fees/invoices"],
            "process": ["/fees/payments"],
            "review": ["/fees/invoices/{id}"],
        },
    },
    "generic": {},
}


BA_FLOW_REWRITES: dict[str, dict[str, tuple[str, str, str]]] = {
    "hospital": {
        "emergency intake": ("record emergency intake", "Emergency Intake", "urgent arrivals are registered safely and quickly"),
        "follow-up recommendation": ("document follow-up recommendations", "Follow-up Recommendation", "care continuity is clearly communicated"),
        "critical result flagging": ("flag critical lab results", "Critical Lab Result", "urgent abnormalities are escalated quickly"),
        "prescription generation": ("generate a prescription", "Prescription", "medication orders are issued accurately"),
        "invoice generation": ("generate an invoice", "Invoice", "charges are billed accurately"),
        "role-based access control": ("configure role-based access controls", "Access Control Policy", "patient data remains protected"),
        "token and queue management": ("manage appointment tokens and queue order", "Queue Token", "patient flow remains orderly and visible"),
        "consent tracking": ("record patient consent decisions", "Consent Record", "privacy choices remain auditable"),
        "returning patient lookup": ("find returning patient records", "Patient Record", "repeat visits are handled quickly"),
        "walk-in patient handling": ("register walk-in patients", "Walk-in Registration", "unscheduled arrivals are processed efficiently"),
        "insurance claim tagging": ("tag encounters for insurance claims", "Insurance Claim", "payer workflows remain accurate"),
        "dispense history": ("review medication dispense history", "Dispense History", "prior dispensing remains traceable"),
        "reschedule appointment": ("reschedule an appointment", "Appointment", "visit timing stays accurate"),
        "lab test ordering": ("order lab tests", "Order Lab Tests", "diagnostic requests are queued accurately and clinicians receive traceable test orders"),
        "doctor schedule setup": ("set up doctor schedules", "Set Up Doctor Schedules", "provider availability is published accurately for downstream appointment booking"),
        "sample collection tracking": ("track sample collection status", "Track Sample Collection", "sample custody is visible end-to-end and collection delays are detected early"),
        "bed allocation": ("allocate inpatient beds", "Allocate Inpatient Beds", "admitted patients are placed in suitable beds without handoff delays"),
        "ward transfer": ("transfer patients across wards", "Transfer Patients Across Wards", "care teams maintain continuity during intra-hospital transfers"),
        "admission approval": ("approve patient admissions", "Approve Patient Admissions", "inpatient admissions are authorized with complete clinical and administrative checks"),
        "discharge processing": ("process patient discharges", "Process Patient Discharges", "patients leave with complete instructions, medications, and follow-up readiness"),
        "substitution warning": ("validate substitution warnings", "Validate Medicine Substitution Warnings", "substitutions are clinically safe and pharmacist-approved before dispensing"),
        "download invoices": ("download billing invoices", "Download Billing Invoices", "patients and staff retrieve accurate invoices without billing reconciliation delays"),
        "view appointments": ("view appointments", "View Appointments", "upcoming visits are visible for planning and scheduling changes"),
        "view lab reports": ("view lab reports", "View Lab Reports", "diagnostic results are visible for timely treatment decisions"),
        "view prescriptions": ("view prescriptions", "View Prescriptions", "active medications are reviewed accurately before care actions"),
        "cancel appointment": ("cancel appointments", "Cancel Appointments", "canceled slots are released immediately and no-show risk is reduced"),
        "receive reminders and notifications": ("send appointment and care reminders", "Send Care Reminders", "patients receive timely reminders that reduce no-shows and missed follow-ups"),
        "appointment reminders": ("send appointment and care reminders", "Send Care Reminders", "patients receive timely reminders that reduce no-shows and missed follow-ups"),
        "consultant round notes": ("record consultant round notes", "Consultant Round Notes", "consultant assessments are documented accurately for inpatient care continuity"),
        "discharge readiness review": ("review discharge readiness", "Discharge Readiness Review", "discharge blockers are resolved before patients leave inpatient care"),
        "operation theatre scheduling": ("schedule operation theatre slots", "Operation Theatre Slot", "surgery teams coordinate theatre availability without scheduling conflicts"),
        "pre-op checklist completion": ("complete pre-op checklists", "Pre-Op Checklist", "surgical readiness is verified before operation theatre handoff"),
        "post-op monitoring handoff": ("handoff post-op monitoring", "Post-Op Monitoring Handoff", "post-surgery observation responsibilities are transferred safely"),
        "drug interaction warning": ("review drug interaction warnings", "Drug Interaction Warning", "unsafe medication combinations are identified before dispensing"),
        "discharge bill clearance": ("clear discharge bills", "Discharge Bill Clearance", "financial clearance is completed before discharge closure"),
        "inpatient medication tracking": ("track inpatient medication administration", "Inpatient Medication Administration", "ward medication activity remains traceable during inpatient care"),
        "new patient registration": ("register new patients", "New Patient Registration", "patient records are created with validated front-desk details"),
        "manage users": ("administer user accounts and roles", "User Account Administration", "access control changes remain auditable"),
        "user account administration": ("administer user accounts and roles", "User Account Administration", "access control changes remain auditable"),
        "role assignment": ("assign user roles", "Role Assignment", "permissions are granted according to approved role policy"),
    },
    "finance": {
        "account opening": ("open customer accounts", "Customer Account", "new financial relationships are created with compliant onboarding"),
        "fund transfer": ("process fund transfers", "Fund Transfer", "money movement is settled accurately and traceably"),
        "loan approval": ("approve loan applications", "Loan Approval", "credit decisions are made with auditable underwriting controls"),
        "loan origination": ("originate loan applications", "Loan Application", "loan requests are captured with complete underwriting data"),
        "loan repayment oversight": ("monitor loan repayments", "Loan Repayment", "delinquency risk is detected early and managed proactively"),
    },
    "ecommerce": {
        "product search": ("search products", "Product Search", "customers find relevant products quickly"),
        "product detail view": ("view product details", "Product Detail", "purchase decisions are made with accurate catalog information"),
        "cart review": ("review shopping carts", "Shopping Cart", "buyers confirm order contents before payment"),
        "payment confirmation": ("confirm payments", "Payment Confirmation", "orders are finalized with verified payment status"),
        "order tracking": ("track orders", "Order Tracking", "post-purchase visibility remains accurate"),
        "returns": ("process returns", "Return Request", "customer return workflows are handled consistently"),
        "refund handling": ("handle refunds", "Refund", "refund outcomes remain transparent and auditable"),
    },
    "school": {
        "admission application": ("submit admission applications", "Admission Application", "student intake is recorded consistently"),
        "course enrollment": ("enroll students in courses", "Course Enrollment", "academic scheduling remains accurate"),
        "exam scheduling": ("schedule exams", "Exam Schedule", "assessment timelines are managed predictably"),
        "fee payment": ("process fee payments", "Fee Payment", "tuition settlements are recorded accurately"),
    },
    "generic": {},
}


BA_FLOW_JOURNEY_OVERRIDES: dict[str, dict[str, str]] = {
    "hospital": {
        "view appointments": "appointment_management",
        "view appointment": "appointment_management",
        "appointments view": "appointment_management",
        "appointment view": "appointment_management",
        "view prescriptions": "prescription_management",
        "view lab reports": "lab_management",
        "download invoices": "transaction_processing",
        "receive reminders and notifications": "appointment_management",
        "appointment reminders": "appointment_management",
        "guardian and emergency contact capture": "patient_onboarding",
        "capture guardian and emergency contact": "patient_onboarding",
        "capture guardian and emergency contacts": "patient_onboarding",
        "emergency contact and guardian capture": "patient_onboarding",
        "returning patient lookup": "patient_onboarding",
        "lookup returning patient": "patient_onboarding",
        "lookup returning patients": "patient_onboarding",
        "walk-in patient handling": "patient_onboarding",
        "walk in patient handling": "patient_onboarding",
        "walk-in patients handling": "patient_onboarding",
        "register walk-in patients": "patient_onboarding",
        "demographic update": "patient_onboarding",
        "update demographics": "patient_onboarding",
        "update demographic information": "patient_onboarding",
        "consultant round notes": "surgery_and_inpatient_care",
        "new patient registration": "patient_onboarding",
        "bed allocation": "patient_onboarding",
        "discharge readiness review": "patient_monitoring",
        "dispense history": "prescription_management",
        "manage users": "audit_and_compliance",
        "user account administration": "audit_and_compliance",
        "role assignment": "audit_and_compliance",
        "consent tracking": "audit_and_compliance",
        "audit logging": "audit_and_compliance",
        "department and user administration": "audit_and_compliance",
        "department user administration": "audit_and_compliance",
        "user management": "audit_and_compliance",
        "clinical note access by authorized roles": "clinical_recording",
        "view medical records": "record_management",
        "medical record access": "record_management",
        "patient record access": "record_management",
        "record access by authorized roles": "record_management",
        "operation theatre scheduling": "surgery_and_inpatient_care",
        "pre-op checklist completion": "surgery_and_inpatient_care",
        "post-op monitoring handoff": "surgery_and_inpatient_care",
        "drug interaction warning": "prescription_management",
        "discharge bill clearance": "transaction_processing",
        "inpatient medication tracking": "surgery_and_inpatient_care",
    },
    "finance": {
        "account opening": "account_management",
        "account maintenance": "account_management",
        "account closure": "account_management",
        "fund transfer": "transaction_management",
        "cash deposit": "transaction_management",
        "cash withdrawal": "transaction_management",
        "loan origination": "lending",
        "loan approval": "lending",
        "loan repayment oversight": "lending",
    },
    "ecommerce": {
        "product search": "browsing",
        "product detail view": "browsing",
        "inventory visibility": "browsing",
        "cart review": "checkout",
        "checkout": "checkout",
        "payment confirmation": "checkout",
        "order tracking": "postpurchase",
        "returns": "postpurchase",
        "refund handling": "postpurchase",
    },
    "school": {
        "admission application": "admissions",
        "course enrollment": "academics",
        "exam scheduling": "academics",
        "fee payment": "fees",
    },
    "generic": {},
}

BA_FLOW_JOURNEY_OVERRIDE_ALIASES: dict[str, dict[str, str]] = {
    "hospital": {
        "view appointments": "view appointments",
        "view appointment": "view appointments",
        "appointments view": "view appointments",
        "appointment view": "view appointments",
        "guardian and emergency contact capture": "guardian and emergency contact capture",
        "capture guardian and emergency contact": "guardian and emergency contact capture",
        "capture guardian and emergency contacts": "guardian and emergency contact capture",
        "emergency contact and guardian capture": "guardian and emergency contact capture",
        "returning patient lookup": "returning patient lookup",
        "lookup returning patient": "returning patient lookup",
        "lookup returning patients": "returning patient lookup",
        "walk-in patient handling": "walk-in patient handling",
        "walk in patient handling": "walk-in patient handling",
        "walkin patient handling": "walk-in patient handling",
        "walk-in patients handling": "walk-in patient handling",
        "register walk-in patients": "walk-in patient handling",
        "reschedule appointment": "reschedule appointment",
        "reschedule an appointment": "reschedule appointment",
        "reschedule appointments": "reschedule appointment",
        "appointment rescheduling": "reschedule appointment",
        "demographic update": "demographic update",
        "update demographics": "demographic update",
        "update demographic information": "demographic update",
        "consultant round notes": "consultant round notes",
        "new patient registration": "new patient registration",
        "bed allocation": "bed allocation",
        "discharge readiness review": "discharge readiness review",
        "dispense history": "dispense history",
        "manage users": "manage users",
        "manages users": "manage users",
        "user account administration": "user account administration",
        "role assignment": "role assignment",
        "consent tracking": "consent tracking",
        "audit logging": "audit logging",
        "department and user administration": "department and user administration",
        "department user administration": "department and user administration",
        "user management": "user management",
        "clinical note access by authorized roles": "clinical note access by authorized roles",
        "view medical records": "view medical records",
        "medical record access": "medical record access",
        "patient record access": "patient record access",
        "record access by authorized roles": "record access by authorized roles",
        "operation theatre scheduling": "operation theatre scheduling",
        "pre-op checklist completion": "pre-op checklist completion",
        "pre op checklist completion": "pre-op checklist completion",
        "post-op monitoring handoff": "post-op monitoring handoff",
        "post op monitoring handoff": "post-op monitoring handoff",
        "drug interaction warning": "drug interaction warning",
        "discharge bill clearance": "discharge bill clearance",
        "inpatient medication tracking": "inpatient medication tracking",
    },
    "finance": {},
    "ecommerce": {},
    "school": {},
    "generic": {},
}


BA_FLOW_PREFERRED_PERSONAS: dict[str, dict[str, list[str]]] = {
    "hospital": {
        "consultant round notes": ["Doctor"],
        "new patient registration": ["Receptionist"],
        "biometric registration": ["Receptionist", "Patient"],
        "bed allocation": ["Receptionist", "Hospital Admin", "Nurse"],
        "discharge readiness review": ["Nurse", "Doctor"],
        "clinical handoff": ["Nurse", "Doctor"],
        "offline data sync": ["Nurse", "Doctor", "Hospital Admin"],
        "discharge summary": ["Doctor", "Nurse"],
        "dispense history": ["Pharmacist"],
        "manage users": ["Hospital Admin"],
        "department and user administration": ["Hospital Admin"],
        "department user administration": ["Hospital Admin"],
        "user management": ["Hospital Admin"],
        "user account administration": ["Hospital Admin"],
        "role assignment": ["Hospital Admin"],
        "consent tracking": ["Hospital Admin", "Doctor"],
        "audit logging": ["Auditor", "Data Protection Officer", "Hospital Admin"],
        "audit log review": ["Auditor", "Data Protection Officer"],
        "clinical note access by authorized roles": ["Doctor", "Nurse"],
        "view medical records": ["Doctor", "Hospital Admin"],
        "medical record access": ["Doctor", "Hospital Admin"],
        "patient record access": ["Doctor", "Hospital Admin"],
        "record access by authorized roles": ["Doctor", "Hospital Admin"],
        "operation theatre scheduling": ["Surgical Coordinator", "Surgical Lead"],
        "ot scheduling": ["Surgical Coordinator", "Surgical Lead"],
        "pre-op checklist": ["Surgical Coordinator", "Surgical Lead", "Nurse"],
        "pre-op checklist completion": ["Surgical Coordinator", "Surgical Lead", "Nurse"],
        "post-op monitoring handoff": ["Nurse", "Doctor"],
        "vitals monitoring": ["Nurse", "Doctor", "Surgical Lead"],
        "ward transfer": ["Surgical Coordinator", "Nurse", "Doctor"],
        "drug interaction warning": ["Pharmacist"],
        "discharge bill clearance": ["Welfare Officer", "Hospital Admin"],
        "invoice generation": ["Hospital Admin", "Welfare Officer"],
        "insurance pre-auth": ["Welfare Officer", "Hospital Admin"],
        "zakat fund allocation": ["Welfare Officer", "Hospital Admin"],
        "bill clearance": ["Welfare Officer", "Hospital Admin"],
        "prescription verification": ["Pharmacist", "Doctor"],
        "narcotics log": ["Pharmacist", "Auditor"],
        "dispensing": ["Pharmacist", "Nurse"],
        "stock reorder": ["Pharmacist", "Hospital Admin"],
        "lab test ordering": ["Doctor", "Lab Technician"],
        "sample tracking": ["Lab Technician"],
        "result escalation": ["Lab Technician", "Doctor", "Nurse"],
        "image viewing": ["Radiologist", "Doctor"],
        "appointment reminders": ["Receptionist", "Patient"],
        "telemedicine video": ["Doctor", "Patient"],
        "discharge alerts": ["Nurse", "Patient", "Doctor"],
        "rbac policy enforcement": ["Hospital Admin", "Data Protection Officer"],
        "mfa setup": ["Hospital Admin", "Data Protection Officer"],
        "inpatient medication tracking": ["Nurse"],
    },
    "finance": {},
    "ecommerce": {},
    "school": {},
    "generic": {},
}


BA_FLOW_FORBIDDEN_PERSONAS: dict[str, dict[str, set[str]]] = {
    "hospital": {
        "consultant round notes": {"Patient"},
        "discharge readiness review": {"Patient"},
        "dispense history": {"Doctor"},
        "new patient registration": {"Patient", "Nurse"},
        "bed allocation": {"Patient"},
        "view medical records": {"Patient"},
        "medical record access": {"Patient"},
        "patient record access": {"Patient"},
        "record access by authorized roles": {"Patient"},
    },
    "finance": {},
    "ecommerce": {},
    "school": {},
    "generic": {},
}

BA_FLOW_PERSONA_RULES: dict[str, dict[str, dict[str, Any]]] = {
    "hospital": {
        "emergency intake": {
            "preferred": "Receptionist",
            "allowed": ["Receptionist", "Nurse"],
            "forbidden": ["Patient", "Hospital Admin"],
        },
        "triage prioritization": {
            "preferred": "Nurse",
            "allowed": ["Nurse", "Doctor"],
            "forbidden": ["Patient", "Receptionist", "Hospital Admin"],
        },
        "admission approval": {
            "preferred": "Doctor",
            "allowed": ["Doctor", "Hospital Admin"],
            "forbidden": ["Patient"],
        },
        "dispense history": {
            "preferred": "Pharmacist",
            "allowed": ["Pharmacist", "Doctor"],
            "forbidden": ["Patient", "Receptionist"],
        },
    },
    "finance": {},
    "ecommerce": {},
    "school": {},
    "generic": {},
}


MUST_BE_STANDALONE_FLOWS: dict[str, set[str]] = {
    "hospital": {
        "walk-in patient handling",
        "reschedule appointment",
        "pre-op checklist completion",
        "post-op monitoring handoff",
        "triage prioritization",
        "admission approval",
        "insurance claim tagging",
    },
    "finance": set(),
    "ecommerce": set(),
    "school": set(),
    "generic": set(),
}


def get_critical_flows(domain: str) -> set[str]:
    canon = canonical_ba_domain(domain)
    return set(BA_CRITICAL_FLOWS.get(canon, set()))


def get_normal_priority_flows(domain: str) -> set[str]:
    canon = canonical_ba_domain(domain)
    return set(BA_NORMAL_PRIORITY_FLOWS.get(canon, set()))


def get_required_slots(domain: str) -> list[dict[str, str]]:
    canon = canonical_ba_domain(domain)
    return [dict(row) for row in list(BA_REQUIRED_STORY_SLOTS.get(canon, []))]


def get_journey_persona_map(domain: str) -> dict[str, list[str]]:
    canon = canonical_ba_domain(domain)
    source = BA_JOURNEY_PERSONA_MAP.get(canon, {})
    return {str(k): list(v or []) for k, v in source.items()}


def get_trace_defaults(domain: str, journey: str) -> dict[str, list[str]]:
    canon = canonical_ba_domain(domain)
    j = _norm_text(journey).replace(" ", "_")
    source = dict(BA_TRACE_DEFAULTS.get(canon, {}).get(j, {}))
    return {
        "api_hints": list(source.get("api_hints") or []),
        "screen_hints": list(source.get("screen_hints") or []),
        "entity_hints": list(source.get("entity_hints") or []),
    } if source else {}


def get_action_api_hints(domain: str, journey: str, action: str) -> list[str]:
    canon = canonical_ba_domain(domain)
    j = _norm_text(journey).replace(" ", "_")
    a = _norm_text(action)
    mapping = BA_ACTION_API_HINTS.get(canon, {}).get(j, {})
    return list(mapping.get(a, []))


def get_flow_rewrite(domain: str, flow: str) -> tuple[str, str, str] | None:
    canon = canonical_ba_domain(domain)
    norm_flow = _norm_text(flow)
    rewrites = BA_FLOW_REWRITES.get(canon, {})
    return rewrites.get(norm_flow)


def get_flow_journey_override(domain: str, flow: str) -> str | None:
    canon = canonical_ba_domain(domain)
    norm_flow = _norm_text(flow)
    overrides = BA_FLOW_JOURNEY_OVERRIDES.get(canon, {})
    direct = overrides.get(norm_flow)
    if direct:
        return direct
    alias_key = BA_FLOW_JOURNEY_OVERRIDE_ALIASES.get(canon, {}).get(norm_flow)
    if alias_key:
        return overrides.get(alias_key)
    return None


def _flow_policy_key(domain: str, flow: str) -> str:
    canon = canonical_ba_domain(domain)
    norm_flow = _norm_text(flow)
    alias_key = BA_FLOW_JOURNEY_OVERRIDE_ALIASES.get(canon, {}).get(norm_flow)
    return alias_key or norm_flow


SPECIALIZED_HOSPITAL_FLOW_PERSONAS: dict[str, list[str]] = {
    "mass casualty intake": ["Triage Specialist", "Anesthesiologist"],
    "triage re-assessment": ["Triage Specialist"],
    "trauma bay assignment": ["Triage Specialist", "Anesthesiologist"],
    "real-time acuity dashboard": ["Triage Specialist"],
    "ventilator telemetry tracking": ["Medical Bio-Engineer"],
    "preventive maintenance scheduling": ["Medical Bio-Engineer"],
    "critical device failure alerts": ["Medical Bio-Engineer"],
    "patient meal plan creation": ["Dietician"],
    "allergen-safe kitchen orders": ["Dietician"],
    "nasogastric feed calculation": ["Dietician"],
    "outbreak cluster detection": ["Epidemiologist"],
    "notifiable disease reporting": ["Epidemiologist"],
    "sterilization cycle logging": ["Epidemiologist", "Waste Management Supervisor"],
    "medico-legal case tagging": ["Hospital Legal Counsel"],
    "incident report filing": ["Hospital Legal Counsel", "QA Specialist"],
    "malpractice claim documentation": ["Hospital Legal Counsel"],
    "mobility goal tracking": ["Physiotherapist"],
    "long-term rehab scheduling": ["Physiotherapist"],
    "psychological assessment logging": ["Mental Health Counselor"],
    "private donor tracking": ["Donor Relations Manager"],
    "endowment fund utilization": ["Donor Relations Manager"],
    "dedicated ward naming rights management": ["Donor Relations Manager"],
}


def get_flow_preferred_personas(domain: str, flow: str) -> list[str]:
    canon = canonical_ba_domain(domain)
    key = _norm_text(flow)
    if canon == "hospital" and key in SPECIALIZED_HOSPITAL_FLOW_PERSONAS:
        return list(SPECIALIZED_HOSPITAL_FLOW_PERSONAS[key])
    policy_key = _flow_policy_key(canon, flow)
    return list(BA_FLOW_PREFERRED_PERSONAS.get(canon, {}).get(policy_key, []))


def get_flow_forbidden_personas(domain: str, flow: str) -> set[str]:
    canon = canonical_ba_domain(domain)
    key = _flow_policy_key(canon, flow)
    forbidden = set(BA_FLOW_FORBIDDEN_PERSONAS.get(canon, {}).get(key, set()))
    rule_forbidden = {
        str(x).strip()
        for x in list((BA_FLOW_PERSONA_RULES.get(canon, {}).get(key, {}) or {}).get("forbidden") or [])
        if str(x).strip()
    }
    return forbidden | rule_forbidden


def get_flow_persona_rule(domain: str, flow: str) -> dict[str, Any]:
    canon = canonical_ba_domain(domain)
    key = _flow_policy_key(canon, flow)
    rule = dict(BA_FLOW_PERSONA_RULES.get(canon, {}).get(key, {}) or {})
    if not rule:
        return {}
    preferred = str(rule.get("preferred") or "").strip()
    allowed = [str(x).strip() for x in list(rule.get("allowed") or []) if str(x).strip()]
    forbidden = [str(x).strip() for x in list(rule.get("forbidden") or []) if str(x).strip()]
    return {
        "preferred": preferred,
        "allowed": allowed,
        "forbidden": forbidden,
    }


def get_flow_allowed_personas(domain: str, flow: str) -> list[str]:
    rule = get_flow_persona_rule(domain, flow)
    return list(rule.get("allowed") or [])


def get_must_be_standalone_flows(domain: str) -> set[str]:
    canon = canonical_ba_domain(domain)
    return set(MUST_BE_STANDALONE_FLOWS.get(canon, set()))


__all__ = [
    "BA_ACTION_API_HINTS",
    "BA_CRITICAL_FLOWS",
    "BA_FLOW_JOURNEY_OVERRIDES",
    "BA_FLOW_JOURNEY_OVERRIDE_ALIASES",
    "BA_FLOW_PERSONA_RULES",
    "BA_FLOW_FORBIDDEN_PERSONAS",
    "BA_FLOW_PREFERRED_PERSONAS",
    "BA_FLOW_REWRITES",
    "MUST_BE_STANDALONE_FLOWS",
    "BA_JOURNEY_PERSONA_MAP",
    "BA_NORMAL_PRIORITY_FLOWS",
    "BA_REQUIRED_STORY_SLOTS",
    "BA_TRACE_DEFAULTS",
    "canonical_ba_domain",
    "get_action_api_hints",
    "get_critical_flows",
    "get_flow_allowed_personas",
    "get_flow_journey_override",
    "get_flow_forbidden_personas",
    "get_flow_persona_rule",
    "get_flow_preferred_personas",
    "get_flow_rewrite",
    "get_must_be_standalone_flows",
    "get_journey_persona_map",
    "get_normal_priority_flows",
    "get_required_slots",
    "get_trace_defaults",
]
