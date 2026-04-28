from __future__ import annotations

from maf.agents.business_analyst import generate_stories
from maf.agents.system_analyst import build_context_pack

from tests.sprint4._system_analyst_fixtures import ecommerce_inputs


_HOSPITAL_PERSONAS = {
    "Patient",
    "Doctor",
    "Nurse",
    "Receptionist",
    "Lab Technician",
    "Pharmacist",
    "Billing Officer",
    "Hospital Admin",
}


def test_sprint5_ecommerce_regression_no_hospital_persona_or_journey_bleed():
    payload = ecommerce_inputs()
    pack = build_context_pack(**payload)

    stories = generate_stories(
        context_pack=pack,
        agent_kit=payload["agent_kit"],
        rag_hit_ids=pack.get("rag_hit_ids") or [],
        rag_hits=payload.get("rag_hits") or [],
    )

    assert stories

    canonical_personas = set(pack.get("key_personas") or [])
    canonical_journeys = set(pack.get("core_journeys") or [])

    personas = {str(s.get("persona") or "") for s in stories}
    journeys = {str(s.get("journey") or "") for s in stories}

    assert personas.issubset(canonical_personas)
    assert journeys.issubset(canonical_journeys)
    assert personas.isdisjoint(_HOSPITAL_PERSONAS)

    all_text = " ".join(
        f"{s.get('title', '')} {s.get('story', '')} {s.get('objective', '')}" for s in stories
    ).lower()
    assert "hospital" not in all_text
