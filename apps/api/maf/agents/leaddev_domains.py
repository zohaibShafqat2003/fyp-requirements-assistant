# -*- coding: utf-8 -*-
"""
Domain-specific configuration for the DET LeadDev agent (and other agents).

Each supported domain has:
- Resource field definitions (columns per entity)
- FK relationship hints
- Keyword-based dependency inference
- Service boundary descriptions
- Read-only persona sets
- Role → journey mappings (used by System Analyst)

Supported domains: hospital, ecommerce, education, hr, finance.
Unknown domains fall back to a generic profile.
"""

from __future__ import annotations

import re
from typing import Any

# ── Domain alias resolver ────────────────────────────────────────────────────

_DOMAIN_ALIASES: dict[str, str] = {
    # healthcare
    "hospital": "hospital", "healthcare": "hospital", "medical": "hospital",
    "clinic": "hospital", "clinical": "hospital", "health": "hospital",
    # ecommerce
    "ecommerce": "ecommerce", "e commerce": "ecommerce", "retail": "ecommerce",
    "shopping": "ecommerce", "marketplace": "ecommerce", "online store": "ecommerce",
    "store": "ecommerce",
    # education
    "education": "education", "school": "education", "university": "education",
    "lms": "education", "academy": "education", "learning": "education",
    "college": "education",
    # hr
    "hr": "hr", "human resource": "hr", "workforce": "hr",
    "people management": "hr", "talent": "hr",
    # finance
    "finance": "finance", "banking": "finance", "fintech": "finance",
    "insurance": "finance", "lending": "finance",
    # real estate
    "real estate": "realestate", "property": "realestate",
}


def resolve_domain(raw: str) -> str:
    """Map a free-text domain string to a canonical domain key."""
    low = re.sub(r"[^a-z0-9]+", " ", raw.strip().lower()).strip()
    for alias, canon in _DOMAIN_ALIASES.items():
        if alias in low:
            return canon
    return "generic"


# ── Infrastructure resource fields (always present, domain-agnostic) ─────────

INFRA_RESOURCE_FIELDS: dict[str, list[dict[str, Any]]] = {
    "user": [
        {"name": "username", "type": "varchar(100)", "constraints": ["UNIQUE", "NOT NULL"]},
        {"name": "email", "type": "varchar(255)", "constraints": ["UNIQUE", "NOT NULL", "ENCRYPTED_PII"]},
        {"name": "password_hash", "type": "varchar(255)", "constraints": ["NOT NULL"]},
        {"name": "role", "type": "varchar(64)", "constraints": ["NOT NULL", "INDEX"]},
        {"name": "last_login_at", "type": "timestamp", "constraints": ["NULLABLE"]},
        {"name": "is_active", "type": "boolean", "constraints": ["NOT NULL", "DEFAULT true"]},
        {"name": "refresh_token_hash", "type": "varchar(255)", "constraints": ["NULLABLE"]},
    ],
    "audit-logs": [
        {"name": "actor_id", "type": "uuid", "constraints": ["NOT NULL", "FK→User"]},
        {"name": "action", "type": "varchar(64)", "constraints": ["NOT NULL", "INDEX"]},
        {"name": "resource_type", "type": "varchar(64)", "constraints": ["NOT NULL", "INDEX"]},
        {"name": "resource_id", "type": "uuid", "constraints": ["NOT NULL"]},
        {"name": "diff_json", "type": "jsonb", "constraints": []},
        {"name": "prev_hash", "type": "varchar(64)", "constraints": ["NOT NULL"]},
        {"name": "row_hash", "type": "varchar(64)", "constraints": ["NOT NULL", "UNIQUE"]},
        {"name": "ip_address", "type": "varchar(45)", "constraints": []},
    ],
    "notification": [
        {"name": "recipient_id", "type": "uuid", "constraints": ["NOT NULL", "FK→User"]},
        {"name": "channel", "type": "varchar(16)", "constraints": ["NOT NULL"]},
        {"name": "subject", "type": "varchar(255)", "constraints": ["NOT NULL"]},
        {"name": "body", "type": "text", "constraints": ["NOT NULL"]},
        {"name": "sent_at", "type": "timestamp", "constraints": ["NULLABLE"]},
        {"name": "read_at", "type": "timestamp", "constraints": ["NULLABLE"]},
    ],
    "system-setting": [
        {"name": "key", "type": "varchar(100)", "constraints": ["UNIQUE", "NOT NULL"]},
        {"name": "value", "type": "jsonb", "constraints": ["NOT NULL"]},
        {"name": "description", "type": "text", "constraints": []},
    ],
}


