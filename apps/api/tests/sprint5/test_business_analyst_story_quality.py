from __future__ import annotations

from maf.agents.business_analyst import generate_stories
from maf.agents.system_analyst import build_context_pack

from tests.sprint4._system_analyst_fixtures import hospital_inputs


_VAGUE_OBJECTIVE_PHRASES = {
    "improve efficiency",
    "help users",
    "support operations",
    "work as expected",
}


def _word_count(text: str) -> int:
    return len([t for t in str(text or "").strip().split() if t])


def test_sprint5_step8_step10_story_title_objective_flow_quality_contract():
    payload = hospital_inputs()
    pack = build_context_pack(**payload)

    stories = generate_stories(
        context_pack=pack,
        agent_kit=payload["agent_kit"],
        rag_hit_ids=pack.get("rag_hit_ids") or [],
    )

    canonical_personas = list(pack.get("key_personas") or [])
    assert canonical_personas

    for story in stories:
        title = str(story.get("title") or "").strip()
        persona = str(story.get("persona") or "").strip()
        narrative = str(story.get("story") or "").strip()
        objective = str(story.get("objective") or "").strip()
        flow = list(story.get("flow") or [])

        assert persona in canonical_personas
        assert any(title.startswith(f"{p} ") for p in canonical_personas)
        assert _word_count(title) >= 3

        assert narrative.startswith(f"As a {persona}, I want ")
        assert " so that " in narrative

        low_objective = objective.lower()
        assert _word_count(objective) >= 8
        assert not any(phrase in low_objective for phrase in _VAGUE_OBJECTIVE_PHRASES)

        assert len(flow) >= 3
        assert all(_word_count(step) >= 3 for step in flow)
