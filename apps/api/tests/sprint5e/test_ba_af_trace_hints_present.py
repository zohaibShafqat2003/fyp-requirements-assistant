from __future__ import annotations

from tests.sprint5e._af_harness import run_af_output


def test_sprint5e_ba_af_trace_hints_present():
    payload = run_af_output()
    stories = list(payload.get("stories") or [])

    assert stories
    for story in stories:
        hints = dict(story.get("trace_hints") or {})
        assert list(hints.get("api_hints") or [])
        assert list(hints.get("entity_hints") or [])
        assert list(hints.get("screen_hints") or [])
