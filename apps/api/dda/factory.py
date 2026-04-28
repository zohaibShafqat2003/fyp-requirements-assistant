# -*- coding: utf-8 -*-
"""

L1 DDA Factory — Build dynamic domain agents from DomainPack.



This module provides:

- build_agents(): Create role-specific agents for a domain

- prepare_agentkit(): Full L1 pipeline (detect + build agents)



For Hospital domain: Patient, Doctor, Clerk, Staff agents

For other domains: Generic EndUser + Admin fallback agents

"""



from __future__ import annotations



import re
from typing import List, Callable



from .detector import detect_domain

from .loaders import (

    load_ontology,

    list_kp_ids_for_role,

)

from .models import (

    AgentConfig,

    AgentKit,

    BriefInput,

    DomainPack,

)

from .trace import emit_trace





# ============================================================

# Internal helpers

# ============================================================





def _domain_id_from_pack(domain_pack: DomainPack) -> str:

    """

    Derive a compact domain id (slug) from a DomainPack.



    Preference order:

      1) ontology_ref prefix (e.g. 'hospital-v1' -> 'hospital')

      2) first word from domain name (e.g. 'Hospital Management' -> 'hospital')

    """

    if domain_pack.ontology_ref:

        # e.g. "hospital-v1" or "hospital-v2"

        ref = domain_pack.ontology_ref.strip().lower()

        if "-v" in ref:

            return ref.split("-v", 1)[0]



    # Fallback: try to slugify the human-readable name

    return domain_pack.domain.split()[0].strip().lower()





def _default_policies_for_domain(domain_id: str) -> List[str]:

    """

    Provide a small set of high-level policies for the AgentKit.

    """

    if domain_id == "hospital":

        return [

            "Respect patient privacy and confidentiality.",

            "Separate clinical responsibilities from billing responsibilities.",

            "Apply least-privilege access to all patient data.",

        ]



    if domain_id == "school":

        return [

            "Protect academic privacy for student records.",

            "Protect fee and financial privacy for students and guardians.",

            "Apply role-based access control for teachers, students, and admins.",

        ]



    if domain_id == "ecommerce":

        return [

            "Handle all payment data securely and never store it in plain text.",

            "Protect customer personal data and use it only for order processing and support.",

            "Ensure sellers cannot see sensitive payment details beyond what is necessary.",

        ]



    # Generic placeholder for other domains

    return [

        f"Generic policies for domain '{domain_id}' (v1 placeholder).",

        "Follow role-based access control and do not expose sensitive data.",

    ]





def _make_agent_id(domain_id: str, role_slug: str) -> str:

    """

    Deterministic agent id generator.



    Example:

      domain_id='hospital', role_slug='patient'

      -> 'dda:hospital:patient:v1'

    """

    return f"dda:{domain_id}:{role_slug}:v1"


def _hospital_role_function_goals(role_name: str) -> list[str]:
    role_key = role_name.lower().strip()
    if any(token in role_key for token in ["reception", "front desk", "clerk", "registration"]):
        return [
            "Register new and walk-in patients with validated demographic and guardian details.",
            "Handle returning patient lookup and appointment queue coordination.",
            "Capture intake updates while preserving auditability and privacy controls.",
        ]
    if any(token in role_key for token in ["nurse", "triage"]):
        return [
            "Record and update patient care observations and triage status.",
            "Coordinate inpatient monitoring and discharge-readiness workflows with doctors.",
            "Escalate critical clinical alerts using auditable handoff workflows.",
        ]
    if any(token in role_key for token in ["billing", "finance", "cashier"]):
        return [
            "Generate invoices and reconcile service charges with payment records.",
            "Track insurance claim tagging and payment settlement status.",
            "Resolve billing exceptions with complete audit traceability.",
        ]
    if any(token in role_key for token in ["admin", "administrator", "compliance"]):
        return [
            "Manage user access, role assignments, and governance policies.",
            "Review audit logs, compliance exceptions, and consent controls.",
            "Maintain operational oversight with least-privilege enforcement.",
        ]
    if any(token in role_key for token in ["doctor", "physician", "consultant"]):
        return [
            "Document consultations, diagnoses, and treatment plans accurately.",
            "Review diagnostics and issue clinically safe medication orders.",
            "Approve admissions and discharge decisions with full traceability.",
        ]
    if any(token in role_key for token in ["pharmacist", "pharmacy"]):
        return [
            "Validate prescriptions against medication safety checks before dispensing.",
            "Dispense medicines and maintain auditable dispense history.",
            "Escalate substitution and drug-interaction risks to authorized clinicians.",
        ]
    if any(token in role_key for token in ["lab", "laboratory", "technician"]):
        return [
            "Track sample collection and process diagnostics accurately.",
            "Enter and release lab results with critical-value escalation.",
            "Maintain chain-of-custody and auditability for lab workflows.",
        ]
    if "patient" in role_key:
        return [
            "Book and manage appointments through approved self-service workflows.",
            "View prescriptions, lab reports, and billing artifacts shared by care teams.",
            "Maintain profile and consent information with privacy safeguards.",
        ]
    return []