# ── Domain-specific resource field libraries ─────────────────────────────────

DOMAIN_RESOURCE_FIELDS: dict[str, dict[str, list[dict[str, Any]]]] = {
    # ── Hospital / Healthcare ────────────────────────────────────────────────
    "hospital": {
        "patient": [
            {"name": "first_name", "type": "varchar(100)", "constraints": ["NOT NULL"]},
            {"name": "last_name", "type": "varchar(100)", "constraints": ["NOT NULL"]},
            {"name": "date_of_birth", "type": "date", "constraints": ["NOT NULL"]},
            {"name": "gender", "type": "varchar(16)", "constraints": []},
            {"name": "contact_number", "type": "varchar(20)", "constraints": ["ENCRYPTED_PHI"]},
            {"name": "email", "type": "varchar(255)", "constraints": ["UNIQUE", "ENCRYPTED_PHI"]},
            {"name": "blood_type", "type": "varchar(8)", "constraints": []},
            {"name": "mrn", "type": "varchar(20)", "constraints": ["UNIQUE", "NOT NULL", "INDEX"]},
        ],
        "doctor": [
            {"name": "first_name", "type": "varchar(100)", "constraints": ["NOT NULL"]},
            {"name": "last_name", "type": "varchar(100)", "constraints": ["NOT NULL"]},
            {"name": "specialization", "type": "varchar(100)", "constraints": ["NOT NULL"]},
            {"name": "license_number", "type": "varchar(50)", "constraints": ["UNIQUE", "NOT NULL"]},
            {"name": "department", "type": "varchar(100)", "constraints": []},
        ],
        "lab": [
            {"name": "test_name", "type": "varchar(200)", "constraints": ["NOT NULL"]},
            {"name": "patient_id", "type": "uuid", "constraints": ["NOT NULL", "FK→Patient"]},
            {"name": "ordered_by", "type": "uuid", "constraints": ["NOT NULL", "FK→Doctor"]},
            {"name": "result_value", "type": "text", "constraints": []},
            {"name": "result_date", "type": "timestamp", "constraints": []},
        ],
        "prescription": [
            {"name": "patient_id", "type": "uuid", "constraints": ["NOT NULL", "FK→Patient"]},
            {"name": "doctor_id", "type": "uuid", "constraints": ["NOT NULL", "FK→Doctor"]},
            {"name": "medication", "type": "varchar(200)", "constraints": ["NOT NULL"]},
            {"name": "dosage", "type": "varchar(100)", "constraints": ["NOT NULL"]},
            {"name": "frequency", "type": "varchar(100)", "constraints": ["NOT NULL"]},
        ],
        "appointment": [
            {"name": "patient_id", "type": "uuid", "constraints": ["NOT NULL", "FK→Patient"]},
            {"name": "doctor_id", "type": "uuid", "constraints": ["NOT NULL", "FK→Doctor"]},
            {"name": "scheduled_at", "type": "timestamp", "constraints": ["NOT NULL"]},
            {"name": "reason", "type": "text", "constraints": []},
            {"name": "slot_lock", "type": "boolean", "constraints": ["NOT NULL", "DEFAULT false"]},
        ],
        "billing": [
            {"name": "patient_id", "type": "uuid", "constraints": ["NOT NULL", "FK→Patient"]},
            {"name": "amount", "type": "decimal(12,2)", "constraints": ["NOT NULL"]},
            {"name": "currency", "type": "varchar(3)", "constraints": ["NOT NULL", "DEFAULT 'USD'"]},
            {"name": "payment_method", "type": "varchar(32)", "constraints": []},
            {"name": "invoice_number", "type": "varchar(50)", "constraints": ["UNIQUE", "NOT NULL"]},
        ],
        "refill-request": [
            {"name": "prescription_id", "type": "uuid", "constraints": ["NOT NULL", "FK→Prescription"]},
            {"name": "patient_id", "type": "uuid", "constraints": ["NOT NULL", "FK→Patient"]},
            {"name": "requested_at", "type": "timestamp", "constraints": ["NOT NULL", "DEFAULT now()"]},
            {"name": "approved_by", "type": "uuid", "constraints": ["NULLABLE", "FK→Doctor"]},
            {"name": "refill_count", "type": "integer", "constraints": ["NOT NULL", "DEFAULT 1"]},
            {"name": "notes", "type": "text", "constraints": []},
        ],
    },

    # ── E-commerce / Retail ──────────────────────────────────────────────────
    "ecommerce": {
        "product": [
            {"name": "name", "type": "varchar(200)", "constraints": ["NOT NULL"]},
            {"name": "sku", "type": "varchar(50)", "constraints": ["UNIQUE", "NOT NULL", "INDEX"]},
            {"name": "price", "type": "decimal(12,2)", "constraints": ["NOT NULL"]},
            {"name": "currency", "type": "varchar(3)", "constraints": ["NOT NULL", "DEFAULT 'USD'"]},
            {"name": "description", "type": "text", "constraints": []},
            {"name": "stock_quantity", "type": "integer", "constraints": ["NOT NULL", "DEFAULT 0"]},
            {"name": "is_published", "type": "boolean", "constraints": ["NOT NULL", "DEFAULT false"]},
        ],
        "order": [
            {"name": "customer_id", "type": "uuid", "constraints": ["NOT NULL", "FK→Customer"]},
            {"name": "order_number", "type": "varchar(50)", "constraints": ["UNIQUE", "NOT NULL"]},
            {"name": "total_amount", "type": "decimal(12,2)", "constraints": ["NOT NULL"]},
            {"name": "currency", "type": "varchar(3)", "constraints": ["NOT NULL", "DEFAULT 'USD'"]},
            {"name": "shipping_address", "type": "text", "constraints": ["NOT NULL"]},
            {"name": "payment_status", "type": "varchar(32)", "constraints": ["NOT NULL", "DEFAULT 'pending'"]},
            {"name": "fulfillment_status", "type": "varchar(32)", "constraints": ["NOT NULL", "DEFAULT 'unfulfilled'"]},
        ],
        "customer": [
            {"name": "first_name", "type": "varchar(100)", "constraints": ["NOT NULL"]},
            {"name": "last_name", "type": "varchar(100)", "constraints": ["NOT NULL"]},
            {"name": "email", "type": "varchar(255)", "constraints": ["UNIQUE", "NOT NULL", "ENCRYPTED_PII"]},
            {"name": "phone", "type": "varchar(20)", "constraints": ["ENCRYPTED_PII"]},
            {"name": "shipping_address", "type": "text", "constraints": []},
        ],
        "cart": [
            {"name": "customer_id", "type": "uuid", "constraints": ["NOT NULL", "FK→Customer"]},
            {"name": "expires_at", "type": "timestamp", "constraints": ["NULLABLE"]},
        ],
        "payment": [
            {"name": "order_id", "type": "uuid", "constraints": ["NOT NULL", "FK→Order"]},
            {"name": "amount", "type": "decimal(12,2)", "constraints": ["NOT NULL"]},
            {"name": "currency", "type": "varchar(3)", "constraints": ["NOT NULL"]},
            {"name": "payment_method", "type": "varchar(32)", "constraints": ["NOT NULL"]},
            {"name": "transaction_ref", "type": "varchar(100)", "constraints": ["UNIQUE"]},
        ],
        "review": [
            {"name": "product_id", "type": "uuid", "constraints": ["NOT NULL", "FK→Product"]},
            {"name": "customer_id", "type": "uuid", "constraints": ["NOT NULL", "FK→Customer"]},
            {"name": "rating", "type": "integer", "constraints": ["NOT NULL"]},
            {"name": "comment", "type": "text", "constraints": []},
        ],
        "category": [
            {"name": "name", "type": "varchar(100)", "constraints": ["NOT NULL"]},
            {"name": "slug", "type": "varchar(100)", "constraints": ["UNIQUE", "NOT NULL"]},
            {"name": "parent_id", "type": "uuid", "constraints": ["NULLABLE", "FK→Category"]},
            {"name": "description", "type": "text", "constraints": []},
        ],
        "shipping": [
            {"name": "order_id", "type": "uuid", "constraints": ["NOT NULL", "FK→Order"]},
            {"name": "carrier", "type": "varchar(100)", "constraints": ["NOT NULL"]},
            {"name": "tracking_number", "type": "varchar(100)", "constraints": ["UNIQUE"]},
            {"name": "shipped_at", "type": "timestamp", "constraints": ["NULLABLE"]},
            {"name": "delivered_at", "type": "timestamp", "constraints": ["NULLABLE"]},
        ],
    },

    # ── Education / School / LMS ─────────────────────────────────────────────
    "education": {
        "student": [
            {"name": "first_name", "type": "varchar(100)", "constraints": ["NOT NULL"]},
            {"name": "last_name", "type": "varchar(100)", "constraints": ["NOT NULL"]},
            {"name": "email", "type": "varchar(255)", "constraints": ["UNIQUE", "NOT NULL", "ENCRYPTED_PII"]},
            {"name": "enrollment_number", "type": "varchar(30)", "constraints": ["UNIQUE", "NOT NULL"]},
            {"name": "date_of_birth", "type": "date", "constraints": ["NOT NULL"]},
            {"name": "guardian_contact", "type": "varchar(20)", "constraints": ["ENCRYPTED_PII"]},
        ],
        "teacher": [
            {"name": "first_name", "type": "varchar(100)", "constraints": ["NOT NULL"]},
            {"name": "last_name", "type": "varchar(100)", "constraints": ["NOT NULL"]},
            {"name": "email", "type": "varchar(255)", "constraints": ["UNIQUE", "NOT NULL"]},
            {"name": "employee_id", "type": "varchar(30)", "constraints": ["UNIQUE", "NOT NULL"]},
            {"name": "department", "type": "varchar(100)", "constraints": []},
            {"name": "qualification", "type": "varchar(200)", "constraints": []},
        ],
        "course": [
            {"name": "name", "type": "varchar(200)", "constraints": ["NOT NULL"]},
            {"name": "code", "type": "varchar(20)", "constraints": ["UNIQUE", "NOT NULL"]},
            {"name": "description", "type": "text", "constraints": []},
            {"name": "credit_hours", "type": "integer", "constraints": ["NOT NULL"]},
            {"name": "department", "type": "varchar(100)", "constraints": []},
            {"name": "teacher_id", "type": "uuid", "constraints": ["NOT NULL", "FK→Teacher"]},
        ],
        "enrollment": [
            {"name": "student_id", "type": "uuid", "constraints": ["NOT NULL", "FK→Student"]},
            {"name": "course_id", "type": "uuid", "constraints": ["NOT NULL", "FK→Course"]},
            {"name": "semester", "type": "varchar(20)", "constraints": ["NOT NULL"]},
            {"name": "grade", "type": "varchar(5)", "constraints": ["NULLABLE"]},
        ],
        "assignment": [
            {"name": "course_id", "type": "uuid", "constraints": ["NOT NULL", "FK→Course"]},
            {"name": "title", "type": "varchar(200)", "constraints": ["NOT NULL"]},
            {"name": "description", "type": "text", "constraints": []},
            {"name": "due_date", "type": "timestamp", "constraints": ["NOT NULL"]},
            {"name": "max_score", "type": "integer", "constraints": ["NOT NULL"]},
        ],
        "submission": [
            {"name": "assignment_id", "type": "uuid", "constraints": ["NOT NULL", "FK→Assignment"]},
            {"name": "student_id", "type": "uuid", "constraints": ["NOT NULL", "FK→Student"]},
            {"name": "submitted_at", "type": "timestamp", "constraints": ["NOT NULL"]},
            {"name": "score", "type": "integer", "constraints": ["NULLABLE"]},
            {"name": "feedback", "type": "text", "constraints": []},
        ],
        "attendance": [
            {"name": "student_id", "type": "uuid", "constraints": ["NOT NULL", "FK→Student"]},
            {"name": "course_id", "type": "uuid", "constraints": ["NOT NULL", "FK→Course"]},
            {"name": "date", "type": "date", "constraints": ["NOT NULL"]},
            {"name": "is_present", "type": "boolean", "constraints": ["NOT NULL"]},
        ],
    },

    # ── HR / Workforce Management ────────────────────────────────────────────
    "hr": {
        "employee": [
            {"name": "first_name", "type": "varchar(100)", "constraints": ["NOT NULL"]},
            {"name": "last_name", "type": "varchar(100)", "constraints": ["NOT NULL"]},
            {"name": "email", "type": "varchar(255)", "constraints": ["UNIQUE", "NOT NULL", "ENCRYPTED_PII"]},
            {"name": "employee_id", "type": "varchar(30)", "constraints": ["UNIQUE", "NOT NULL"]},
            {"name": "department_id", "type": "uuid", "constraints": ["NOT NULL", "FK→Department"]},
            {"name": "position", "type": "varchar(100)", "constraints": ["NOT NULL"]},
            {"name": "hire_date", "type": "date", "constraints": ["NOT NULL"]},
            {"name": "salary", "type": "decimal(12,2)", "constraints": ["ENCRYPTED_PII"]},
            {"name": "manager_id", "type": "uuid", "constraints": ["NULLABLE", "FK→Employee"]},
        ],
        "department": [
            {"name": "name", "type": "varchar(100)", "constraints": ["NOT NULL"]},
            {"name": "code", "type": "varchar(20)", "constraints": ["UNIQUE", "NOT NULL"]},
            {"name": "description", "type": "text", "constraints": []},
        ],
        "leave": [
            {"name": "employee_id", "type": "uuid", "constraints": ["NOT NULL", "FK→Employee"]},
            {"name": "type", "type": "varchar(32)", "constraints": ["NOT NULL"]},
            {"name": "start_date", "type": "date", "constraints": ["NOT NULL"]},
            {"name": "end_date", "type": "date", "constraints": ["NOT NULL"]},
            {"name": "reason", "type": "text", "constraints": []},
            {"name": "approval_status", "type": "varchar(32)", "constraints": ["NOT NULL", "DEFAULT 'pending'"]},
        ],
        "payroll": [
            {"name": "employee_id", "type": "uuid", "constraints": ["NOT NULL", "FK→Employee"]},
            {"name": "pay_period_start", "type": "date", "constraints": ["NOT NULL"]},
            {"name": "pay_period_end", "type": "date", "constraints": ["NOT NULL"]},
            {"name": "gross_amount", "type": "decimal(12,2)", "constraints": ["NOT NULL"]},
            {"name": "deductions", "type": "decimal(12,2)", "constraints": ["NOT NULL"]},
            {"name": "net_amount", "type": "decimal(12,2)", "constraints": ["ENCRYPTED_PII"]},
        ],
        "performance": [
            {"name": "employee_id", "type": "uuid", "constraints": ["NOT NULL", "FK→Employee"]},
            {"name": "reviewer_id", "type": "uuid", "constraints": ["NOT NULL", "FK→Employee"]},
            {"name": "review_period", "type": "varchar(20)", "constraints": ["NOT NULL"]},
            {"name": "rating", "type": "integer", "constraints": ["NOT NULL"]},
            {"name": "goals_json", "type": "jsonb", "constraints": []},
            {"name": "feedback", "type": "text", "constraints": []},
        ],
    },

    # ── Finance / Banking ────────────────────────────────────────────────────
    "finance": {
        "account": [
            {"name": "holder_name", "type": "varchar(200)", "constraints": ["NOT NULL"]},
            {"name": "account_number", "type": "varchar(30)", "constraints": ["UNIQUE", "NOT NULL", "ENCRYPTED_PII"]},
            {"name": "type", "type": "varchar(32)", "constraints": ["NOT NULL"]},
            {"name": "balance", "type": "decimal(15,2)", "constraints": ["NOT NULL", "DEFAULT 0"]},
            {"name": "currency", "type": "varchar(3)", "constraints": ["NOT NULL"]},
            {"name": "branch_code", "type": "varchar(20)", "constraints": []},
        ],
        "transaction": [
            {"name": "account_id", "type": "uuid", "constraints": ["NOT NULL", "FK→Account"]},
            {"name": "type", "type": "varchar(32)", "constraints": ["NOT NULL"]},
            {"name": "amount", "type": "decimal(15,2)", "constraints": ["NOT NULL"]},
            {"name": "currency", "type": "varchar(3)", "constraints": ["NOT NULL"]},
            {"name": "reference", "type": "varchar(100)", "constraints": ["UNIQUE"]},
            {"name": "counterparty", "type": "varchar(200)", "constraints": []},
        ],
        "customer": [
            {"name": "first_name", "type": "varchar(100)", "constraints": ["NOT NULL"]},
            {"name": "last_name", "type": "varchar(100)", "constraints": ["NOT NULL"]},
            {"name": "email", "type": "varchar(255)", "constraints": ["UNIQUE", "NOT NULL", "ENCRYPTED_PII"]},
            {"name": "phone", "type": "varchar(20)", "constraints": ["ENCRYPTED_PII"]},
            {"name": "kyc_status", "type": "varchar(32)", "constraints": ["NOT NULL", "DEFAULT 'pending'"]},
            {"name": "risk_rating", "type": "varchar(16)", "constraints": []},
        ],
        "loan": [
            {"name": "customer_id", "type": "uuid", "constraints": ["NOT NULL", "FK→Customer"]},
            {"name": "principal", "type": "decimal(15,2)", "constraints": ["NOT NULL"]},
            {"name": "interest_rate", "type": "decimal(5,4)", "constraints": ["NOT NULL"]},
            {"name": "term_months", "type": "integer", "constraints": ["NOT NULL"]},
            {"name": "disbursement_date", "type": "date", "constraints": []},
            {"name": "repayment_status", "type": "varchar(32)", "constraints": ["NOT NULL", "DEFAULT 'active'"]},
        ],
    },
}


