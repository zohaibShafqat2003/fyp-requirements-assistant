from __future__ import annotations

from tests.sprint5e._af_harness import run_af_output


def test_sprint5e_ba_af_attaches_evidence_ids():
    payload = run_af_output()
    stories = list(payload.get("stories") or [])

    assert stories
    for story in stories:
        evidence_ids = [str(x).strip() for x in list(story.get("evidence_ids") or []) if str(x).strip()]
        links = dict(story.get("links") or {})
        rag_ids = [str(x).strip() for x in list(links.get("rag_hit_ids") or []) if str(x).strip()]
        assert evidence_ids
        assert rag_ids