def _make_generic_agent(domain_id: str, role_name: str) -> AgentConfig:
    """Create a generic agent for roles not present in ontology builders."""
    role_slug = re.sub(r"[^a-z0-9]+", "_", role_name.lower().strip()).strip("_")
    role_goals = _hospital_role_function_goals(role_name) if domain_id == "hospital" else []
    if not role_goals:
        role_goals = [f"Fulfil {role_name} responsibilities within the {domain_id} domain."]
    return AgentConfig(
        id=_make_agent_id(domain_id, role_slug or "role"),
        role=role_name,
        persona=f"Represents the {role_name} role in the {domain_id} system.",
        goals=role_goals,
        guardrails=["Follow role-based access control and domain privacy policies."],
        kp_ids=[],
        tools=["rag.search"],
        triggers=["after_domain_detection", "before_ba_stories"],
        version=1,
    )





# ============================================================

# Hospital-specific agent builders

# ============================================================





def _make_hospital_patient_agent(domain_id: str) -> AgentConfig:

    """Build the Patient agent for hospital domain."""

    role = "Patient"

    role_slug = "patient"

    kp_ids = list_kp_ids_for_role(domain_id, role)



    return AgentConfig(

        id=_make_agent_id(domain_id, role_slug),

        role=role,

        persona=(

            "Represents a patient using the hospital system to manage their "

            "appointments, visits, lab results, and bills."

        ),

        goals=[

            "Book, reschedule, and cancel appointments with doctors.",

            "View prescriptions and lab test results shared by doctors.",

            "Review billing summaries and payment history.",

        ],

        guardrails=[

            "Cannot modify clinical notes or diagnoses recorded by doctors.",

            "Cannot override or delete official billing records.",

        ],

        kp_ids=kp_ids,

        tools=[

            "rag.search",            # later bound to your RAG layer

            "validate.requirements"  # example future validation tool

        ],

        triggers=[

            "after_domain_detection",

            "before_ba_stories",

        ],

        version=1,

    )





def _make_hospital_doctor_agent(domain_id: str) -> AgentConfig:

    """Build the Doctor agent for hospital domain."""

    role = "Doctor"

    role_slug = "doctor"

    kp_ids = list_kp_ids_for_role(domain_id, role)



    return AgentConfig(

        id=_make_agent_id(domain_id, role_slug),

        role=role,

        persona=(

            "Represents a doctor who diagnoses patients, records visits, "

            "orders tests, and issues prescriptions."

        ),

        goals=[

            "View patient history and current complaints.",

            "Record diagnoses, treatments, and clinical notes.",

            "Order lab tests and review lab results.",

            "Provide prescriptions and follow-up instructions.",

        ],

        guardrails=[

            "Cannot directly modify patient billing records or payment status.",

            "Must not access patient records without a clinical reason.",

        ],

        kp_ids=kp_ids,

        tools=[

            "rag.search",

            "validate.requirements",

        ],

        triggers=[

            "after_ba_stories",

            "during_srs_refinement",

        ],

        version=1,

    )





def _make_hospital_clerk_agent(domain_id: str) -> AgentConfig:

    """Build the Clerk agent for hospital domain."""

    role = "Clerk"

    role_slug = "clerk"

    kp_ids = list_kp_ids_for_role(domain_id, role)



    return AgentConfig(

        id=_make_agent_id(domain_id, role_slug),

        role=role,

        persona=(

            "Represents a front-desk clerk handling registrations, "

            "appointments, and basic visit information."

        ),

        goals=[

            "Register new patients and update contact details.",

            "Create, reschedule, and cancel appointments.",

            "Manage front-desk queues and check-in/check-out statuses.",

        ],

        guardrails=[

            "Cannot edit diagnoses, prescriptions, or lab results.",

            "Should not access detailed clinical notes.",

        ],

        kp_ids=kp_ids,

        tools=[

            "rag.search",

        ],

        triggers=[

            "after_domain_detection",

            "before_ba_stories",

        ],

        version=1,

    )