# ── FK relationship hints ────────────────────────────────────────────────────

INFRA_FK_HINTS: list[tuple[str, str, str]] = [
    ("notification", "user", "many-to-one"),
    ("audit-logs", "user", "many-to-one"),
]

DOMAIN_FK_HINTS: dict[str, list[tuple[str, str, str]]] = {
    "hospital": [
        ("lab", "patient", "many-to-one"),
        ("lab", "doctor", "many-to-one"),
        ("prescription", "patient", "many-to-one"),
        ("prescription", "doctor", "many-to-one"),
        ("appointment", "patient", "many-to-one"),
        ("appointment", "doctor", "many-to-one"),
        ("billing", "patient", "many-to-one"),
        ("billing", "appointment", "many-to-one"),
        ("refill-request", "prescription", "many-to-one"),
        ("refill-request", "patient", "many-to-one"),
        ("patient", "user", "many-to-one"),
        ("doctor", "user", "many-to-one"),
    ],
    "ecommerce": [
        ("order", "customer", "many-to-one"),
        ("cart", "customer", "many-to-one"),
        ("payment", "order", "many-to-one"),
        ("review", "product", "many-to-one"),
        ("review", "customer", "many-to-one"),
        ("shipping", "order", "many-to-one"),
        ("customer", "user", "many-to-one"),
    ],
    "education": [
        ("enrollment", "student", "many-to-one"),
        ("enrollment", "course", "many-to-one"),
        ("assignment", "course", "many-to-one"),
        ("submission", "assignment", "many-to-one"),
        ("submission", "student", "many-to-one"),
        ("attendance", "student", "many-to-one"),
        ("attendance", "course", "many-to-one"),
        ("course", "teacher", "many-to-one"),
        ("student", "user", "many-to-one"),
        ("teacher", "user", "many-to-one"),
    ],
    "hr": [
        ("employee", "department", "many-to-one"),
        ("leave", "employee", "many-to-one"),
        ("payroll", "employee", "many-to-one"),
        ("performance", "employee", "many-to-one"),
        ("employee", "user", "many-to-one"),
    ],
    "finance": [
        ("transaction", "account", "many-to-one"),
        ("loan", "customer", "many-to-one"),
        ("account", "customer", "many-to-one"),
        ("customer", "user", "many-to-one"),
    ],
}


