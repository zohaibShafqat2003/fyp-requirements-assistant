# -*- coding: utf-8 -*-
from __future__ import annotations

import copy

from af.agents.gap_agent import _apply_af_gap_actions


def _make_stories(*ids: str) -> list[dict]:
    return [
        {
            "id": sid,
            "journey": "patient_onboarding",
            "persona": "Receptionist",
            "title": f"Story {sid}",
            "story": f"As a Receptionist, I want to process {sid}, so that workflow continues.",
            "flow": ["open form", "fill fields", "submit form"],
            "ac": ["Validation is enforced.", "Audit log is written.", "RBAC is enforced."],
            "tags": ["existing"],
        }
        for sid in ids
    ]


def test_add_story_appends_when_guardrails_pass() -> None:
    stories = _make_stories("s1")
    actions = [
        {
            "op": "add_story",
            "story": {
                "id": "s2",
                "journey": "appointment_management",
                "persona": "Patient",
                "title": "Patient schedules follow-up",
                "story": "As a Patient, I want to schedule follow-up, so that care continues.",
                "flow": ["open scheduler", "choose slot", "confirm booking"],
                "ac": ["Slot availability is validated.", "Booking is persisted.", "Confirmation includes timestamp."],
                "tags": ["appointment"],
            },
        }
    ]
    patched, meta = _apply_af_gap_actions(stories, actions)
    assert len(patched) == 2
    assert meta["actions_applied"] == meta["applied_action_count"] == 1
    assert meta["actions_rejected"] == meta["rejected_action_count"] == 0
    assert meta["applied_action_count"] == 1
    assert meta["rejected_action_count"] == 0


def test_add_story_rejected_when_flow_too_short() -> None:
    stories = _make_stories("s1")
    actions = [
        {
            "op": "add_story",
            "story": {
                "id": "s2",
                "journey": "appointment_management",
                "persona": "Patient",
                "title": "Short flow story",
                "story": "As a Patient, I want booking, so that I can visit.",
                "flow": ["open scheduler", "confirm"],
                "ac": ["AC1", "AC2", "AC3"],
                "tags": ["appointment"],
            },
        }
    ]
    patched, meta = _apply_af_gap_actions(stories, actions)
    assert len(patched) == 1
    assert meta["actions_applied"] == meta["applied_action_count"] == 0
    assert meta["actions_rejected"] == meta["rejected_action_count"] == 1
    assert "reject_short_flow" in set(meta.get("rejected_reason_codes") or [])
    assert meta["applied_action_count"] == 0
    assert meta["rejected_action_count"] == 1


def test_add_acceptance_criterion_appends_to_story() -> None:
    stories = _make_stories("s1")
    actions = [
        {
            "op": "add_acceptance_criterion",
            "story_id": "s1",
            "acceptance_criterion": "System rejects duplicate patient records with conflict details.",
        }
    ]
    patched, _ = _apply_af_gap_actions(stories, actions)
    target = next(s for s in patched if s["title"] == "Story s1")
    assert any("duplicate patient records" in ac for ac in target.get("ac", []))


def test_add_derived_nfr_and_control_attach_to_story() -> None:
    stories = _make_stories("s1")
    actions = [
        {"op": "add_derived_nfr", "story_id": "s1", "nfr_id": "NFR-PERF-001"},
        {"op": "add_nfr_control", "story_id": "s1", "control": "P95 latency <= 2s for booking endpoint."},
    ]
    patched, meta = _apply_af_gap_actions(stories, actions)
    target = next(s for s in patched if s["title"] == "Story s1")
    assert "NFR-PERF-001" in list(target.get("linked_nfr_ids") or [])
    assert "nfr" in list(target.get("tags") or [])
    assert meta["op_counts_applied"].get("add_derived_nfr") == 1
    assert meta["op_counts_applied"].get("add_nfr_control") == 1
    assert meta["per_op_applied"].get("add_derived_nfr") == 1
    assert meta["per_op_applied"].get("add_nfr_control") == 1


def test_dedupe_merge_drops_drop_id() -> None:
    stories = _make_stories("s1", "s2")
    actions = [{"op": "dedupe_merge", "keep_id": "s1", "drop_id": "s2"}]
    patched, meta = _apply_af_gap_actions(stories, actions)
    titles = {str(s.get("title") or "") for s in patched}
    assert "Story s1" in titles and "Story s2" not in titles
    assert meta["op_counts_applied"].get("dedupe_merge") == 1
    assert meta["per_op_applied"].get("dedupe_merge") == 1


def test_invalid_action_is_rejected_with_reason() -> None:
    stories = _make_stories("s1")
    actions = [{"op": "unknown_op"}]
    patched, meta = _apply_af_gap_actions(stories, actions)
    assert len(patched) == 1
    assert meta["invalid_action_count"] == 1
    assert meta["actions_rejected"] == 1
    assert meta["rejected_action_count"] == 1
    assert meta["rejected_action_reasons"]
    assert "reject_invalid_action" in set(meta.get("rejected_reason_codes") or [])


def test_originals_not_mutated() -> None:
    stories = _make_stories("s1")
    original = copy.deepcopy(stories)
    _ = _apply_af_gap_actions(
        stories,
        [{"op": "add_tag", "story_id": "s1", "tag": "audit"}],
    )
    assert stories == original
