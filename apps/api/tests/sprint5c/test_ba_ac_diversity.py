from __future__ import annotations

from collections import Counter

from maf.agents.business_analyst import generic_pattern_count, generate_stories
from maf.agents.system_analyst import build_context_pack

from tests.sprint4._system_analyst_fixtures import hospital_inputs


def _ac_signature(story: dict) -> tuple[str, ...]:
    lines = [str(x).strip().lower() for x in list(story.get("ac") or []) if str(x).strip()]
    return tuple(sorted(set(lines)))


def test_sprint5c_acceptance_criteria_are_diverse_and_not_over_templated():
    payload = hospital_inputs()
    pack = build_context_pack(**payload)
    stories = generate_stories(
        context_pack=pack,
        agent_kit=payload["agent_kit"],
        rag_hit_ids=pack.get("rag_hit_ids") or [],
        rag_hits=payload.get("rag_hits") or [],
    )

    assert stories
    signatures = [_ac_signature(story) for story in stories]
    signature_counts = Counter(signatures)

    assert len(set(signatures)) >= max(8, len(stories) // 2)
    assert signature_counts.most_common(1)[0][1] <= 3

    for story in stories:
        journey = str(story.get("journey") or "")
        ac_list = list(story.get("ac") or [])
        if journey not in {"audit_and_compliance", "record_management"}:
            assert generic_pattern_count(ac_list) <= 4
