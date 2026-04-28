from __future__ import annotations

from collections import defaultdict

from maf.agents.business_analyst import generate_stories
from maf.agents.system_analyst import build_context_pack

from tests.sprint4._system_analyst_fixtures import hospital_inputs


_NFR_KEYWORDS = {
    "system availability",
    "availability monitoring",
    "high availability",
    "backup and recovery",
    "data backup",
    "disaster recovery",
    "performance monitoring",
    "scalability",
    "uptime",
}


def _hospital_stories():
    payload = hospital_inputs()
    pack = build_context_pack(**payload)
    stories = generate_stories(
        context_pack=pack,
        agent_kit=payload["agent_kit"],
        rag_hit_ids=pack.get("rag_hit_ids") or [],
        rag_hits=payload.get("rag_hits") or [],
    )
    return pack, stories


def test_sprint5b_step1_no_nfr_only_story_leakage_in_title_or_story():
    _, stories = _hospital_stories()
    assert stories

    for story in stories:
        low = f"{story.get('title', '')} {story.get('story', '')}".lower()
        assert not any(k in low for k in _NFR_KEYWORDS)


def test_sprint5b_step2_story_grammar_contract_is_enforced():
    _, stories = _hospital_stories()
    assert stories

    for story in stories:
        persona = str(story.get("persona") or "").strip()
        text = str(story.get("story") or "").strip()
        assert text.startswith(f"As a {persona}, I want to ")
        assert " so that " in text


def test_sprint5b_step3_acceptance_criteria_are_diverse_across_journeys():
    _, stories = _hospital_stories()
    assert stories

    by_journey: dict[str, set[str]] = defaultdict(set)
    all_lines: set[str] = set()

    for story in stories:
        journey = str(story.get("journey") or "").strip()
        for line in list(story.get("ac") or []):
            norm = str(line or "").strip().lower()
            if not norm:
                continue
            by_journey[journey].add(norm)
            all_lines.add(norm)

    journeys = {str(s.get("journey") or "").strip() for s in stories}
    assert journeys
    assert len(all_lines) >= (len(journeys) * 2)
    assert all(len(by_journey[j]) >= 3 for j in journeys)


def test_sprint5b_step6_journey_coverage_is_balanced():
    pack, stories = _hospital_stories()
    used_journeys = {str(s.get("journey") or "").strip() for s in stories}
    expected_journeys = set(pack.get("core_journeys") or [])
    assert expected_journeys.issubset(used_journeys)


def test_sprint5b_step7_persona_governance_uses_allowed_roles_only():
    pack, stories = _hospital_stories()
    allowed_roles = set(pack.get("key_personas") or [])
    assert allowed_roles

    for story in stories:
        persona = str(story.get("persona") or "").strip()
        assert persona in allowed_roles
