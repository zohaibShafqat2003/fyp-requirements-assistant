# -*- coding: utf-8 -*-
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from af.agents.gap_agent import _apply_af_gap_actions


def _base_story(story_id: str = "s1") -> dict:
    return {
        "id": story_id,
        "journey": "patient_onboarding",
        "persona": "Receptionist",
        "title": f"Story {story_id}",
        "story": f"As a Receptionist, I want to process {story_id}, so that workflow continues.",
        "flow": ["open form", "fill fields", "submit form"],
        "ac": ["Validation is enforced.", "Audit log is written.", "RBAC is enforced."],
        "tags": ["existing"],
    }


def _assert_reject(actions: list[dict], expected_code: str) -> None:
    patched, meta = _apply_af_gap_actions([_base_story("s1")], actions)
    assert len(patched) == 1
    assert meta["actions_applied"] == meta["applied_action_count"] == 0
    assert meta["actions_rejected"] == meta["rejected_action_count"] >= 1
    assert expected_code in set(meta.get("rejected_reason_codes") or [])


def test_gap_agent_rejects_add_story_missing_persona() -> None:
    _assert_reject(
        [
            {
                "op": "add_story",
                "story": {
                    "id": "s2",
                    "journey": "appointment_management",
                    "title": "No persona",
                    "story": "As a user I want something.",
                    "flow": ["a", "b", "c"],
                    "ac": ["one", "two", "three"],
                    "tags": ["appointment"],
                },
            }
        ],
        "reject_missing_persona",
    )


def test_gap_agent_rejects_add_story_missing_journey() -> None:
    _assert_reject(
        [
            {
                "op": "add_story",
                "story": {
                    "id": "s2",
                    "persona": "Patient",
                    "title": "No journey",
                    "story": "As a patient I want something.",
                    "flow": ["a", "b", "c"],
                    "ac": ["one", "two", "three"],
                    "tags": ["appointment"],
                },
            }
        ],
        "reject_missing_journey",
    )


def test_gap_agent_rejects_add_story_short_flow() -> None:
    _assert_reject(
        [
            {
                "op": "add_story",
                "story": {
                    "id": "s2",
                    "persona": "Patient",
                    "journey": "appointment_management",
                    "title": "Short flow",
                    "story": "As a patient I want something.",
                    "flow": ["a", "b"],
                    "ac": ["one", "two", "three"],
                    "tags": ["appointment"],
                },
            }
        ],
        "reject_short_flow",
    )


def test_gap_agent_rejects_add_story_short_ac() -> None:
    _assert_reject(
        [
            {
                "op": "add_story",
                "story": {
                    "id": "s2",
                    "persona": "Patient",
                    "journey": "appointment_management",
                    "title": "Short ac",
                    "story": "As a patient I want something.",
                    "flow": ["a", "b", "c"],
                    "ac": ["only one"],
                    "tags": ["appointment"],
                },
            }
        ],
        "reject_short_ac",
    )


def test_gap_agent_rejects_nfr_empty_flow_add_story() -> None:
    _assert_reject(
        [
            {
                "op": "add_story",
                "story": {
                    "id": "s2",
                    "persona": "Patient",
                    "journey": "patient_onboarding",
                    "title": "Improve availability",
                    "story": "As a Patient, I want better availability so that service is reliable.",
                    "flow": [],
                    "ac": ["System should be available.", "Track uptime.", "Alert on outage."],
                    "tags": ["nfr", "availability"],
                },
            }
        ],
        "reject_short_flow",
    )


def test_gap_agent_emits_canonical_and_alias_telemetry_keys() -> None:
    patched, meta = _apply_af_gap_actions(
        [_base_story("s1")],
        [
            {"op": "add_tag", "story_id": "s1", "tag": "audit"},
            {"op": "unknown_op"},
        ],
    )
    assert len(patched) == 1
    assert meta["actions_requested"] == meta["requested_action_count"] == 2
    assert meta["actions_applied"] == meta["applied_action_count"] == 1
    assert meta["actions_rejected"] == meta["rejected_action_count"] == 1
    assert meta["rejected_reasons"] == meta["rejected_action_reasons"]
    assert meta["op_counts_requested"] == meta["per_op_requested"]
    assert meta["op_counts_applied"] == meta["per_op_applied"]
    assert meta["op_counts_rejected"] == meta["per_op_rejected"]
    assert "reject_invalid_action" in set(meta.get("rejected_reason_codes") or [])
