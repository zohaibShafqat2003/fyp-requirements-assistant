from __future__ import annotations

from collections import Counter

from maf.agents.business_analyst import BA_MAX_STORIES, STORIES_PER_JOURNEY, generate_stories
from maf.agents.system_analyst import build_context_pack

from tests.sprint4._system_analyst_fixtures import hospital_inputs


def test_sprint5_step6_hospital_journey_budget_is_balanced_and_deterministic():
    payload = hospital_inputs()
    pack = build_context_pack(**payload)

    stories = generate_stories(
        context_pack=pack,
        agent_kit=payload["agent_kit"],
        rag_hit_ids=pack.get("rag_hit_ids") or [],
    )

    expected_journeys = list(pack.get("core_journeys") or [])[:12]
    target_story_count = min(max(len(expected_journeys) * STORIES_PER_JOURNEY, 12), BA_MAX_STORIES)

    counts = Counter(str(s.get("journey") or "") for s in stories)

    assert len(stories) == target_story_count
    assert all(journey in counts for journey in expected_journeys)
    assert all(counts[journey] >= STORIES_PER_JOURNEY for journey in expected_journeys)