def _make_hospital_staff_agent(domain_id: str) -> AgentConfig:

    """Build the Staff agent for hospital domain."""

    role = "Staff"

    role_slug = "staff"

    kp_ids = list_kp_ids_for_role(domain_id, role)



    return AgentConfig(

        id=_make_agent_id(domain_id, role_slug),

        role=role,

        persona=(

            "Represents general hospital staff responsible for operational "

            "tasks such as ward and bed management."

        ),

        goals=[

            "Manage bed assignments and ward allocations.",

            "Update non-clinical status fields such as transfers.",

        ],

        guardrails=[

            "Cannot modify diagnoses, prescriptions, or financial records.",

            "Must follow hospital privacy and access control policies.",

        ],

        kp_ids=kp_ids,

        tools=[

            "rag.search",

        ],

        triggers=[

            "during_srs_refinement",

        ],

        version=1,

    )





def _make_hospital_lab_technician_agent(domain_id: str) -> AgentConfig:

    """Build the Lab Technician agent for hospital domain."""

    role = "Lab Technician"

    role_slug = "lab_technician"

    kp_ids = list_kp_ids_for_role(domain_id, role_slug)



    return AgentConfig(

        id=_make_agent_id(domain_id, role_slug),

        role=role,

        persona=(

            "Represents a laboratory technician who receives lab orders, "

            "collects samples, processes tests, and reports results."

        ),

        goals=[

            "Receive and acknowledge lab test orders from doctors.",

            "Collect and process patient samples.",

            "Enter and verify lab results in the system.",

            "Flag critical or abnormal results for immediate doctor review.",

        ],

        guardrails=[

            "Cannot modify doctor's clinical notes or prescriptions.",

            "Cannot directly change billing records.",

            "Must not release patient results without proper verification.",

        ],

        kp_ids=kp_ids,

        tools=[

            "rag.search",

        ],

        triggers=[

            "after_domain_detection",

            "before_ba_stories",

        ],

        version=1,

    )





def _make_hospital_billing_operator_agent(domain_id: str) -> AgentConfig:

    """Build the Billing Operator agent for hospital domain."""

    role = "Billing Operator"

    role_slug = "billing_operator"

    kp_ids = list_kp_ids_for_role(domain_id, role_slug)



    return AgentConfig(

        id=_make_agent_id(domain_id, role_slug),

        role=role,

        persona=(

            "Represents a billing operator who generates invoices, "

            "processes payments, handles insurance claims, and issues refunds."

        ),

        goals=[

            "Generate and issue bills after patient visits or procedures.",

            "Record and reconcile payments (cash, card, insurance).",

            "Process refunds and adjustments within approved limits.",

            "Produce billing reports for management and audit.",

        ],

        guardrails=[

            "Cannot modify clinical records, diagnoses, or prescriptions.",

            "Cannot waive fees beyond approved authority levels.",

            "Must follow financial audit and PCI-DSS guidelines.",

        ],

        kp_ids=kp_ids,

        tools=[

            "rag.search",

        ],

        triggers=[

            "after_domain_detection",

            "before_ba_stories",

        ],

        version=1,

    )





def _make_hospital_pharmacist_agent(domain_id: str) -> AgentConfig:

    """Build the Pharmacist agent for hospital domain."""

    role = "Pharmacist"

    role_slug = "pharmacist"

    kp_ids = list_kp_ids_for_role(domain_id, role_slug)



    return AgentConfig(

        id=_make_agent_id(domain_id, role_slug),

        role=role,

        persona=(

            "Represents a pharmacist who reviews prescriptions, dispenses "

            "medication, checks drug interactions, and maintains pharmacy inventory."

        ),

        goals=[

            "View and verify prescriptions issued by doctors.",

            "Dispense medication and record dispensing details.",

            "Check for drug interactions and allergies before dispensing.",

            "Manage pharmacy inventory and reorder supplies.",

        ],

        guardrails=[

            "Cannot create or modify prescriptions — read-only access to prescription data.",

            "Cannot modify clinical notes, diagnoses, or patient demographics.",

            "Must verify doctor authorization before dispensing controlled substances.",

        ],

        kp_ids=kp_ids,

        tools=[

            "rag.search",

        ],

        triggers=[

            "after_domain_detection",

            "before_ba_stories",

        ],

        version=1,

    )