# ── Keyword-based dependency inference (for journey-slug resources) ──────────

DOMAIN_KEYWORD_DEPS: dict[str, dict[str, list[str]]] = {
    "hospital": {
        "lab": ["patient", "clinical"],
        "prescription": ["patient", "clinical"],
        "billing": ["patient", "transaction"],
        "transaction": ["patient"],
        "clinical": ["patient"],
        "appointment": ["patient"],
        "refill": ["prescription", "patient"],
    },
    "ecommerce": {
        "order": ["customer", "product"],
        "cart": ["customer", "product"],
        "payment": ["order"],
        "review": ["product", "customer"],
        "shipping": ["order"],
    },
    "education": {
        "enrollment": ["student", "course"],
        "assignment": ["course"],
        "submission": ["student", "assignment"],
        "attendance": ["student", "course"],
        "grade": ["student", "course"],
    },
    "hr": {
        "leave": ["employee"],
        "payroll": ["employee"],
        "performance": ["employee"],
    },
    "finance": {
        "transaction": ["account"],
        "loan": ["customer"],
    },
}


# ── Read-only personas (can view but not write domain resources) ─────────────

DOMAIN_READONLY_PERSONAS: dict[str, set[str]] = {
    "hospital": {"patient", "pharmacist", "compliance officer"},
    # Pharmacist: read-only on prescriptions (dispensing is a separate action)
    # Compliance Officer: read-only audit/compliance role
    # Other domains: all personas can write their own resources
}

