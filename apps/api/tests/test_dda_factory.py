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


def test_hospital_builds_four_agents_with_kps():
    """Test that hospital domain builds exactly 4 agents with KP bindings."""
    brief = BriefInput(
        title="Hospital Management System",
        scope="Patients book appointments with doctors and receive lab test reports and bills.",
    )

    domain_pack = detect_domain(brief)
    agents = build_agents(domain_pack)

    roles = {a.role for a in agents}
    ids = {a.id for a in agents}

    # Check we got exactly the four hospital agents
    assert len(agents) == 4
    assert roles == {"Patient", "Doctor", "Clerk", "Staff"}

    # Check IDs follow the dda:hospital:<role>:v1 convention
    assert "dda:hospital:patient:v1" in ids
    assert "dda:hospital:doctor:v1" in ids
    assert "dda:hospital:clerk:v1" in ids
    assert "dda:hospital:staff:v1" in ids

    # Each agent should have at least one KP id
    for agent in agents:
        assert agent.kp_ids, f"Agent {agent.role} should have kp_ids bound"


def test_generic_domain_builds_two_agents():
    """Test that unknown domains get generic EndUser + Admin agents."""
    # Simulate a non-hospital domain by constructing a DomainPack directly
    domain_pack = DomainPack(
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
    assert len(kit.agents) == 4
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