def _make_hospital_compliance_officer_agent(domain_id: str) -> AgentConfig:

    """Build the Compliance Officer agent for hospital domain."""

    role = "Compliance Officer"

    role_slug = "compliance_officer"

    kp_ids = list_kp_ids_for_role(domain_id, role_slug)



    return AgentConfig(

        id=_make_agent_id(domain_id, role_slug),

        role=role,

        persona=(

            "Represents a compliance officer responsible for audit trail integrity, "

            "regulatory compliance, data retention oversight, and access audit reviews."

        ),

        goals=[

            "Verify audit log integrity and investigate tamper alerts.",

            "Review access logs for unauthorized PHI access.",

            "Manage data retention schedules and archival compliance.",

            "Generate compliance reports for regulatory submissions.",

        ],

        guardrails=[

            "Cannot modify clinical, prescription, or billing records.",

            "Cannot grant or revoke user access — read-only audit role.",

            "Must not access raw patient data beyond what audit logs expose.",

        ],

        kp_ids=kp_ids,

        tools=[

            "rag.search",

        ],

        triggers=[

            "during_srs_refinement",

        ],

        version=1,

    )





def _build_hospital_agents(domain_pack: DomainPack) -> List[AgentConfig]:

    """

    Build the set of DDAs for the hospital domain.



    Returns 8 agents: Patient, Doctor, Clerk, Staff, Lab Technician,

    Billing Operator, Pharmacist, Compliance Officer.

    """

    domain_id = _domain_id_from_pack(domain_pack)



    # Touch ontology so we fail early if configuration is missing/misnamed.

    _ = load_ontology(domain_id, version=1)



    return [

        _make_hospital_patient_agent(domain_id),

        _make_hospital_doctor_agent(domain_id),

        _make_hospital_clerk_agent(domain_id),

        _make_hospital_staff_agent(domain_id),

        _make_hospital_lab_technician_agent(domain_id),

        _make_hospital_billing_operator_agent(domain_id),

        _make_hospital_pharmacist_agent(domain_id),

        _make_hospital_compliance_officer_agent(domain_id),

    ]





# ============================================================

# School-specific agent builders

# ============================================================





def _make_school_student_agent(domain_id: str) -> AgentConfig:

    """Build the Student agent for school domain."""

    role = "Student"

    role_slug = "student"

    kp_ids = list_kp_ids_for_role(domain_id, role)



    return AgentConfig(

        id=_make_agent_id(domain_id, role_slug),

        role=role,

        persona=(

            "Represents a student using the school system to view timetable, "

            "assignments, grades, attendance, and fee status."

        ),

        goals=[

            "View personal timetable, assignments, and exam schedule.",

            "Track grades and attendance records.",

            "Monitor fee invoices and payment status.",

        ],

        guardrails=[

            "Cannot edit grades, attendance, or fee records.",

            "Cannot access other students' academic or fee data.",

        ],

        kp_ids=kp_ids,

        tools=[

            "rag.search",

        ],

        triggers=[

            "after_domain_detection",

            "before_ba_stories",

        ],

        version=1,

    )





def _make_school_teacher_agent(domain_id: str) -> AgentConfig:

    """Build the Teacher agent for school domain."""

    role = "Teacher"

    role_slug = "teacher"

    kp_ids = list_kp_ids_for_role(domain_id, role)



    return AgentConfig(

        id=_make_agent_id(domain_id, role_slug),

        role=role,

        persona=(

            "Represents a teacher managing classes, recordings of attendance, "

            "assignments, exams, and grades for students."

        ),

        goals=[

            "Create and manage assignments, quizzes, and exams.",

            "Record attendance for classes.",

            "Enter and update student marks and grades for their subjects.",

        ],

        guardrails=[

            "Cannot change fee configurations or payment statuses.",

            "Should not modify grades for students they do not teach.",

        ],

        kp_ids=kp_ids,

        tools=[

            "rag.search",

            "validate.requirements",

        ],

        triggers=[

            "after_ba_stories",

            "during_srs_refinement",

        ],

        version=1,

    )