# ── Extra authz injection (roles that should be added to specific resource endpoints) ──
# Maps domain → resource keyword → methods → extra roles to inject.
DOMAIN_EXTRA_AUTHZ: dict[str, dict[str, dict[str, list[str]]]] = {
    "hospital": {
        "prescription": {
            "GET": ["Pharmacist"],
            # Pharmacist can read prescriptions for dispensing
        },
        "audit-logs": {
            "GET": ["Compliance Officer"],
            # Compliance Officer can read audit logs for regulatory review
        },
    },
}


# ── Service boundary descriptions ────────────────────────────────────────────

DOMAIN_SERVICE_BOUNDARIES: dict[str, str] = {
    "hospital": (
        "Clinical (appointments, consultations, prescriptions), Lab (orders, results), "
        "Admin (users, roles, settings), Billing (invoices, payments), Notifications (email, SMS)."
    ),
    "ecommerce": (
        "Catalog (products, categories, search), Orders (cart, checkout, fulfillment), "
        "Payments (processing, refunds), Customer (profiles, reviews), Notifications (email, SMS)."
    ),
    "education": (
        "Academic (courses, assignments, grades), Enrollment (students, registration), "
        "Assessment (submissions, attendance), Administration (users, settings), Notifications (email, SMS)."
    ),
    "hr": (
        "People (employees, departments, positions), Payroll (salary, deductions), "
        "Leave (requests, approvals), Performance (reviews, goals), Administration (users, settings)."
    ),
    "finance": (
        "Accounts (opening, management), Transactions (transfers, payments), "
        "Lending (loans, disbursement, repayment), Customer (KYC, profiles), Compliance (AML, reporting)."
    ),
}


