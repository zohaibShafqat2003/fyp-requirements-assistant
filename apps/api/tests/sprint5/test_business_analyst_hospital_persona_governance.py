from __future__ import annotations

from collections import Counter

from maf.agents.business_analyst import JOURNEY_PERSONA_MAP, generate_stories
from maf.agents.system_analyst import build_context_pack

from tests.sprint4._system_analyst_fixtures import hospital_inputs


def test_sprint5_step7_personas_are_canonical_and_journey_aligned():
    payload = hospital_inputs()
    pack = build_context_pack(**payload)

    stories = generate_stories(
        context_pack=pack,
        agent_kit=payload["agent_kit"],
        rag_hit_ids=pack.get("rag_hit_ids") or [],
    )

    canonical_personas = set(pack.get("key_personas") or [])
    persona_counts = Counter(str(s.get("persona") or "") for s in stories)

    assert set(persona_counts).issubset(canonical_personas)

    for persona in sorted(canonical_personas):
        assert persona_counts[persona] >= 1

    for story in stories:
        journey = str(story.get("journey") or "")
        persona = str(story.get("persona") or "")
        allowed = [p for p in JOURNEY_PERSONA_MAP.get(journey, []) if p in canonical_personas]
        if allowed:
            assert persona in allowed
