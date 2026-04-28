from __future__ import annotations

from maf.agents.business_analyst import generate_stories
from maf.agents.system_analyst import build_context_pack

from tests.sprint4._system_analyst_fixtures import hospital_inputs


def _story_text(story: dict) -> str:
    return " ".join(
        [
            str(story.get("title") or ""),
            str(story.get("story") or ""),
            str(story.get("objective") or ""),
            " ".join(str(x) for x in list(story.get("flow") or [])),
            " ".join(str(x) for x in list(story.get("ac") or [])),
        ]
    ).lower()


def _has_any(story: dict, keywords: tuple[str, ...]) -> bool:
    hay = _story_text(story)
    return any(k in hay for k in keywords)


def test_sprint5c_missing_hospital_flows_are_present():
    payload = hospital_inputs()
    pack = build_context_pack(**payload)
    stories = generate_stories(
        context_pack=pack,
        agent_kit=payload["agent_kit"],
        rag_hit_ids=pack.get("rag_hit_ids") or [],
        rag_hits=payload.get("rag_hits") or [],
    )

    assert stories
    assert any(_has_any(s, ("triage", "priority")) for s in stories)
    assert any(_has_any(s, ("bed allocation", "bed placement", "inpatient placement")) for s in stories)
    assert any(_has_any(s, ("insurance claim", "claim eligibility", "adjudication")) for s in stories)
    assert any(_has_any(s, ("dispensing", "substitution", "pharmacist confirmation")) for s in stories)

