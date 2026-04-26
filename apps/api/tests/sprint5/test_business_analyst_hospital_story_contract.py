from __future__ import annotations

from maf.agents.business_analyst import generate_stories
from maf.agents.system_analyst import build_context_pack

from tests.sprint4._system_analyst_fixtures import hospital_inputs


def test_sprint5_story_contract_fields_are_present_and_typed():
    payload = hospital_inputs()
    pack = build_context_pack(**payload)

    stories = generate_stories(
        context_pack=pack,
        agent_kit=payload["agent_kit"],
        rag_hit_ids=pack.get("rag_hit_ids") or [],
        rag_hits=payload.get("rag_hits") or [],
    )

    assert stories

    required = {
        "id",
        "journey",
        "persona",
        "title",
        "story",
        "objective",
        "flow",
        "ac",
        "tags",
        "links",
        "linked_nfr_ids",
    }

    for story in stories:
        assert required.issubset(story)
        assert isinstance(story["id"], str) and story["id"]
        assert isinstance(story["journey"], str) and story["journey"]
        assert isinstance(story["persona"], str) and story["persona"]
        assert isinstance(story["title"], str) and story["title"]
        assert isinstance(story["story"], str) and story["story"].startswith("As a ")
        assert isinstance(story["objective"], str) and story["objective"]
        assert isinstance(story["flow"], list) and len(story["flow"]) >= 3
        assert isinstance(story["ac"], list) and len(story["ac"]) >= 3
        assert isinstance(story["tags"], list) and story["tags"]
        assert isinstance(story["links"], dict)
        assert isinstance(story["linked_nfr_ids"], list)
