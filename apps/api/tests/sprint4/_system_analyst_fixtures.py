from __future__ import annotations

from typing import Any


def hospital_inputs(*, use_alias_roles: bool = False) -> dict[str, Any]:
    canonical_roles = [
        "Patient",
        "Doctor",
        "Nurse",
        "Receptionist",
        "Lab Technician",
        "Pharmacist",
        "Billing Officer",
        "Hospital Admin",
    ]
    alias_roles = [
        "Patient",
        "Physician",
        "Nurse",
        "Front Desk Clerk",
        "Lab Tech",
        "Pharmacist",
        "Billing Operator",
        "Administrator",
        "User",
    ]

    roles_for_kit = alias_roles if use_alias_roles else canonical_roles

    brief = {
        "title": "Hospital Management System Benchmark Edition - Role Governance Test",
        "scope": (
            "Design a complete hospital management system that supports outpatient, emergency, "
            "inpatient, diagnostics, pharmacy, billing, administration, auditability, and patient "
            "self-service through role-based workflows."
        ),
        "roles": canonical_roles,
        "constraints": [
            "Patient health information must be protected with role-based access control and auditable access logging.",
            "Critical actions such as admission, discharge, prescription changes, billing adjustments, and lab result updates must be auditable.",
            "The system must support outpatient, emergency, and inpatient workflows.",
            "The system must support both scheduled appointments and walk-in patients.",
            "Billing must support both self-pay and insurance-assisted cases.",
        ],
        "capabilities": [
            {
                "name": "Appointments and OPD",
                "selected_flows": [
                    "appointment booking",
                    "reschedule appointment",
                    "walk-in patient handling",
                    "token and queue management",
                ],
            },
            {
                "name": "Emergency and Admission",
                "selected_flows": [
                    "emergency intake",
                    "triage prioritization",
                    "admission approval",
                    "bed allocation",
                    "discharge processing",
                ],
            },
            {
                "name": "Diagnostics and Lab",
                "selected_flows": [
                    "lab test ordering",
                    "sample collection tracking",
                    "critical result flagging",
                ],
            },
            {
                "name": "Billing and Insurance",
                "selected_flows": [
                    "invoice generation",
                    "insurance claim tagging",
                    "payment receipt generation",
                ],
            },
        ],
    }

    domain_pack = {
        "domain": "Hospital Management",
        "domain_id": "hospital",
        "journey": "ipd",
    }

    agent_kit = {
        "agents": [{"id": f"a-{i}", "role": role} for i, role in enumerate(roles_for_kit, start=1)]
    }

    rag_hits = [
        {
            "id": "US-C2-3376",
            "title": "Schedule appointment",
            "journey": "opd_consultation",
            "persona": "Patient",
            "score": 0.91,
            "snippet": "Patient books and reschedules outpatient appointments.",
        },
        {
            "id": "US-C2-3127",
            "title": "Update Clinical System for Patient Care",
            "journey": "emergency_intake",
            "persona": "Nurse",
            "score": 0.88,
            "snippet": "Emergency intake and triage must be tracked.",
        },
        {
            "id": "US-C2-2650",
            "title": "Record patient record",
            "journey": "doctor_consultation_record",
            "persona": "Doctor",
            "score": 0.80,
            "snippet": "Consultation notes and diagnosis are required.",
        },
        {
            "id": "US-C2-3337",
            "title": "Manage diagnostics and lab updates",
            "journey": "lab_sample_collection",
            "persona": "Lab Technician",
            "score": 0.78,
            "snippet": "Lab sample collection and result updates are part of core workflow.",
        },
        {
            "id": "US-C2-3099",
            "title": "Invoice and insurance claim processing",
            "journey": "insurance_claim_processing",
            "persona": "Billing Officer",
            "score": 0.74,
            "snippet": "Billing and insurance claims must be traceable.",
        },
        {
            "id": "US-C2-3194",
            "title": "Update System to Ensure Compliance",
            "journey": "approvals_compliance",
            "persona": "Hospital Admin",
            "score": 0.70,
            "snippet": "Audit and compliance reporting is mandatory.",
        },
    ]

    return {
        "brief": brief,
        "domain_pack": domain_pack,
        "agent_kit": agent_kit,
        "rag_hits": rag_hits,
        "rag_manifest_hash": "3" * 64,
    }


