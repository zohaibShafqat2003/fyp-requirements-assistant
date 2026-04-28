from __future__ import annotations

from maf.agents.business_analyst import generate_stories
from maf.agents.system_analyst import build_context_pack

from tests.sprint4._system_analyst_fixtures import hospital_inputs


def test_sprint5_stories_have_uiux_ready_screen_and_flow_signals():
    payload = hospital_inputs()
    pack = build_context_pack(**payload)

    stories = generate_stories(
        context_pack=pack,
        agent_kit=payload["agent_kit"],
        rag_hit_ids=pack.get("rag_hit_ids") or [],
        rag_hits=payload.get("rag_hits") or [],
    )

    screen_hints = set()

    for story in stories:
        flow = list(story.get("flow") or [])
        assert len(flow) >= 3
        assert all(len(str(step or "").split()) >= 3 for step in flow)

        hints = dict(story.get("trace_hints") or {})
        screens = list(hints.get("screen_hints") or [])
        assert screens
        screen_hints.update(str(s) for s in screens if s)

    assert len(screen_hints) >= 6
