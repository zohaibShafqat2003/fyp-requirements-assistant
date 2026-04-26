from __future__ import annotations

from maf.agents.business_analyst import generate_stories
from maf.agents.system_analyst import build_context_pack

from tests.sprint4._system_analyst_fixtures import hospital_inputs


def test_sprint5_stories_have_leaddev_ready_api_and_entity_signals():
    payload = hospital_inputs()
    pack = build_context_pack(**payload)

    stories = generate_stories(
        context_pack=pack,
        agent_kit=payload["agent_kit"],
        rag_hit_ids=pack.get("rag_hit_ids") or [],
        rag_hits=payload.get("rag_hits") or [],
    )

    api_hints = set()

    for story in stories:
        entities = list(story.get("entities") or [])
        assert len(entities) >= 2

        primary_action = str(story.get("primary_action") or "").strip()
        assert primary_action

        hints = dict(story.get("trace_hints") or {})
        apis = list(hints.get("api_hints") or [])
        assert apis
        for api in apis:
            api_s = str(api or "")
            assert api_s.startswith("/")
            api_hints.add(api_s)

    assert len(api_hints) >= 6
