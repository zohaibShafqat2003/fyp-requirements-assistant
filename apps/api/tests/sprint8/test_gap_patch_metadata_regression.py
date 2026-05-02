# -*- coding: utf-8 -*-
from __future__ import annotations

from maf.runner import _evaluate_gap_patch, _story_metadata_score


def test_story_metadata_score_regression_signal() -> None:
    pre_stories = [
        {
            "id": "s1",
            "capability_name": "Appointments",
            "selected_flow_refs": ["reschedule appointment"],
            "evidence_ids": ["US-1"],
            "trace_hints": {
                "api_hints": ["/appointments"],
                "screen_hints": ["Appointments"],
                "entity_hints": ["Appointment"],
            },
        }
    ]
    post_stories = [
        {
            "id": "s1",
            "capability_name": "",
            "selected_flow_refs": [],
            "evidence_ids": [],
            "trace_hints": {},
        }
    ]
    assert _story_metadata_score(post_stories) < _story_metadata_score(pre_stories)


def test_gap_patch_rejects_metadata_regression() -> None:
    pre_stories = [
        {
            "id": "s1",
            "capability_name": "Appointments",
            "selected_flow_refs": ["reschedule appointment"],
            "evidence_ids": ["US-1"],
            "trace_hints": {
                "api_hints": ["/appointments"],
                "screen_hints": ["Appointments"],
                "entity_hints": ["Appointment"],
            },
        }
    ]
    post_stories = [
        {
            "id": "s1",
            "capability_name": "",
            "selected_flow_refs": [],
            "evidence_ids": [],
            "trace_hints": {},
        }
    ]
    result = _evaluate_gap_patch(
        pre_quality={"global_summary": {"official_quality_score": 0.8}},
        post_quality={"global_summary": {"official_quality_score": 0.8}},
        pre_gap_report={"coverage": {"gaps": [{"severity": "medium"}]}},
        post_gap_report={"coverage": {"gaps": [{"severity": "medium"}]}},
        pre_stories=pre_stories,
        post_stories=post_stories,
    )
    assert result["patch_accepted"] is False
    reasons = list(result.get("rejected_reasons") or [])
    assert any(str(r).startswith("metadata_regression:") for r in reasons)
    assert "gap_patch_no_effect" in reasons

