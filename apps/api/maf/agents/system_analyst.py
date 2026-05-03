# -*- coding: utf-8 -*-
from __future__ import annotations

import re
from time import perf_counter
from typing import Any

from orchestrator.trace import emit_trace

from maf.agents._schema_guard import ContextPackMaf
from maf.agents.leaddev_domains import get_role_journeys, resolve_domain

# Any string (LLM-generated or deterministic) is passed through these two steps:
#   1. normalize to snake_case
#   2. map well-known synonyms to the canonical term
_JOURNEY_SYNONYMS: dict[str, str] = {
    # appointment
    "appointment_scheduling": "appointment_management",
    "appointment_scheduling_and_management": "appointment_management",
    "appointment_booking": "appointment_management",
    "appointment_booking_scheduled": "appointment_management",
    "appointment_booking_walk_in": "appointment_management",
    "scheduling_and_appointment_management": "appointment_management",
    "reschedule_appointment": "appointment_management",
    "cancel_appointment": "appointment_management",
    "opd_consultation": "appointment_management",
    # patient
    "patient_registration": "patient_onboarding",
    "patient_registration_and_onboarding": "patient_onboarding",
    "patient_registration_and_management": "patient_onboarding",
    "patient_registration_new": "patient_onboarding",
    "patient_lookup_returning": "patient_onboarding",
    # lab
    "labs": "lab_management",
    "lab": "lab_management",
    "lab_test_ordering": "lab_management",
    "lab_test_ordering_and_result_management": "lab_management",
    "laboratory_management": "lab_management",
    "lab_results": "lab_management",
    "lab_order_placement": "lab_management",
    "lab_result_entry": "lab_management",
    "lab_report_entry": "lab_management",
    "lab_order_and_result_processing": "lab_management",
    "lab_test_management": "lab_management",
    "lab_results_reporting": "lab_management",
    "lab_sample_collection": "lab_management",
    "critical_lab_result_notification": "lab_management",
    # clinical / records
    "clinical_notes": "clinical_recording",
    "clinical_documentation": "clinical_recording",
    "visit_recording": "clinical_recording",
    "doctor_patient_consultation": "clinical_recording",
    "consultation": "clinical_recording",
    "doctor_consultation": "clinical_recording",
    "doctor_dashboard_access": "clinical_recording",
    "doctor_consultation_and_notes": "clinical_recording",
    "doctor_consultation_and_prescription": "clinical_recording",
    "consultation_and_prescription": "clinical_recording",
    "patient_consultation": "clinical_recording",
    "doctor_consultation_record": "clinical_recording",
    "diagnosis_and_treatment_plan": "clinical_recording",
    "medical_record_access_and_update": "record_management",
    "medical_records": "record_management",
    "patient_records": "record_management",
    "patient_record_retrieval": "record_management",
    # prescription
    "prescription": "prescription_management",
    "prescriptions": "prescription_management",
    "medication_management": "prescription_management",
    "prescription_generation": "prescription_management",
    "prescription_and_medication": "prescription_management",
    "pharmacy_dispensing": "prescription_management",
    "medicine_dispensing": "prescription_management",
    "prescription_substitution_handling": "prescription_management",
    # billing / transaction
    "billing": "transaction_processing",
    "billing_and_payments": "transaction_processing",
    "billing_and_payment": "transaction_processing",
    "billing_and_payment_processing": "transaction_processing",
    "billing_operator_dashboard_access": "transaction_processing",
    "payment_processing": "transaction_processing",
    "invoice_management": "transaction_processing",
    "invoice_generation": "transaction_processing",
    "insurance_claim_processing": "transaction_processing",
    "outstanding_dues_tracking": "transaction_processing",
    # analytics
    "analytics": "reporting_analytics",
    "reporting": "reporting_analytics",
    "reporting_and_analytics": "reporting_analytics",
    "regulatory_compliance_reporting": "audit_and_compliance",
    # IAM
    "access_management": "identity_and_access_management",
    "role_management": "identity_and_access_management",
    "staff_role_and_access_management": "identity_and_access_management",
    "user_management": "identity_and_access_management",
    "admin_user_management": "identity_and_access_management",
    "admin_manage_users": "identity_and_access_management",
    "staff_management": "identity_and_access_management",
    "authentication_and_authorisation": "identity_and_access_management",
    "authentication_and_authorization": "identity_and_access_management",
    "role_based_access_control_setup": "identity_and_access_management",
    # audit
    "compliance": "audit_and_compliance",
    "audit": "audit_and_compliance",
    "audit_logging": "audit_and_compliance",
    "audit_and_compliance_reporting": "audit_and_compliance",
    "compliance_reporting": "audit_and_compliance",
    "regulatory_reporting": "audit_and_compliance",
    "audit_log_review": "audit_and_compliance",
    "approvals_compliance": "audit_and_compliance",
    # third party
    "third_party_api": "third_party_integration",
    "external_integrations": "third_party_integration",
    "integration": "third_party_integration",
    "third_party_data_exchange": "third_party_integration",
    "external_api_integration": "third_party_integration",
    # offline
    "offline_and_sync": "offline_sync_and_reconciliation",
    "offline_mode": "offline_sync_and_reconciliation",
    "data_sync": "offline_sync_and_reconciliation",
    # multi-region
    "multi_region": "multi_region_deployment",
    "region_deployment": "multi_region_deployment",
    "data_residency": "multi_region_deployment",
    # notifications
    "notifications": "notifications_and_alerts",
    "alerts": "notifications_and_alerts",
    "communication": "notifications_and_alerts",
    "communications": "notifications_and_alerts",
    "patient_view_appointments": "appointment_management",
    "patient_view_prescriptions": "prescription_management",
    "patient_view_lab_reports": "lab_management",
    "patient_view_invoices": "transaction_processing",
    # records
    "core_record_management": "record_management",
    "record_management_and_archival": "record_management",
    "data_management": "record_management",
    # search
    "search": "search_and_filtering",
    "filtering": "search_and_filtering",
    "search_and_filter": "search_and_filtering",
    # sysadmin
    "system_administration_and_configuration": "system_administration",
    "admin": "system_administration",
    # localization
    "multi_language": "localization",
    "internationalisation": "localization",
    "internationalization": "localization",
    # scalability
    "scalability": "scalability_and_resilience",
    "high_availability": "scalability_and_resilience",
    "fault_tolerance": "scalability_and_resilience",
    # emergency / inpatient
    "ipd": "patient_monitoring",
    "emergency_intake": "patient_monitoring",
    "triage_prioritization": "patient_monitoring",
    "admission_approval": "patient_onboarding",
    "admission_intake_approval": "patient_onboarding",
    "bed_allocation": "patient_onboarding",
    "bed_assignment": "patient_onboarding",
    "ward_transfer": "surgery_and_inpatient_care",
    "ward_handoff": "surgery_and_inpatient_care",
    "discharge_processing": "surgery_and_inpatient_care",
    "discharge_readiness_review": "surgery_and_inpatient_care",
    # surgery / perioperative
    "surgery": "surgery_and_inpatient_care",
    "surgery_and_inpatient": "surgery_and_inpatient_care",
    "surgery_and_inpatient_care": "surgery_and_inpatient_care",
    "operation_theatre_scheduling": "surgery_and_inpatient_care",
    "operation_theater_scheduling": "surgery_and_inpatient_care",
    "pre_op_checklist_completion": "surgery_and_inpatient_care",
    "post_op_monitoring_handoff": "surgery_and_inpatient_care",
    "consultant_round_notes": "surgery_and_inpatient_care",
    "inpatient_medication_tracking": "surgery_and_inpatient_care",
    # data retention
    "data_retention": "data_retention_and_archival",
    "archival": "data_retention_and_archival",
    # misc
    "core": "core_workflow",
    "core_operations": "core_workflow",
}


