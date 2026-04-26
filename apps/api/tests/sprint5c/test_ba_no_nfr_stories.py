from __future__ import annotations

from maf.agents.business_analyst import generate_stories, looks_like_nfr_story
from maf.agents.system_analyst import build_context_pack

from tests.sprint4._system_analyst_fixtures import hospital_inputs


_NFR_JOURNEY_BLOCKLIST = {"availability", "performance", "backup", "recovery"}


def test_sprint5c_no_standalone_nfr_stories_in_storyset():
    payload = hospital_inputs()
    pack = build_context_pack(**payload)
    stories = generate_stories(
        context_pack=pack,
        agent_kit=payload["agent_kit"],
        rag_hit_ids=pack.get("rag_hit_ids") or [],
        rag_hits=payload.get("rag_hits") or [],
    )

    assert stories
    for story in stories:
        journey = str(story.get("journey") or "").strip().lower()
        assert journey not in _NFR_JOURNEY_BLOCKLIST
        assert not looks_like_nfr_story(
            str(story.get("title") or ""),
            str(story.get("journey") or ""),
            list(story.get("tags") or []),
            str(story.get("story") or ""),
        )