# ── PII / PHI label per domain ───────────────────────────────────────────────
# Healthcare uses "PHI" (Protected Health Information); other domains use "PII".

DOMAIN_PII_LABEL: dict[str, str] = {
    "hospital": "PHI",
}


# ── Role → journey mapping (used by System Analyst) ─────────────────────────
# Keys are keyword substrings matched against role names (lowercased).

DOMAIN_ROLE_JOURNEYS: dict[str, dict[str, list[str]]] = {
    "hospital": {
        "patient": ["patient_onboarding", "appointment_management"],
        "doctor": ["clinical_recording", "prescription_management"],
        "physician": ["clinical_recording", "prescription_management"],
        "clinician": ["clinical_recording", "prescription_management"],
        "admin": ["reporting_analytics", "record_management"],
        "clerk": ["reporting_analytics", "record_management"],
        "staff": ["reporting_analytics", "record_management"],
        "lab": ["lab_management"],
        "technician": ["lab_management"],
        "billing": ["transaction_processing"],
        "finance": ["transaction_processing"],
        "operator": ["transaction_processing"],
        "vendor": ["third_party_integration"],
        "regulator": ["audit_and_compliance"],
        "auditor": ["audit_and_compliance"],
        "nurse": ["patient_monitoring"],
        "pharmacist": ["prescription_management"],
        "compliance": ["audit_and_compliance"],
    },
    "ecommerce": {
        "customer": ["browsing", "checkout", "postpurchase"],
        "buyer": ["browsing", "checkout", "postpurchase"],
        "shopper": ["browsing", "checkout"],
        "seller": ["catalog_management", "order_management"],
        "merchant": ["catalog_management", "order_management"],
        "vendor": ["catalog_management"],
        "support": ["customer_support"],
        "admin": ["reporting_analytics", "identity_and_access_management"],
    },
    "education": {
        "student": ["course_enrollment", "assignment_submission"],
        "pupil": ["course_enrollment", "assignment_submission"],
        "teacher": ["course_management", "grade_management"],
        "instructor": ["course_management", "grade_management"],
        "professor": ["course_management", "grade_management"],
        "admin": ["reporting_analytics", "identity_and_access_management"],
        "principal": ["reporting_analytics", "identity_and_access_management"],
        "parent": ["student_monitoring", "fee_payment"],
    },
    "hr": {
        "employee": ["leave_management", "self_service"],
        "manager": ["team_management", "performance_review"],
        "hr": ["recruitment", "payroll_processing", "reporting_analytics"],
        "admin": ["reporting_analytics", "identity_and_access_management"],
        "recruiter": ["recruitment"],
        "payroll": ["payroll_processing"],
    },
    "finance": {
        "customer": ["account_management", "transaction_management"],
        "teller": ["transaction_processing"],
        "officer": ["loan_management", "audit_and_compliance"],
        "manager": ["reporting_analytics", "loan_management"],
        "admin": ["reporting_analytics", "identity_and_access_management"],
        "auditor": ["audit_and_compliance"],
    },
}