def _canonicalize_journey(raw: str) -> str:
    """Normalize a journey name to deterministic snake_case and apply synonyms."""
    s = raw.lower().strip().replace("&", "and")
    s = re.sub(r"[^a-z0-9]+", "_", s)
    s = re.sub(r"_+", "_", s).strip("_")
    return _JOURNEY_SYNONYMS.get(s, s)


def canonicalize_journeys(journeys: list[str]) -> list[str]:
    """Canonicalize, deduplicate and sort a list of journey names."""
    return sorted({_canonicalize_journey(j) for j in journeys if j})


def _safe_domain(domain_pack: dict[str, Any] | None) -> str:
    if not domain_pack:
        return "generic"
    dom = str(domain_pack.get("domain") or "").strip()
    return dom or "generic"


def _roles_from_agent_kit(agent_kit: dict[str, Any] | None) -> list[str]:
    roles: list[str] = []
    if not agent_kit:
        return roles

    agents = agent_kit.get("agents") or []
    for agent in agents:
        role = str(agent.get("role") or "").strip()
        if role:
            roles.append(role)

    out: list[str] = []
    seen: set[str] = set()
    for role in roles:
        key = role.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(role)
    return out


def _norm_key(value: str) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip()).lower()


def _norm_text(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip())


def _unique_preserve(items: list[str]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for item in items:
        item_s = _norm_text(item)
        if not item_s:
            continue
        key = _norm_key(item_s)
        if key in seen:
            continue
        seen.add(key)
        out.append(item_s)
    return out


_GENERIC_PERSONAS: set[str] = {
    "user",
    "users",
    "end user",
    "end users",
    "stakeholder",
    "stakeholders",
}


_DOMAIN_PERSONA_FALLBACKS: dict[str, list[str]] = {
    "hospital": [
        "Patient",
        "Doctor",
        "Nurse",
        "Receptionist",
        "Lab Technician",
        "Pharmacist",
        "Billing Officer",
        "Hospital Admin",
    ],
    "finance": ["Customer", "Teller", "Officer", "Manager", "Auditor", "Admin"],
    "ecommerce": ["Customer", "Seller", "Support", "Admin"],
    "education": ["Student", "Teacher", "Parent", "Admin"],
    "hr": ["Employee", "Manager", "Recruiter", "Payroll", "HR", "Admin"],
}


_DOMAIN_PERSONA_PRIORITY: dict[str, list[str]] = {
    "hospital": [
        "Patient",
        "Doctor",
        "Nurse",
        "Receptionist",
        "Lab Technician",
        "Pharmacist",
        "Billing Officer",
        "Hospital Admin",
    ],
}


_DOMAIN_JOURNEY_PRIORITY: dict[str, list[str]] = {
    "hospital": [
        "patient_onboarding",
        "appointment_management",
        "patient_monitoring",
        "surgery_and_inpatient_care",
        "clinical_recording",
        "lab_management",
        "prescription_management",
        "transaction_processing",
        "record_management",
        "reporting_analytics",
        "identity_and_access_management",
        "audit_and_compliance",
        "notifications_and_alerts",
    ],
}


_DOMAIN_JOURNEY_FALLBACKS: dict[str, list[str]] = {
    "hospital": [
        "patient_onboarding",
        "appointment_management",
        "surgery_and_inpatient_care",
        "clinical_recording",
        "lab_management",
        "prescription_management",
        "transaction_processing",
        "audit_and_compliance",
    ],
    "finance": [
        "account_management",
        "transaction_management",
        "loan_management",
        "audit_and_compliance",
        "reporting_analytics",
        "identity_and_access_management",
    ],
    "ecommerce": [
        "browsing",
        "checkout",
        "postpurchase",
        "catalog_management",
        "order_management",
        "customer_support",
    ],
}


_PERSONA_ALIASES_BY_DOMAIN: dict[str, dict[str, str]] = {
    "hospital": {
        "physician": "Doctor",
        "clinician": "Doctor",
        "front desk": "Receptionist",
        "front desk clerk": "Receptionist",
        "clerk": "Receptionist",
        "lab tech": "Lab Technician",
        "laboratory technician": "Lab Technician",
        "billing operator": "Billing Officer",
        "billing staff": "Billing Officer",
        "finance officer": "Billing Officer",
        "administrator": "Hospital Admin",
        "admin": "Hospital Admin",
        "hospital administrator": "Hospital Admin",
        "hospital admin": "Hospital Admin",
    },
    "finance": {
        "bank customer": "Customer",
    },
    "ecommerce": {
        "shopper": "Customer",
        "buyer": "Customer",
        "merchant": "Seller",
        "vendor": "Seller",
        "customer support": "Support",
    },
}


_JOURNEY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "patient_onboarding": (
        "registration",
        "register",
        "onboard",
        "intake",
        "admission",
        "check in",
        "demographic",
        "patient profile",
    ),
    "appointment_management": (
        "appointment",
        "schedule",
        "reschedule",
        "walk-in",
        "walk in",
        "queue",
        "token",
        "opd",
    ),
    "patient_monitoring": (
        "emergency",
        "triage",
        "inpatient",
        "ward",
        "bed allocation",
        "discharge",
        "monitor",
        "ipd",
    ),
    "surgery_and_inpatient_care": (
        "surgery",
        "operation theatre",
        "operation theater",
        "theatre scheduling",
        "theater scheduling",
        "pre-op",
        "pre op",
        "post-op",
        "post op",
        "perioperative",
        "consultant round",
    ),
    "clinical_recording": (
        "consultation",
        "clinical",
        "diagnosis",
        "treatment plan",
        "clinical note",
    ),
    "lab_management": (
        "lab",
        "laboratory",
        "diagnostic",
        "sample",
        "result entry",
        "lab report",
    ),
    "prescription_management": (
        "prescription",
        "pharmacy",
        "dispens",
        "medication",
        "drug",
    ),
    "transaction_processing": (
        "billing",
        "invoice",
        "payment",
        "insurance",
        "dues",
        "claim",
    ),
    "record_management": (
        "record",
        "medical record",
        "patient record",
        "profile management",
    ),
    "reporting_analytics": (
        "report",
        "dashboard",
        "analytics",
        "operational metric",
    ),
    "identity_and_access_management": (
        "rbac",
        "role-based access",
        "role based access",
        "access control",
        "authentication",
        "authorization",
        "authorisation",
        "least privilege",
    ),
    "audit_and_compliance": (
        "audit",
        "auditable",
        "compliance",
        "consent",
        "regulatory",
        "traceability",
    ),
    "notifications_and_alerts": (
        "notification",
        "alert",
        "reminder",
        "communication",
    ),
    "offline_sync_and_reconciliation": (
        "offline",
        "sync",
        "reconciliation",
    ),
    "multi_region_deployment": (
        "multi-region",
        "multi region",
        "residency",
        "region",
    ),
    "localization": (
        "locale",
        "localization",
        "localisation",
        "i18n",
        "multi-language",
    ),
    "third_party_integration": (
        "integration",
        "external api",
        "third-party",
        "third party",
    ),
    "scalability_and_resilience": (
        "concurrent",
        "availability",
        "resilience",
        "fault",
        "high availability",
    ),
    "data_retention_and_archival": (
        "retention",
        "archival",
        "archive",
        "retain",
    ),
    "browsing": ("browse", "search product", "product listing"),
    "checkout": ("checkout", "cart", "place order"),
    "postpurchase": ("order tracking", "return", "refund", "post-purchase"),
}