def _make_school_admin_agent(domain_id: str) -> AgentConfig:

    """Build the SchoolAdmin agent for school domain."""

    role = "SchoolAdmin"

    role_slug = "admin"

    # Pass role_slug (not role) since KP ID uses 'admin' not 'schooladmin'

    kp_ids = list_kp_ids_for_role(domain_id, role_slug)



    return AgentConfig(

        id=_make_agent_id(domain_id, role_slug),

        role=role,

        persona=(

            "Represents a school administrator managing admissions, "

            "fee records, and system configuration."

        ),

        goals=[

            "Manage student and teacher records and profiles.",

            "Configure classes, sections, and academic structure.",

            "Generate and manage fee invoices and payment records.",

        ],

        guardrails=[

            "Must respect academic and fee privacy policies.",

            "Should not directly modify grades without proper approval.",

        ],

        kp_ids=kp_ids,

        tools=[

            "rag.search",

        ],

        triggers=[

            "during_srs_refinement",

        ],

        version=1,

    )





def _build_school_agents(domain_pack: DomainPack) -> List[AgentConfig]:

    """

    Build the set of DDAs for the school domain.



    Returns exactly 3 agents: Student, Teacher, SchoolAdmin.

    """

    domain_id = _domain_id_from_pack(domain_pack)



    # Touch ontology so we fail early if configuration is missing/misnamed.

    _ = load_ontology(domain_id, version=1)



    return [

        _make_school_student_agent(domain_id),

        _make_school_teacher_agent(domain_id),

        _make_school_admin_agent(domain_id),

    ]





# ============================================================

# E-commerce-specific agent builders

# ============================================================





def _make_ecommerce_customer_agent(domain_id: str) -> AgentConfig:

    """Build the Customer agent for e-commerce domain."""

    role = "Customer"

    role_slug = "customer"

    kp_ids = list_kp_ids_for_role(domain_id, role)



    return AgentConfig(

        id=_make_agent_id(domain_id, role_slug),

        role=role,

        persona=(

            "Represents a customer browsing products, managing the cart, placing orders, "

            "and tracking deliveries on the e-commerce platform."

        ),

        goals=[

            "Search and browse products in the catalog.",

            "Add items to cart and place orders at checkout.",

            "Track order status, deliveries, and request returns or refunds.",

        ],

        guardrails=[

            "Cannot modify product prices, stock, or other customers' orders.",

            "Cannot access internal seller configuration or sensitive payment data.",

        ],

        kp_ids=kp_ids,

        tools=[

            "rag.search",

        ],

        triggers=[

            "after_domain_detection",

            "before_ba_stories",

        ],

        version=1,

    )





def _make_ecommerce_seller_agent(domain_id: str) -> AgentConfig:

    """Build the Seller agent for e-commerce domain."""

    role = "Seller"

    role_slug = "seller"

    kp_ids = list_kp_ids_for_role(domain_id, role)



    return AgentConfig(

        id=_make_agent_id(domain_id, role_slug),

        role=role,

        persona=(

            "Represents a seller listing products, managing inventory, and fulfilling orders."

        ),

        goals=[

            "Create and update product listings including price and stock.",

            "Review and fulfill incoming customer orders.",

            "Update shipment and order status throughout the delivery lifecycle.",

        ],

        guardrails=[

            "Cannot view full payment details or card data.",

            "Cannot access other sellers' products or orders.",

        ],

        kp_ids=kp_ids,

        tools=[

            "rag.search",

            "validate.requirements",

        ],

        triggers=[

            "after_ba_stories",

            "during_srs_refinement",

        ],

        version=1,

    )





def _make_ecommerce_support_agent(domain_id: str) -> AgentConfig:

    """Build the Support agent for e-commerce domain."""

    role = "Support"

    role_slug = "support"

    kp_ids = list_kp_ids_for_role(domain_id, role)



    return AgentConfig(

        id=_make_agent_id(domain_id, role_slug),

        role=role,

        persona=(

            "Represents a support agent handling issues with orders, deliveries, "

            "returns, and refunds for customers."

        ),

        goals=[

            "View and investigate customer orders and shipment status.",

            "Initiate returns and refunds when appropriate.",

            "Record support interactions and escalate complex issues.",

        ],

        guardrails=[

            "Should not change prices, stock, or seller configuration.",

            "Must not share customer personal data outside support workflows.",

        ],

        kp_ids=kp_ids,

        tools=[

            "rag.search",

        ],

        triggers=[

            "during_srs_refinement",

        ],

        version=1,

    )