# ── Public helper functions ──────────────────────────────────────────────────

def get_resource_fields(domain: str) -> dict[str, list[dict[str, Any]]]:
    """Return merged infra + domain-specific resource field definitions."""
    canon = resolve_domain(domain)
    merged = dict(INFRA_RESOURCE_FIELDS)
    merged.update(DOMAIN_RESOURCE_FIELDS.get(canon, {}))
    return merged


def get_fk_hints(domain: str) -> list[tuple[str, str, str]]:
    """Return merged infra + domain-specific FK hints."""
    canon = resolve_domain(domain)
    return list(INFRA_FK_HINTS) + list(DOMAIN_FK_HINTS.get(canon, []))


def get_keyword_deps(domain: str) -> dict[str, list[str]]:
    """Return domain-specific keyword dependency map for slug matching."""
    canon = resolve_domain(domain)
    return DOMAIN_KEYWORD_DEPS.get(canon, {})


def get_readonly_personas(domain: str) -> set[str]:
    """Return set of personas that are read-only for write endpoints."""
    canon = resolve_domain(domain)
    return DOMAIN_READONLY_PERSONAS.get(canon, set())


def get_service_boundaries(
    domain: str,
    fallback_resources: list[str] | None = None,
) -> str:
    """Return service boundary description for architecture notes."""
    canon = resolve_domain(domain)
    if canon in DOMAIN_SERVICE_BOUNDARIES:
        return DOMAIN_SERVICE_BOUNDARIES[canon]
    core = ", ".join((fallback_resources or ["entities"])[:3])
    return f"Core ({core}), Administration (users, roles, settings), Notifications (email, alerts)."


def get_pii_label(domain: str) -> str:
    """Return 'PHI' for healthcare, 'PII' for everything else."""
    canon = resolve_domain(domain)
    return DOMAIN_PII_LABEL.get(canon, "PII")


def get_extra_authz(domain: str, resource: str, method: str) -> list[str]:
    """Return extra roles to inject into endpoint authz for a specific resource + method."""
    canon = resolve_domain(domain)
    domain_map = DOMAIN_EXTRA_AUTHZ.get(canon, {})
    for keyword, method_map in domain_map.items():
        if keyword in resource:
            return method_map.get(method, [])
    return []


def get_role_journeys(domain: str) -> dict[str, list[str]]:
    """Return role keyword → journey mapping for the given domain."""
    canon = resolve_domain(domain)
    return DOMAIN_ROLE_JOURNEYS.get(canon, {})
