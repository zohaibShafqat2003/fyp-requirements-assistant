from __future__ import annotations

from maf.agents.business_analyst import generate_stories
from maf.agents.system_analyst import build_context_pack

from tests.sprint4._system_analyst_fixtures import hospital_inputs


def test_sprint5_step12_rag_ids_are_journey_weighted_and_diverse():
    payload = hospital_inputs()
    pack = build_context_pack(**payload)

    stories = generate_stories(
        context_pack=pack,
        agent_kit=payload["agent_kit"],
        rag_hit_ids=pack.get("rag_hit_ids") or [],
        rag_hits=payload.get("rag_hits") or [],
    )

    assert stories

    rag_sets = set()
    for story in stories:
        rag_ids = list((story.get("links") or {}).get("rag_hit_ids") or [])
        # Step 12: each story should carry compact, testable grounding evidence.
        assert 1 <= len(rag_ids) <= 3
        rag_sets.add(tuple(rag_ids))

    # Not all journeys should receive the same evidence bundle.
    assert len(rag_sets) >= 3

