# -*- coding: utf-8 -*-
from __future__ import annotations

import re
from time import perf_counter
from typing import Any

from orchestrator.trace import emit_trace

from maf.agents._schema_guard import ContextPackMaf
from maf.agents.leaddev_domains import resolve_domain, get_role_journeys


# ── Journey canonicalization ──────────────────────────────────────────────────
# Any string (LLM-generated or deterministic) is passed through these two steps:
#   1. normalise to snake_case
#   2. map well-known synonyms to the canonical term
#
# Canonical journey set for hospital-like domains (extend as needed):
_JOURNEY_SYNONYMS: dict[str, str] = {
    # appointment
    "appointment_scheduling": "appointment_management",
    "appointment_scheduling_and_management": "appointment_management",
    "appointment_booking": "appointment_management",
    "scheduling_and_appointment_management": "appointment_management",
    # patient
    "patient_registration": "patient_onboarding",
    "patient_registration_and_onboarding": "patient_onboarding",
    "patient_registration_and_management": "patient_onboarding",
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
    # billing / transaction
    "billing": "transaction_processing",
    "billing_and_payments": "transaction_processing",
    "billing_and_payment": "transaction_processing",
    "billing_and_payment_processing": "transaction_processing",
    "billing_operator_dashboard_access": "transaction_processing",
    "payment_processing": "transaction_processing",
    "invoice_management": "transaction_processing",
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
    # audit
    "compliance": "audit_and_compliance",
    "audit": "audit_and_compliance",
    "audit_logging": "audit_and_compliance",
    "audit_and_compliance_reporting": "audit_and_compliance",
    "compliance_reporting": "audit_and_compliance",
    "regulatory_reporting": "audit_and_compliance",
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
    # data retention
    "data_retention": "data_retention_and_archival",
    "archival": "data_retention_and_archival",
    # misc
    "core": "core_workflow",
    "core_operations": "core_workflow",
}


def _canonicalize_journey(raw: str) -> str:
    """Normalise a journey name to deterministic snake_case and apply synonym map."""
    # 1. lowercase + replace & → and
    s = raw.lower().strip().replace("&", "and")
    # 2. replace any non-alphanumeric run (except underscore) with _
    s = re.sub(r"[^a-z0-9]+", "_", s)
    # 3. collapse consecutive underscores + strip leading/trailing
    s = re.sub(r"_+", "_", s).strip("_")
    # 4. synonym map
    return _JOURNEY_SYNONYMS.get(s, s)


def canonicalize_journeys(journeys: list[str]) -> list[str]:
    """Canonicalize, map synonyms, deduplicate and sort a list of journey names."""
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
    for a in agents:
        r = (a.get("role") or "").strip()
        if r:
            roles.append(r)
    # stable unique order
    out: list[str] = []
    seen: set[str] = set()
    for r in roles:
        k = r.lower()
        if k in seen:
            continue
        seen.add(k)
        out.append(r)
    return out