_JOURNEY_GOAL_TEMPLATES: dict[str, str] = {
    "patient_onboarding": "Support patient onboarding, registration continuity, and profile integrity.",
    "appointment_management": "Enable appointment scheduling and outpatient consultation workflows.",
    "patient_monitoring": "Support emergency intake, inpatient coordination, and discharge readiness.",
    "surgery_and_inpatient_care": "Support surgery scheduling, perioperative safety checks, and post-operative clinical handoffs.",
    "clinical_recording": "Capture consultations, diagnoses, and treatment notes with clinical traceability.",
    "lab_management": "Support diagnostics ordering, sample tracking, and lab result visibility.",
    "prescription_management": "Support prescription lifecycle controls and safe pharmacy dispensing.",
    "transaction_processing": "Support billing, insurance-assisted processing, and payment reconciliation.",
    "record_management": "Provide secure record retrieval and lifecycle management for authorized roles.",
    "reporting_analytics": "Provide role-specific reporting and operational analytics.",
    "identity_and_access_management": "Enforce role-based access and least-privilege controls.",
    "audit_and_compliance": "Maintain auditable and compliance-ready trails for critical actions.",
    "notifications_and_alerts": "Deliver timely reminders and alerts for patient and staff workflows.",
    "browsing": "Support product discovery and catalog navigation workflows.",
    "checkout": "Support cart, checkout, and order placement reliability.",
    "postpurchase": "Support order tracking, support, and return/refund workflows.",
}


