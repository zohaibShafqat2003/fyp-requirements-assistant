from __future__ import annotations

from maf.agents.business_analyst import generate_stories
from maf.agents.system_analyst import build_context_pack

from tests.sprint4._system_analyst_fixtures import hospital_inputs


def test_sprint5c_story_contract_regression():
    payload = hospital_inputs()
    pack = build_context_pack(**payload)
    stories = generate_stories(
        context_pack=pack,
        agent_kit=payload["agent_kit"],
        rag_hit_ids=pack.get("rag_hit_ids") or [],
        rag_hits=payload.get("rag_hits") or [],
    )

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
    allowed_personas = set(pack.get("key_personas") or [])
    allowed_journeys = set(pack.get("core_journeys") or [])

    assert stories
    assert allowed_personas
    assert allowed_journeys

    for story in stories:
        assert required.issubset(story.keys())
        assert str(story.get("journey") or "") in allowed_journeys
        assert str(story.get("persona") or "") in allowed_personas
        text = str(story.get("story") or "")
        assert text.startswith(f"As a {story.get('persona')}, I want to ")
        assert " so that " in text
        assert len(list(story.get("flow") or [])) >= 3
        assert len(list(story.get("ac") or [])) >= 3