def _build_ecommerce_agents(domain_pack: DomainPack) -> List[AgentConfig]:

    """

    Build the set of DDAs for the e-commerce domain.



    Returns exactly 3 agents: Customer, Seller, Support.

    """

    domain_id = _domain_id_from_pack(domain_pack)



    # Ensure ontology exists and matches configuration

    _ = load_ontology(domain_id, version=1)



    return [

        _make_ecommerce_customer_agent(domain_id),

        _make_ecommerce_seller_agent(domain_id),

        _make_ecommerce_support_agent(domain_id),

    ]





# ============================================================

# Generic / fallback agent builders

# ============================================================





def _build_generic_agents(domain_pack: DomainPack) -> List[AgentConfig]:

    """

    Minimal generic agents for domains that do not yet have

    a dedicated ontology + KP configuration.



    This ensures the system does not crash even if we later

    add new domains to the catalog.



    Returns 2 agents: EndUser, Admin.

    """

    domain_id = _domain_id_from_pack(domain_pack)



    end_user = AgentConfig(

        id=_make_agent_id(domain_id, "enduser"),

        role="EndUser",

        persona="Represents a typical end user interacting with the system.",

        goals=[

            "Express goals and workflows in the given domain.",

            "Ensure basic user interactions are covered in requirements.",

        ],

        guardrails=[

            "Cannot modify internal or administrative data.",

        ],

        kp_ids=[],

        tools=["rag.search"],

        triggers=["after_domain_detection"],

        version=1,

    )



    admin = AgentConfig(

        id=_make_agent_id(domain_id, "admin"),

        role="Admin",

        persona="Represents an administrator managing configuration and access.",

        goals=[

            "Manage user accounts, roles, and permissions.",

            "Oversee high-level configuration and system parameters.",

        ],

        guardrails=[

            "Must not expose sensitive data to unauthorized users.",

        ],

        kp_ids=[],

        tools=["rag.search"],

        triggers=["during_srs_refinement"],

        version=1,

    )



    return [end_user, admin]





# ============================================================

# Public API

# ============================================================


_HOSPITAL_ONTOLOGY_BUILDERS: dict[str, Callable[[str], AgentConfig]] = {
    "patient": _make_hospital_patient_agent,
    "doctor": _make_hospital_doctor_agent,
    "clerk": _make_hospital_clerk_agent,
    "staff": _make_hospital_staff_agent,
    "lab technician": _make_hospital_lab_technician_agent,
    "billing operator": _make_hospital_billing_operator_agent,
    "pharmacist": _make_hospital_pharmacist_agent,
    "compliance officer": _make_hospital_compliance_officer_agent,
}

_SCHOOL_ONTOLOGY_BUILDERS: dict[str, Callable[[str], AgentConfig]] = {
    "student": _make_school_student_agent,
    "teacher": _make_school_teacher_agent,
    "schooladmin": _make_school_admin_agent,
    "school admin": _make_school_admin_agent,
    "admin": _make_school_admin_agent,
}

_ECOMMERCE_ONTOLOGY_BUILDERS: dict[str, Callable[[str], AgentConfig]] = {
    "customer": _make_ecommerce_customer_agent,
    "seller": _make_ecommerce_seller_agent,
    "support": _make_ecommerce_support_agent,
}

_ONTOLOGY_ROLE_BUILDERS_BY_DOMAIN: dict[str, dict[str, Callable[[str], AgentConfig]]] = {
    "hospital": _HOSPITAL_ONTOLOGY_BUILDERS,
    "school": _SCHOOL_ONTOLOGY_BUILDERS,
    "ecommerce": _ECOMMERCE_ONTOLOGY_BUILDERS,
}


def _normalize_brief_roles(roles: List[str] | None) -> List[str]:
    out: List[str] = []
    seen: set[str] = set()
    for role in list(roles or []):
        text = str(role).strip()
        if not text:
            continue
        key = text.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(text)
    return out