_DOMAIN_BASE_RISKS: dict[str, list[str]] = {
    "hospital": [
        "Unauthorized access to patient and clinical records can violate privacy obligations.",
        "Emergency and inpatient workflow disruptions can delay critical care delivery.",
        "Prescription and medication workflow mistakes can compromise patient safety.",
        "Billing and insurance reconciliation errors can create financial disputes and delays.",
        "Missing audit trails for critical actions can break regulatory compliance.",
    ],
    "finance": [
        "Unauthorized account access can expose sensitive customer financial data.",
        "Transaction or settlement inconsistencies can lead to financial reconciliation failures.",
        "Missing compliance evidence can delay regulatory reporting and approval cycles.",
    ],
    "ecommerce": [
        "Checkout or payment failures can increase cart abandonment and revenue loss.",
        "Inventory and order synchronization issues can cause fulfillment failures.",
        "Weak access controls in admin workflows can expose customer data and operations.",
    ],
}


_DOMAIN_BASE_ASSUMPTIONS: dict[str, list[str]] = {
    "hospital": [
        "Authorized staff access the system through role-based permissions aligned to their duties.",
        "Patient, clinical, lab, pharmacy, and billing records are available in structured digital form.",
        "Outpatient, emergency, and inpatient workflows operate within a shared hospital environment.",
    ],
    "finance": [
        "Account, transaction, and customer identity records are available in structured form.",
        "Role-based controls and audit requirements apply to sensitive financial operations.",
    ],
    "ecommerce": [
        "Catalog, order, and payment records are synchronized across the commerce platform.",
        "Customer and operations roles are enforced through role-based permissions.",
    ],
}


def _ordered_by_domain_priority(items: list[str], canon_domain: str) -> list[str]:
    uniq = _unique_preserve(items)
    priority = _DOMAIN_PERSONA_PRIORITY.get(canon_domain) or []
    if not priority:
        return uniq
    rank = {_norm_key(v): i for i, v in enumerate(priority)}
    return sorted(
        uniq,
        key=lambda role: (rank.get(_norm_key(role), len(rank) + 100), _norm_key(role)),
    )


def _persona_candidates_from_brief(brief: dict[str, Any] | None) -> list[str]:
    out: list[str] = []
    for role in list((brief or {}).get("roles") or []):
        role_s = _norm_text(role)
        if role_s:
            out.append(role_s)
    return out


def _resolve_persona_candidate(raw_role: str, allowed: list[str], canon_domain: str) -> str | None:
    role = _norm_text(raw_role)
    if not role:
        return None

    role_key = _norm_key(role)
    if role_key in _GENERIC_PERSONAS and len(allowed) > 1:
        return None

    allowed_map = {_norm_key(item): item for item in allowed}
    alias_map = _PERSONA_ALIASES_BY_DOMAIN.get(canon_domain, {})
    aliased = alias_map.get(role_key)
    if aliased:
        aliased_exact = allowed_map.get(_norm_key(aliased))
        if aliased_exact:
            return aliased_exact
        if not allowed:
            return aliased

    exact = allowed_map.get(role_key)
    if exact:
        return exact

    for allowed_key, display in allowed_map.items():
        if allowed_key in role_key or role_key in allowed_key:
            return display

    return role if not allowed else None


