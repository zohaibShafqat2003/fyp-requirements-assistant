# -*- coding: utf-8 -*-
from __future__ import annotations

from af.agents.gap_agent import _apply_af_gap_actions, _build_patch_summary


def _base_story() -> dict:
    return {
        "id": "story_base_1",
        "journey": "appointment_management",
        "persona": "Patient",
        "title": "Patient schedules appointment",
        "story": "As a Patient, I want to schedule appointment so that I can see my doctor.",
        "flow": ["Open scheduler", "Select slot", "Confirm booking"],
        "ac": [
            "System validates slot availability before confirmation.",
            "Booking persists with UTC timestamp and correlation id.",
            "Unauthorized access returns 403 with error code.",
        ],
        "tags": ["appointment"],
    }


def test_gap_agent_rejects_nfr_add_story_when_repair_targets_exist() -> None:
    stories = [_base_story()]
    actions = [
        {
            "op": "add_story",
            "story": {
                "id": "story_nfr_1",
                "journey": "core",
                "persona": "User",
                "title": "Performance compliance story",
                "story": "As a User, I want better performance so that response time stays low.",
                "objective": "Improve latency and throughput.",
                "flow": ["Open dashboard", "Run report", "Confirm response"],
                "ac": [
                    "Response time remains below 2 seconds at P95.",
                    "System supports peak load without timeout errors.",
                    "Monitoring captures latency SLA violations.",
                ],
                "tags": ["performance", "nfr"],
            },
        }
    ]
    repair_advice = {
        "gap_fix_plan": [
            {
                "gap_type": "nfr_category",
                "gap_id": "performance",
                "recommended_action": "patch_existing_story",
                "target_story_ids": ["story_base_1"],
                "preferred_ops": ["add_tag", "add_acceptance_criterion", "add_derived_nfr"],
            }
        ]
    }

    patched, meta = _apply_af_gap_actions(stories, actions, repair_advice=repair_advice)
    assert len(patched) == 1
    assert int(meta.get("actions_applied") or 0) == 0
    assert int(meta.get("actions_rejected") or 0) == 1
    assert "reject_nfr_add_story_with_targets" in set(meta.get("rejected_reason_codes") or [])


def test_patch_summary_uses_telemetry_not_llm_text() -> None:
    meta = {
        "actions_requested": 5,
        "actions_applied": 4,
        "actions_rejected": 1,
        "op_counts_applied": {"update_story": 4},
        "op_counts_rejected": {"add_story": 1},
    }
    summary = _build_patch_summary(meta)
    assert "applied 4" in summary
    assert "rejected 1" in summary
    assert "Added 1 story" not in summary

