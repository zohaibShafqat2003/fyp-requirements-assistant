from __future__ import annotations

from tests.sprint5e._af_harness import required_journeys, run_af_output


def test_sprint5e_ba_af_covers_all_required_journeys():
    payload = run_af_output()
    stories = list(payload.get("stories") or [])
    journeys = {str(s.get("journey") or "").strip() for s in stories if str(s.get("journey") or "").strip()}

    assert stories
    assert set(required_journeys()).issubset(journeys)