def finance_inputs() -> dict[str, Any]:
    roles = ["Customer", "Teller", "Officer", "Manager", "Auditor", "Admin"]

    brief = {
        "title": "Finance Platform Benchmark",
        "scope": (
            "Design a finance platform that supports account management, transactions, lending, "
            "reporting, and compliance operations."
        ),
        "roles": roles,
        "constraints": [
            "All sensitive account actions must be auditable.",
            "Role-based access control is required for financial operations.",
            "Settlement and transaction workflows must be traceable.",
        ],
        "capabilities": [
            {
                "name": "Accounts",
                "selected_flows": [
                    "account opening",
                    "account maintenance",
                    "account closure",
                ],
            },
            {
                "name": "Transactions",
                "selected_flows": [
                    "fund transfer",
                    "cash deposit",
                    "cash withdrawal",
                ],
            },
            {
                "name": "Lending",
                "selected_flows": [
                    "loan origination",
                    "loan approval",
                    "loan repayment oversight",
                ],
            },
        ],
    }

    domain_pack = {
        "domain": "Finance Platform",
        "domain_id": "finance",
        "journey": "loan_management",
    }

    agent_kit = {
        "agents": [{"id": f"f-{i}", "role": role} for i, role in enumerate(roles, start=1)]
    }

    rag_hits = [
        {
            "id": "FIN-101",
            "title": "Process account opening",
            "journey": "account_management",
            "persona": "Officer",
            "score": 0.88,
            "snippet": "Account workflows require verification and audit records.",
        },
        {
            "id": "FIN-102",
            "title": "Handle transfer settlement",
            "journey": "transaction_management",
            "persona": "Teller",
            "score": 0.84,
            "snippet": "Transfer and settlement flows must be reliable.",
        },
        {
            "id": "FIN-103",
            "title": "Review loan applications",
            "journey": "loan_management",
            "persona": "Manager",
            "score": 0.81,
            "snippet": "Loan lifecycle includes review, approval, and repayment oversight.",
        },
    ]

    return {
        "brief": brief,
        "domain_pack": domain_pack,
        "agent_kit": agent_kit,
        "rag_hits": rag_hits,
        "rag_manifest_hash": "4" * 64,
    }


def ecommerce_inputs() -> dict[str, Any]:
    roles = ["Customer", "Seller", "Support", "Admin"]

    brief = {
        "title": "Ecommerce Platform Benchmark",
        "scope": (
            "Design an ecommerce platform supporting catalog browsing, checkout, "
            "payments, and post-purchase support."
        ),
        "roles": roles,
        "constraints": [
            "Order and payment operations must be auditable.",
            "Customer and admin permissions must be role-scoped.",
            "Fulfillment visibility must be available post-purchase.",
        ],
        "capabilities": [
            {
                "name": "Catalog",
                "selected_flows": [
                    "product search",
                    "product detail view",
                    "inventory visibility",
                ],
            },
            {
                "name": "Checkout",
                "selected_flows": [
                    "cart review",
                    "checkout",
                    "payment confirmation",
                ],
            },
            {
                "name": "Post Purchase",
                "selected_flows": [
                    "order tracking",
                    "returns",
                    "refund handling",
                ],
            },
        ],
    }

    domain_pack = {
        "domain": "Ecommerce Platform",
        "domain_id": "ecommerce",
        "journey": "checkout",
    }

    agent_kit = {
        "agents": [{"id": f"e-{i}", "role": role} for i, role in enumerate(roles, start=1)]
    }

    rag_hits = [
        {
            "id": "EC-201",
            "title": "Support product discovery",
            "journey": "browsing",
            "persona": "Customer",
            "score": 0.86,
            "snippet": "Customers browse and filter product catalogs.",
        },
        {
            "id": "EC-202",
            "title": "Handle checkout and payment",
            "journey": "checkout",
            "persona": "Customer",
            "score": 0.83,
            "snippet": "Checkout and payment workflows require reliable confirmation.",
        },
        {
            "id": "EC-203",
            "title": "Track fulfillment and support",
            "journey": "postpurchase",
            "persona": "Support",
            "score": 0.79,
            "snippet": "Order tracking and returns are key post-purchase flows.",
        },
    ]

    return {
        "brief": brief,
        "domain_pack": domain_pack,
        "agent_kit": agent_kit,
        "rag_hits": rag_hits,
        "rag_manifest_hash": "5" * 64,
    }