def build_context_pack(
    *,
    brief: dict[str, Any] | None,
    domain_pack: dict[str, Any] | None,
    agent_kit: dict[str, Any] | None,
    rag_hits: list[dict[str, Any]],
    rag_manifest_hash: str | None,
) -> dict[str, Any]:
    domain = _safe_domain(domain_pack)
    constraints = list((brief or {}).get("constraints") or [])
    scope = str((brief or {}).get("scope") or "").strip()

    roles = _roles_from_agent_kit(agent_kit)

    rag_ids = [str(h.get("id")) for h in rag_hits if h.get("id")]
    rag_titles = [str(h.get("title")) for h in rag_hits if h.get("title")]

    # Deterministic, slim sections.
    main_goals = []
    if scope:
        main_goals.append(scope[:220])
    main_goals.append(f"Deliver core requirements for {domain} in a deterministic pipeline.")

    assumptions = [
        "Requirements are captured as user stories with <= 6 acceptance criteria each.",
        "Artifacts are generated from canonical JSON for reproducibility.",
    ]
    if constraints:
        assumptions.append("Constraints: " + "; ".join([str(c).strip() for c in constraints if str(c).strip()]))
    if rag_manifest_hash:
        assumptions.append(f"RAG pinned manifest hash: {rag_manifest_hash}.")

    risks = [
        "Ambiguous requirements may reduce testability.",
        "Security/privacy requirements may be under-specified.",
        "Non-functional requirements may require explicit tagging.",
    ]

    core_journeys: list[str] = []

    # 1. Seed with DDA-detected primary journey (hint only)
    primary_journey = (domain_pack or {}).get("journey")
    if primary_journey:
        core_journeys.append(str(primary_journey))

    # 2. Expand journeys based on detected personas / roles (domain-aware)
    role_lower = {r.lower() for r in roles}
    canon_domain = resolve_domain(domain)
    role_journey_map = get_role_journeys(domain)
    for r in role_lower:
        for keyword, journeys in role_journey_map.items():
            if keyword in r:
                core_journeys.extend(journeys)

    # 3. Infer cross-cutting journeys from constraints
    constraint_text = " ".join(str(c).lower() for c in constraints)
    if "audit" in constraint_text or "tamper" in constraint_text or "non-repud" in constraint_text:
        core_journeys.append("audit_and_compliance")
    if "encrypt" in constraint_text or "privacy" in constraint_text or "pii" in constraint_text:
        core_journeys.append("identity_and_access_management")
    if "data" in constraint_text and ("retain" in constraint_text or "archiv" in constraint_text):
        core_journeys.append("data_retention_and_archival")
    if "region" in constraint_text or "residency" in constraint_text:
        core_journeys.append("multi_region_deployment")
    if "offline" in constraint_text or "sync" in constraint_text:
        core_journeys.append("offline_sync_and_reconciliation")
    if "multi-language" in constraint_text or "locale" in constraint_text or "i18n" in constraint_text:
        core_journeys.append("localization")
    if "notification" in constraint_text or "communications" in scope.lower():
        core_journeys.append("notifications_and_alerts")
    if "api" in constraint_text or "integration" in constraint_text:
        core_journeys.append("third_party_integration")
    if "authenticat" in constraint_text or "authoris" in constraint_text or "authoriz" in constraint_text:
        core_journeys.append("identity_and_access_management")
    if "concurrent" in constraint_text or "availability" in constraint_text or "fault" in constraint_text:
        core_journeys.append("scalability_and_resilience")

    # 4. Infer from scope text
    scope_lower = scope.lower()
    if "transaction" in scope_lower:
        core_journeys.append("transaction_processing")
    if "search" in scope_lower or "filter" in scope_lower:
        core_journeys.append("search_and_filtering")
    if "notification" in scope_lower or "communication" in scope_lower:
        core_journeys.append("notifications_and_alerts")
    if "report" in scope_lower or "analytics" in scope_lower:
        core_journeys.append("reporting_analytics")
    if "record" in scope_lower:
        core_journeys.append("record_management")

    # 5. Deduplicate and sort; enforce minimum of 6
    core_journeys = sorted(set(core_journeys))

    if len(core_journeys) < 6:
        # Pad with generic cross-cutting journeys not already present
        generic_fallbacks = [
            "core_workflow", "record_management", "reporting_analytics",
            "identity_and_access_management", "notifications_and_alerts",
            "data_retention_and_archival",
        ]
        for fb in generic_fallbacks:
            if fb not in core_journeys:
                core_journeys.append(fb)
            if len(core_journeys) >= 6:
                break

    # Canonicalize to snake_case, apply synonym map, deduplicate, sort
    core_journeys = canonicalize_journeys(core_journeys)

    pack = ContextPackMaf(
        domain=domain,
        main_goals=sorted(set([g for g in main_goals if g])),
        key_personas=sorted(set(roles))[:10],
        core_journeys=core_journeys,
        risks=sorted(set([r for r in risks if r])),
        assumptions=[a for a in assumptions if a],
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