def build_key_personas(
    *,
    brief: dict[str, Any] | None,
    domain_pack: dict[str, Any] | None,
    agent_kit: dict[str, Any] | None,
) -> list[str]:
    domain = _safe_domain(domain_pack)
    canon_domain = resolve_domain(domain)

    governance_roles = _roles_from_agent_kit(agent_kit)
    requested_roles = _persona_candidates_from_brief(brief)

    # Only use domain ontology fallbacks when the user provided no roles at all.
    # When roles are explicitly selected, ontology personas must not be injected.
    user_supplied = bool(governance_roles or requested_roles)
    fallback_roles = [] if user_supplied else list(_DOMAIN_PERSONA_FALLBACKS.get(canon_domain, []))

    allowed_catalog = _unique_preserve(governance_roles + requested_roles + fallback_roles)
    if not allowed_catalog:
        return []

    ordered_governance = _ordered_by_domain_priority(governance_roles, canon_domain)
    ordered_requested = _ordered_by_domain_priority(requested_roles, canon_domain)
    ordered_fallback = _ordered_by_domain_priority(fallback_roles, canon_domain)

    selected: list[str] = []
    selected_seen: set[str] = set()

    for source in (ordered_governance, ordered_requested, ordered_fallback):
        for raw in source:
            resolved = _resolve_persona_candidate(raw, allowed_catalog, canon_domain)
            if not resolved:
                continue
            key = _norm_key(resolved)
            if key in selected_seen:
                continue
            selected_seen.add(key)
            selected.append(resolved)

    if not selected:
        selected = _ordered_by_domain_priority(allowed_catalog, canon_domain)
    else:
        selected = _ordered_by_domain_priority(selected, canon_domain)

    return selected[:10]


def _add_journey_score(scores: dict[str, int], journey: str, weight: int) -> None:
    canon = _canonicalize_journey(journey)
    if not canon:
        return
    scores[canon] = int(scores.get(canon, 0)) + int(weight)


def _add_keyword_journeys(scores: dict[str, int], text: str, weight: int) -> None:
    txt = _norm_key(text)
    if not txt:
        return
    for journey, keywords in _JOURNEY_KEYWORDS.items():
        if any(keyword in txt for keyword in keywords):
            _add_journey_score(scores, journey, weight)


def _constraint_cross_cutting(constraints: list[str], scope: str) -> list[str]:
    out: list[str] = []
    constraint_text = " ".join(_norm_key(c) for c in constraints)
    scope_text = _norm_key(scope)

    if "audit" in constraint_text or "tamper" in constraint_text or "non-repud" in constraint_text:
        out.append("audit_and_compliance")
    if "encrypt" in constraint_text or "privacy" in constraint_text or "pii" in constraint_text:
        out.append("identity_and_access_management")
    if "data" in constraint_text and ("retain" in constraint_text or "archiv" in constraint_text):
        out.append("data_retention_and_archival")
    if "region" in constraint_text or "residency" in constraint_text:
        out.append("multi_region_deployment")
    if "offline" in constraint_text or "sync" in constraint_text:
        out.append("offline_sync_and_reconciliation")
    if "multi-language" in constraint_text or "locale" in constraint_text or "i18n" in constraint_text:
        out.append("localization")
    if "notification" in constraint_text or "communication" in scope_text:
        out.append("notifications_and_alerts")
    if _has_any_token(constraints + [scope], ["surgery", "operation theatre", "operation theater", "pre-op", "post-op", "perioperative"]):
        out.append("surgery_and_inpatient_care")
    if "api" in constraint_text or "integration" in constraint_text:
        out.append("third_party_integration")
    if "authenticat" in constraint_text or "authoris" in constraint_text or "authoriz" in constraint_text:
        out.append("identity_and_access_management")
    if "concurrent" in constraint_text or "availability" in constraint_text or "fault" in constraint_text:
        out.append("scalability_and_resilience")

    return out


def _brief_flow_texts(brief: dict[str, Any] | None) -> list[str]:
    out: list[str] = []
    for cap in list((brief or {}).get("capabilities") or []):
        if not isinstance(cap, dict):
            continue
        # Support both V1 ("name") and V2 ("label" / "module_id") brief formats.
        name = _norm_text(cap.get("name") or cap.get("label") or cap.get("module_id") or "")
        if name:
            out.append(name)
        for flow in list(cap.get("selected_flows") or []) + list(cap.get("custom_flows") or []):
            flow_s = _norm_text(flow)
            if flow_s:
                out.append(flow_s)
    return out