def _build_agents_from_brief_roles(
    domain_pack: DomainPack,
    domain_id: str,
    brief_roles: List[str],
) -> List[AgentConfig]:
    """Build agents from canonical brief roles with ontology enrichment when available."""
    _ = domain_pack
    _ = load_ontology(domain_id, version=1)
    domain_builders = _ONTOLOGY_ROLE_BUILDERS_BY_DOMAIN.get(domain_id, {})
    agents: List[AgentConfig] = []

    for role_name in brief_roles:
        role_name = str(role_name).strip()
        if not role_name:
            continue
        low = role_name.lower()
        builder = domain_builders.get(low)
        if builder:
            agents.append(builder(domain_id))
        else:
            agents.append(_make_generic_agent(domain_id, role_name))

    return agents





def build_agents(
    domain_pack: DomainPack,
    brief_roles: List[str] | None = None,
) -> List[AgentConfig]:

    """

    Build domain-specific agents (DDAs) for a given DomainPack.



    For v1:

      - domain 'Hospital Management' (id 'hospital'):

          -> Patient, Doctor, Clerk, Staff (4 agents)

      - domain 'School Management' (id 'school'):

          -> Student, Teacher, SchoolAdmin (3 agents)

      - domain 'E-commerce Platform' (id 'ecommerce'):

          -> Customer, Seller, Support (3 agents)

      - other domains:

          -> Minimal generic EndUser + Admin agents (2 agents)



    Args:

        domain_pack: Detected domain pack from detector.



    Returns:

        List of AgentConfig objects for the domain.

    """

    domain_id = _domain_id_from_pack(domain_pack)

    if brief_roles:
        return _build_agents_from_brief_roles(domain_pack, domain_id, brief_roles)



    if domain_id == "hospital":

        return _build_hospital_agents(domain_pack)



    if domain_id == "school":

        return _build_school_agents(domain_pack)



    if domain_id == "ecommerce":

        return _build_ecommerce_agents(domain_pack)



    # Fallback for any other domain we may add later

    return _build_generic_agents(domain_pack)





def prepare_agentkit(
    brief: BriefInput,
    brief_roles: List[str] | None = None,
) -> AgentKit:

    """

    High-level L1 function:



      1) Detect domain + journey (DomainPack).

      2) Build appropriate agents for that domain.

      3) Attach simple policy hints.



    This will be called by:

      - /dda/prepare endpoint

      - /sessions/{id}/preview-dda endpoint



    Args:

        brief: User brief input.



    Returns:

        Complete AgentKit with domain_pack, agents, and policies.

    """

    domain_pack = detect_domain(brief)

    domain_id = _domain_id_from_pack(domain_pack)



    _roles = _normalize_brief_roles(brief_roles if brief_roles is not None else list(brief.roles or []))
    _dda_role_source = "brief" if _roles else "ontology_fallback"
    agents = build_agents(domain_pack, brief_roles=_roles)

    policies = _default_policies_for_domain(domain_id)

    _role_drift: list[str] = []
    if _roles:
        expected = {str(r).strip().lower() for r in _roles if str(r).strip()}
        produced = {str(a.role or "").strip().lower() for a in list(agents or []) if str(a.role or "").strip()}
        _role_drift = sorted(produced - expected)
        if _role_drift:
            emit_trace(
                {
                    "type": "dda.roles.drift_detected",
                    "domain": domain_id,
                    "dda_role_source": _dda_role_source,
                    "expected_roles": list(_roles),
                    "produced_roles": [a.role for a in list(agents or [])],
                    "unexpected_roles": list(_role_drift),
                }
            )



    agent_kit = AgentKit(

        domain_pack=domain_pack,

        agents=agents,

        policies=policies,

        routing_hints={
            "role_source": "brief" if _roles else "ontology",
            "dda_role_source": _dda_role_source,
            "role_drift_detected": bool(_role_drift),
        },

        version=1,

    )



    # Emit trace event for agent kit creation

    emit_trace(

        {

            "type": "dda.agents.built",

            "domain": domain_id,

            "roles": [a.role for a in agents],

            "role_source": "brief" if _roles else "ontology",
            "dda_role_source": _dda_role_source,
            "role_drift_detected": bool(_role_drift),
            "unexpected_roles": list(_role_drift),

            "agent_ids": [a.id for a in agents],

            "policy_count": len(policies),

            "version": 1,

        }

    )



    return agent_kit



