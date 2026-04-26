from __future__ import annotations

from collections import Counter

from maf.agents.business_analyst import generate_stories
from maf.agents.system_analyst import build_context_pack

from tests.sprint4._system_analyst_fixtures import hospital_inputs


def test_sprint5c_rag_evidence_varies_across_story_clusters():
    payload = hospital_inputs()
    pack = build_context_pack(**payload)
    stories = generate_stories(
        context_pack=pack,
        agent_kit=payload["agent_kit"],
        rag_hit_ids=pack.get("rag_hit_ids") or [],
        rag_hits=payload.get("rag_hits") or [],
    )

    assert stories
    rag_bundles = [tuple((story.get("links") or {}).get("rag_hit_ids") or []) for story in stories]
    assert all(bundle for bundle in rag_bundles)

    distinct_bundles = set(rag_bundles)
    assert len(distinct_bundles) >= 6
    assert Counter(rag_bundles).most_common(1)[0][1] <= max(6, len(stories) // 2)

    tx_stories = [s for s in stories if str(s.get("journey") or "") == "transaction_processing"]
    lab_stories = [s for s in stories if str(s.get("journey") or "") == "lab_management"]
    assert tx_stories and lab_stories
    assert any("US-C2-3099" in ((s.get("links") or {}).get("rag_hit_ids") or []) for s in tx_stories)
    assert any("US-C2-3337" in ((s.get("links") or {}).get("rag_hit_ids") or []) for s in lab_stories)