def build_core_journeys(
    *,
    brief: dict[str, Any] | None,
    domain_pack: dict[str, Any] | None,
    agent_kit: dict[str, Any] | None,
    rag_hits: list[dict[str, Any]],
    seed_journeys: list[str] | None = None,
) -> list[str]:
    domain = _safe_domain(domain_pack)
    canon_domain = resolve_domain(domain)
    constraints = [_norm_text(c) for c in list((brief or {}).get("constraints") or []) if _norm_text(c)]
    scope = _norm_text((brief or {}).get("scope") or "")
    roles = _roles_from_agent_kit(agent_kit)

    scores: dict[str, int] = {}

    primary_journey = _norm_text((domain_pack or {}).get("journey") or "")
    if primary_journey:
        _add_journey_score(scores, primary_journey, 6)
        _add_keyword_journeys(scores, primary_journey, 3)

    for seed in list(seed_journeys or []):
        _add_journey_score(scores, seed, 3)

    role_journey_map = get_role_journeys(domain)
    for role in {_norm_key(r) for r in roles}:
        for keyword, mapped in role_journey_map.items():
            if keyword in role:
                for journey in mapped:
                    _add_journey_score(scores, journey, 5)

    if scope:
        _add_keyword_journeys(scores, scope, 3)

    for flow_text in _brief_flow_texts(brief):
        _add_keyword_journeys(scores, flow_text, 3)

    for constraint in constraints:
        _add_keyword_journeys(scores, constraint, 2)

    for cross_cutting in _constraint_cross_cutting(constraints, scope):
        _add_journey_score(scores, cross_cutting, 3)

    for hit in list(rag_hits or [])[:12]:
        journey = _norm_text(hit.get("journey") or "")
        if journey:
            _add_journey_score(scores, journey, 3)

        title = _norm_text(hit.get("title") or "")
        snippet = _norm_text(hit.get("snippet") or "")
        if title:
            _add_keyword_journeys(scores, title, 1)
        if snippet:
            _add_keyword_journeys(scores, snippet, 1)

    for anchor in _DOMAIN_JOURNEY_FALLBACKS.get(canon_domain, []):
        _add_journey_score(scores, anchor, 1)

    if not scores:
        _add_journey_score(scores, primary_journey or "core_workflow", 1)

    priority = _DOMAIN_JOURNEY_PRIORITY.get(canon_domain, [])
    priority_rank = {journey: idx for idx, journey in enumerate(priority)}
    ranked = sorted(
        scores.items(),
        key=lambda item: (
            -int(item[1]),
            int(priority_rank.get(item[0], len(priority) + 100)),
            item[0],
        ),
    )

    max_journeys = 10 if canon_domain == "hospital" else 8
    min_journeys = 6
    selected = [journey for journey, _score in ranked[:max_journeys]]

    for fallback in _DOMAIN_JOURNEY_FALLBACKS.get(
        canon_domain,
        [
            "record_management",
            "reporting_analytics",
            "identity_and_access_management",
            "audit_and_compliance",
            "notifications_and_alerts",
            "transaction_processing",
        ],
    ):
        if len(selected) >= min_journeys:
            break
        canon = _canonicalize_journey(fallback)
        if canon and canon not in selected:
            selected.append(canon)

    if canon_domain == "hospital":
        surgery_journey = "surgery_and_inpatient_care"
        if surgery_journey not in selected:
            if len(selected) < max_journeys:
                selected.append(surgery_journey)
            elif selected:
                drop_idx = max(
                    range(len(selected)),
                    key=lambda idx: (
                        int(priority_rank.get(selected[idx], len(priority) + 100)),
                        selected[idx],
                    ),
                )
                selected[drop_idx] = surgery_journey

    return canonicalize_journeys(selected)


def _journey_label(journey: str) -> str:
    return _canonicalize_journey(journey).replace("_", " ").strip()


def _top_rag_journey_themes(rag_hits: list[dict[str, Any]], limit: int = 3) -> list[str]:
    scores: dict[str, float] = {}
    for hit in list(rag_hits or [])[:12]:
        journey = _norm_text(hit.get("journey") or "")
        if not journey:
            continue
        canon = _canonicalize_journey(journey)
        if not canon:
            continue
        score = hit.get("score")
        weight = 1.0
        if isinstance(score, (int, float)):
            weight = max(0.1, float(score))
        scores[canon] = float(scores.get(canon, 0.0)) + weight

    ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    return [journey for journey, _ in ranked[:limit]]


def _has_any_token(texts: list[str], tokens: list[str]) -> bool:
    merged = " ".join(_norm_key(txt) for txt in texts)
    return any(token in merged for token in tokens)


