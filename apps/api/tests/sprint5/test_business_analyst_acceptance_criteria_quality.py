from __future__ import annotations

from maf.agents.business_analyst import generate_stories
from maf.agents.system_analyst import build_context_pack

from tests.sprint4._system_analyst_fixtures import hospital_inputs


_MEASURABLE_KEYWORDS = {
    "validated",
    "blocked",
    "rejected",
    "timestamp",
    "audit log",
    "role",
    "rbac",
    "status",
    "error",
    "within",
    "p95",
    "p99",
    "seconds",
    "403",
    "encrypted",
    "hash",
}


_GENERIC_AC_FRAGMENTS = {
    "works as expected",
    "data is displayed",
    "information is shown",
    "is shown correctly",
}


def _word_count(text: str) -> int:
    return len([t for t in str(text or "").strip().split() if t])


def _has_measurable_signal(text: str) -> bool:
    low = str(text or "").strip().lower()
    return any(k in low for k in _MEASURABLE_KEYWORDS)


def test_sprint5_step11_acceptance_criteria_are_measurable_and_bounded():
    payload = hospital_inputs()
    pack = build_context_pack(**payload)

    stories = generate_stories(
        context_pack=pack,
        agent_kit=payload["agent_kit"],
        rag_hit_ids=pack.get("rag_hit_ids") or [],
    )

    for story in stories:
        ac_list = list(story.get("ac") or [])
        assert len(ac_list) >= 3

        for line in ac_list:
            low = str(line or "").strip().lower()
            assert _word_count(low) >= 8
            assert _has_measurable_signal(low)
            assert not any(fragment in low for fragment in _GENERIC_AC_FRAGMENTS)
