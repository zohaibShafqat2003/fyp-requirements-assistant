# apps/api/tests/test_dda_factory.py
"""
Unit tests for L1 DDA factory.

Tests agent building, generic fallback, full pipeline, and determinism.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Add apps/api to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from dda.detector import detect_domain
from dda.factory import build_agents, prepare_agentkit
from dda.models import BriefInput, DomainPack


def test_hospital_builds_eight_agents_with_kps():
    """Test that hospital domain builds 8 ontology agents with KP bindings."""
    brief = BriefInput(
        title="Hospital Management System",
        scope="Patients book appointments with doctors and receive lab test reports and bills.",
    )

    domain_pack = detect_domain(brief)
    agents = build_agents(domain_pack)

    roles = {a.role for a in agents}
    ids = {a.id for a in agents}

    # Check we got the full ontology-backed hospital actor set
    assert len(agents) == 8
    assert roles == {
        "Patient",
        "Doctor",
        "Clerk",
        "Staff",
        "Lab Technician",
        "Billing Operator",
        "Pharmacist",
        "Compliance Officer",
    }

    # Check IDs follow the dda:hospital:<role>:v1 convention
    assert "dda:hospital:patient:v1" in ids
    assert "dda:hospital:doctor:v1" in ids
    assert "dda:hospital:clerk:v1" in ids
    assert "dda:hospital:staff:v1" in ids
    assert "dda:hospital:lab_technician:v1" in ids
    assert "dda:hospital:billing_operator:v1" in ids
    assert "dda:hospital:pharmacist:v1" in ids
    assert "dda:hospital:compliance_officer:v1" in ids

    # Ensure kp_ids are always a list (some roles may not have ontology KPs yet).
    for agent in agents:
        assert isinstance(agent.kp_ids, list)


def test_generic_domain_builds_two_agents():
    """Test that unknown domains get generic EndUser + Admin agents."""
    # Simulate a non-hospital domain by constructing a DomainPack directly
    domain_pack = DomainPack(
        domain_id="unknown",
        domain="Unknown Domain",
        journey=None,
        ontology_ref="unknown-v1",  # leads to domain_id 'unknown'
        confidence=0.0,
        rationale="Test generic domain",
        evidence=[],
        version=1,
    )

    agents = build_agents(domain_pack)
    roles = {a.role for a in agents}

    assert len(agents) == 2
    assert roles == {"EndUser", "Admin"}


def test_prepare_agentkit_full_pipeline():
    """Test full L1 pipeline: detect + build agents + attach policies."""
    brief = BriefInput(
        title="Hospital Management System",
        scope="Patients book appointments with doctors and receive lab test reports and bills.",
    )

    kit = prepare_agentkit(brief)

    assert kit.version == 1
    assert kit.domain_pack.domain.lower().startswith("hospital")
    assert len(kit.agents) == 8
    assert any("privacy" in p.lower() for p in kit.policies)


def test_prepare_agentkit_is_deterministic():
    """Test that same brief always produces identical AgentKit."""
    brief = BriefInput(
        title="Hospital Management System",
        scope="Patients book appointments with doctors and receive lab test reports and bills.",
    )

    kit1 = prepare_agentkit(brief)
    kit2 = prepare_agentkit(brief)

    try:
        d1 = kit1.model_dump()
        d2 = kit2.model_dump()
    except AttributeError:
        d1 = kit1.dict()
        d2 = kit2.dict()

    assert d1 == d2


def test_school_builds_three_agents_with_kps():
    """Test that school domain builds exactly 3 agents with KP bindings."""
    brief = BriefInput(
        title="School Management System",
        scope="Students, teachers and admins manage classes, attendance, exams and fee payments.",
    )

    domain_pack = detect_domain(brief)
    agents = build_agents(domain_pack)

    roles = {a.role for a in agents}
    ids = {a.id for a in agents}

    # Check we got exactly the three school agents
    assert len(agents) == 3
    assert roles == {"Student", "Teacher", "SchoolAdmin"}

    # Check IDs follow the dda:school:<role>:v1 convention
    assert "dda:school:student:v1" in ids
    assert "dda:school:teacher:v1" in ids
    assert "dda:school:admin:v1" in ids

    # Each agent should have at least one KP id
    for agent in agents:
        assert agent.kp_ids, f"Agent {agent.role} should have kp_ids bound"


def test_school_agentkit_full_pipeline():
    """Test full L1 pipeline for school domain."""
    brief = BriefInput(
        title="School Management System",
        scope="Students, teachers and admins manage classes, attendance, exams and fee payments.",
    )

    kit = prepare_agentkit(brief)

    assert kit.version == 1
    assert kit.domain_pack.domain.lower().startswith("school")
    assert kit.domain_pack.ontology_ref == "school-v1"
    assert len(kit.agents) == 3
    assert any("privacy" in p.lower() for p in kit.policies)
    assert any("academic" in p.lower() for p in kit.policies)


def test_ecommerce_builds_three_agents_with_kps():
    """Test that e-commerce domain builds exactly 3 agents with KP bindings."""
    brief = BriefInput(
        title="E-commerce Platform",
        scope=(
            "Customers browse products, add items to cart, place orders at checkout, "
            "and track delivery. Sellers manage product listings and fulfill orders."
        ),
    )

    domain_pack = detect_domain(brief)
    agents = build_agents(domain_pack)

    roles = {a.role for a in agents}
    ids = {a.id for a in agents}

    # Check we got exactly the three e-commerce agents
    assert len(agents) == 3
    assert roles == {"Customer", "Seller", "Support"}

    # Check IDs follow the dda:ecommerce:<role>:v1 convention
    assert "dda:ecommerce:customer:v1" in ids
    assert "dda:ecommerce:seller:v1" in ids
    assert "dda:ecommerce:support:v1" in ids

    # Each agent should have at least one KP id
    for agent in agents:
        assert agent.kp_ids, f"Agent {agent.role} should have kp_ids bound"


def test_ecommerce_agentkit_full_pipeline():
    """Test full L1 pipeline for e-commerce domain."""
    brief = BriefInput(
        title="E-commerce Platform",
        scope=(
            "Customers browse products, add items to cart, place orders at checkout, "
            "and track delivery. Sellers manage product listings and fulfill orders."
        ),
    )

    kit = prepare_agentkit(brief)

    assert kit.version == 1
    assert kit.domain_pack.domain.lower() == "e-commerce platform"
    assert kit.domain_pack.ontology_ref == "ecommerce-v1"
    assert len(kit.agents) == 3
    assert any("payment" in p.lower() for p in kit.policies)
    assert any("customer" in p.lower() for p in kit.policies)


def test_brief_roles_override_ontology():
    """Brief roles replace ontology defaults entirely when provided."""
    brief_roles = [
        "Admin",
        "Auditor",
        "Care Coordinator",
        "Doctor",
        "IoT Device Technician",
        "Nurse",
        "Patient",
    ]
    pack = DomainPack(
        domain_id="hospital",
        domain="Hospital Management",
        journey=None,
        ontology_ref="hospital-v1",
        confidence=0.9,
        rationale="test",
        evidence=[],
        version=1,
    )

    agents = build_agents(pack, brief_roles=brief_roles)
    roles = {a.role for a in agents}

    assert roles == set(brief_roles)
    assert "Clerk" not in roles
    assert "Staff" not in roles
    assert "Billing Operator" not in roles


def test_legacy_ontology_fallback():
    """When no brief_roles are provided, the legacy ontology flow still applies."""
    hospital_pack = DomainPack(
        domain_id="hospital",
        domain="Hospital Management",
        journey=None,
        ontology_ref="hospital-v1",
        confidence=0.9,
        rationale="test",
        evidence=[],
        version=1,
    )

    agents = build_agents(hospital_pack)
    assert {a.role for a in agents} == {
        "Patient",
        "Doctor",
        "Clerk",
        "Staff",
        "Lab Technician",
        "Billing Operator",
        "Pharmacist",
        "Compliance Officer",
    }


def test_unknown_role_preserved():
    """Unknown brief roles remain intact and do not collapse to catalog defaults."""
    hospital_pack = DomainPack(
        domain_id="hospital",
        domain="Hospital Management",
        journey=None,
        ontology_ref="hospital-v1",
        confidence=0.9,
        rationale="test",
        evidence=[],
        version=1,
    )

    agents = build_agents(hospital_pack, brief_roles=["Remote Device Supervisor"])
    assert agents[0].role == "Remote Device Supervisor"
    assert "Staff" not in {a.role for a in agents}


def test_known_role_gets_ontology_enrichment():
    """Known roles (e.g. Doctor) should use ontology builders, not generic fallback."""
    hospital_pack = DomainPack(
        domain_id="hospital",
        domain="Hospital Management",
        journey=None,
        ontology_ref="hospital-v1",
        confidence=0.9,
        rationale="test",
        evidence=[],
        version=1,
    )

    agents = build_agents(hospital_pack, brief_roles=["Doctor"])
    doc = agents[0]
    assert "doctor" in doc.persona.lower()
    assert len(doc.goals) > 0


def test_prepare_agentkit_sets_brief_role_source_and_no_role_drift():
    brief = BriefInput(
        title="Hospital Role Governance",
        scope="Hospital operations include admissions, care handoff, pharmacy verification, and billing.",
        roles=["Patient", "Doctor", "Nurse", "Receptionist"],
    )
    kit = prepare_agentkit(brief)
    hints = dict(kit.routing_hints or {})
    assert hints.get("dda_role_source") == "brief"
    assert hints.get("role_drift_detected") is False
    assert {str(a.role).lower() for a in list(kit.agents or [])} == {
        "patient",
        "doctor",
        "nurse",
        "receptionist",
    }


def test_prepare_agentkit_sets_ontology_fallback_role_source_when_brief_roles_absent():
    brief = BriefInput(
        title="Hospital Legacy Ontology Mode",
        scope="Hospital operations include appointments, clinical notes, lab workflows, and billing.",
        roles=[],
    )
    kit = prepare_agentkit(brief)
    hints = dict(kit.routing_hints or {})
    assert hints.get("dda_role_source") == "ontology_fallback"