def build_main_goals(
    *,
    brief: dict[str, Any] | None,
    domain_pack: dict[str, Any] | None,
    key_personas: list[str],
    core_journeys: list[str],
    rag_hits: list[dict[str, Any]],
) -> list[str]:
    domain = _safe_domain(domain_pack)
    canon_domain = resolve_domain(domain)
    constraints = [_norm_text(c) for c in list((brief or {}).get("constraints") or []) if _norm_text(c)]

    goals: list[str] = [
        f"Translate the {domain} scope into testable, role-aware requirements and acceptance criteria."
    ]

    if any(
        "audit" in _norm_key(c) or "privacy" in _norm_key(c) or "role-based access" in _norm_key(c)
        for c in constraints
    ):
        goals.append("Enforce privacy, auditable access, and governance controls for sensitive operations.")

    top_themes = _top_rag_journey_themes(rag_hits, limit=3)
    if top_themes:
        theme_txt = ", ".join(_journey_label(j) for j in top_themes)
        goals.append(f"Ground priorities in retrieved evidence themes: {theme_txt}.")

    journey_priority = _DOMAIN_JOURNEY_PRIORITY.get(canon_domain, [])
    selected_journeys = set(core_journeys)
    for journey in journey_priority + sorted(selected_journeys):
        if journey not in selected_journeys:
            continue
        template = _JOURNEY_GOAL_TEMPLATES.get(journey)
        if template:
            goals.append(template)

    persona_low = {_norm_key(p) for p in key_personas}
    if canon_domain == "hospital" and "patient" in persona_low:
        goals.append(
            "Provide patient self-service visibility for appointments, prescriptions, lab reports, and invoices."
        )

    goals = _unique_preserve(goals)
    if len(goals) < 4:
        goals.append(f"Deliver core requirements for {domain} in a deterministic pipeline.")

    return goals[:10]


def build_risks(
    *,
    brief: dict[str, Any] | None,
    domain_pack: dict[str, Any] | None,
    key_personas: list[str],
    core_journeys: list[str],
    rag_hits: list[dict[str, Any]],
) -> list[str]:
    domain = _safe_domain(domain_pack)
    canon_domain = resolve_domain(domain)
    constraints = [_norm_text(c) for c in list((brief or {}).get("constraints") or []) if _norm_text(c)]

    risks: list[str] = list(_DOMAIN_BASE_RISKS.get(canon_domain, []))
    journeys = set(core_journeys)
    top_themes = _top_rag_journey_themes(rag_hits, limit=3)

    if top_themes:
        theme_txt = ", ".join(_journey_label(j) for j in top_themes)
        risks.append(f"Evidence-heavy workflows ({theme_txt}) require consistent controls to prevent operational drift.")

    if "identity_and_access_management" in journeys or _has_any_token(constraints, ["privacy", "access", "role-based"]):
        risks.append("Role-permission drift can expose sensitive data beyond authorized personas.")

    if "patient_monitoring" in journeys or _has_any_token(constraints, ["emergency", "inpatient", "triage"]):
        risks.append("Downtime or latency during emergency and inpatient workflows can delay time-critical decisions.")
    if "surgery_and_inpatient_care" in journeys or _has_any_token(constraints, ["surgery", "operation theatre", "operation theater", "pre-op", "post-op", "perioperative"]):
        risks.append("Surgery scheduling, pre-op checklist, or post-op handoff failures can create perioperative safety events.")

    if "lab_management" in journeys:
        risks.append("Delayed or incorrect lab result escalation can impact treatment timing and safety.")

    if "prescription_management" in journeys:
        risks.append("Prescription-to-dispensing mismatches can create medication safety incidents.")

    if "transaction_processing" in journeys or _has_any_token(constraints, ["billing", "insurance"]):
        risks.append("Billing and insurance mismatch across care events can block discharge and payment settlement.")

    if "audit_and_compliance" in journeys or _has_any_token(constraints, ["audit", "compliance", "traceability"]):
        risks.append("Incomplete event traceability can weaken compliance investigations and dispute resolution.")

    persona_low = {_norm_key(p) for p in key_personas}
    if canon_domain == "hospital" and {"doctor", "nurse", "pharmacist"}.intersection(persona_low):
        risks.append("Clinical handoff gaps between care roles can cause incomplete or inconsistent treatment context.")

    risks = _unique_preserve(risks)
    return risks[:8]


