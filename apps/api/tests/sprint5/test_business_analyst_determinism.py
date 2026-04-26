from __future__ import annotations

import json

from maf.agents.business_analyst import generate_stories
from maf.agents.system_analyst import build_context_pack

from tests.sprint4._system_analyst_fixtures import hospital_inputs


def test_sprint5_business_analyst_output_is_deterministic_for_same_input():
    payload = hospital_inputs()
    pack = build_context_pack(**payload)

    stories_run_1 = generate_stories(
        context_pack=pack,
        agent_kit=payload["agent_kit"],
        rag_hit_ids=pack.get("rag_hit_ids") or [],
        rag_hits=payload.get("rag_hits") or [],
    )
    stories_run_2 = generate_stories(
        context_pack=pack,
        agent_kit=payload["agent_kit"],
        rag_hit_ids=pack.get("rag_hit_ids") or [],
        rag_hits=payload.get("rag_hits") or [],
    )

    assert stories_run_1 == stories_run_2

    canon_1 = json.dumps(stories_run_1, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    canon_2 = json.dumps(stories_run_2, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    assert canon_1 == canon_2
