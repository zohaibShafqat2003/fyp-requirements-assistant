from __future__ import annotations

from tests.sprint5e._af_harness import af_quality_breakdown, run_af_output, weak_story_dicts


def test_sprint5e_ba_af_quality_improves():
    payload = run_af_output()
    stories = list(payload.get("stories") or [])
    derived_nfrs = list(payload.get("derived_nfrs") or [])

    before = af_quality_breakdown(weak_story_dicts(), [])
    after = af_quality_breakdown(stories, derived_nfrs)

    assert after["coverage"] >= 1.0
    assert after["evidence_quality"] > 0.0
    assert after["traceability"] >= before["traceability"]
    assert after["coverage"] >= before["coverage"]
    assert after["evidence_quality"] >= before["evidence_quality"]