def build_assumptions(
    *,
    brief: dict[str, Any] | None,
    domain_pack: dict[str, Any] | None,
    key_personas: list[str],
    core_journeys: list[str],
    rag_hits: list[dict[str, Any]],
    rag_manifest_hash: str | None,
) -> list[str]:
    domain = _safe_domain(domain_pack)
    canon_domain = resolve_domain(domain)
    constraints = [_norm_text(c) for c in list((brief or {}).get("constraints") or []) if _norm_text(c)]

    assumptions: list[str] = list(_DOMAIN_BASE_ASSUMPTIONS.get(canon_domain, []))
    journeys = set(core_journeys)
    top_themes = _top_rag_journey_themes(rag_hits, limit=3)

    if _has_any_token(constraints, ["walk-in", "walk in", "scheduled appointment"]):
        assumptions.append("The operating model must support both scheduled and walk-in workflows during peak hours.")

    if _has_any_token(constraints, ["concurrent", "peak", "availability"]):
        assumptions.append("Front desk, clinical, lab, pharmacy, and billing teams may access the system concurrently.")

    if "transaction_processing" in journeys:
        assumptions.append("Insurance policy checks and payment settlement services are reachable for billing workflows.")

    if "notifications_and_alerts" in journeys:
        assumptions.append("Notification channels are available for reminders, escalations, and status updates.")
    if "surgery_and_inpatient_care" in journeys:
        assumptions.append("Operation theatre scheduling, pre-op checklist, and post-op handoff records are maintained in structured form.")

    if "audit_and_compliance" in journeys or _has_any_token(constraints, ["audit", "compliance", "traceability"]):
        assumptions.append("Audit timestamps and actor identity are captured for sensitive workflow actions.")

    # RAG-grounded items come before persona-specific additions so they survive the [:8] slice.
    if top_themes:
        theme_txt = ", ".join(_journey_label(j) for j in top_themes)
        assumptions.append(f"Retrieved evidence themes ({theme_txt}) are representative grounding inputs for this run.")

    if rag_manifest_hash:
        assumptions.append(f"RAG pinned manifest hash: {rag_manifest_hash}.")

    # Persona-aware additions — best-effort bonus when capacity remains after high-priority items.
    persona_low = {_norm_key(p) for p in key_personas}
    if canon_domain == "hospital" and {"doctor", "nurse"}.intersection(persona_low):
        assumptions.append(
            "Clinical staff (doctors, nurses) access the system from shared workstations and mobile devices during ward rounds."
        )
    if canon_domain == "hospital" and "patient" in persona_low:
        assumptions.append(
            "Patients interact with the system through a self-service portal for appointments, prescriptions, and invoices."
        )
    if canon_domain == "finance" and {"customer", "teller"}.intersection(persona_low):
        assumptions.append(
            "Customers and tellers operate within the same transaction boundary with role-separated permissions."
        )
    if canon_domain == "ecommerce" and {"customer", "seller"}.intersection(persona_low):
        assumptions.append(
            "Customers and sellers share catalog and order data through role-separated views."
        )

    # Keep one deterministic technical assumption that helps downstream consistency.
    assumptions.append("Artifacts are generated from canonical JSON for reproducibility.")

    assumptions = _unique_preserve(assumptions)
    return assumptions[:8]


def build_context_pack(
    *,
    brief: dict[str, Any] | None,
    domain_pack: dict[str, Any] | None,
    agent_kit: dict[str, Any] | None,
    rag_hits: list[dict[str, Any]],
    rag_manifest_hash: str | None,
) -> dict[str, Any]:
    domain = _safe_domain(domain_pack)

    key_personas = build_key_personas(brief=brief, domain_pack=domain_pack, agent_kit=agent_kit)
    core_journeys = build_core_journeys(
        brief=brief,
        domain_pack=domain_pack,
        agent_kit=agent_kit,
        rag_hits=rag_hits,
    )
    main_goals = build_main_goals(
        brief=brief,
        domain_pack=domain_pack,
        key_personas=key_personas,
        core_journeys=core_journeys,
        rag_hits=rag_hits,
    )

    risks = build_risks(
        brief=brief,
        domain_pack=domain_pack,
        key_personas=key_personas,
        core_journeys=core_journeys,
        rag_hits=rag_hits,
    )

    assumptions = build_assumptions(
        brief=brief,
        domain_pack=domain_pack,
        key_personas=key_personas,
        core_journeys=core_journeys,
        rag_hits=rag_hits,
        rag_manifest_hash=rag_manifest_hash,
    )

    rag_ids = _unique_preserve([str(h.get("id")) for h in rag_hits if h.get("id")])
    rag_titles = _unique_preserve([str(h.get("title")) for h in rag_hits if h.get("title")])

    pack = ContextPackMaf(
        domain=domain,
        main_goals=main_goals,
        key_personas=key_personas,
        core_journeys=core_journeys,
        risks=risks,
        assumptions=assumptions,
        rag_hit_ids=rag_ids[:20],
        rag_hit_titles=rag_titles[:20],
        rag_manifest_hash=rag_manifest_hash,
        version=1,
    )

    return pack.model_dump()


async def run_system_analyst_agent(
    *,
    db: Any,
    session_id: str,
    run_id: str,
    node_id: str,
    brief: dict[str, Any] | None,
    domain_pack: dict[str, Any] | None,
    agent_kit: dict[str, Any] | None,
    rag_hits: list[dict[str, Any]],
    rag_manifest_hash: str | None,
) -> dict[str, Any]:
    t0 = perf_counter()

    await emit_trace(
        db=db,
        session_id=session_id,
        run_id=run_id,
        agent="system_analyst",
        type="agent_started",
        data={
            "node_id": node_id,
            "domain": _safe_domain(domain_pack),
            "hit_count": len(rag_hits),
        },
        node_id=node_id,
    )

    pack = build_context_pack(
        brief=brief,
        domain_pack=domain_pack,
        agent_kit=agent_kit,
        rag_hits=rag_hits,
        rag_manifest_hash=rag_manifest_hash,
    )

    latency_ms = int((perf_counter() - t0) * 1000)

    await emit_trace(
        db=db,
        session_id=session_id,
        run_id=run_id,
        agent="system_analyst",
        type="agent_completed",
        data={
            "node_id": node_id,
            "domain": pack.get("domain"),
            "hit_count": len(rag_hits),
            "context_sections": [
                "main_goals",
                "key_personas",
                "core_journeys",
                "risks",
                "assumptions",
            ],
        },
        latency_ms=latency_ms,
        node_id=node_id,
    )

    return pack
