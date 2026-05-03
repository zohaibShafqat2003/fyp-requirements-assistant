# -*- coding: utf-8 -*-
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from maf.runner import ba_flow_coverage_gate, ba_persona_coverage_gate, collect_required_flows


def _make_stories(personas):
    return [
        {
            "id": f"s_{i}",
            "persona": p,
            "title": f"Story {i}",
            "selected_flow_refs": [f"flow_{i}"],
        }
        for i, p in enumerate(personas)
    ]


ALLOWED = ["Doctor", "Nurse", "Pharmacist", "Welfare Officer", "Hospital Admin"]


def test_detailed_mode_fails_when_any_persona_missing():
    stories = _make_stories(["Doctor", "Nurse"])
    ok, report = ba_persona_coverage_gate(
        stories=stories,
        allowed_roles=ALLOWED,
        depth="detailed",
        max_stories=50,
    )
    assert ok is False
    assert report["missing_persona_count"] > 0


def test_detailed_mode_passes_when_all_personas_present():
    stories = _make_stories(ALLOWED)
    ok, report = ba_persona_coverage_gate(
        stories=stories,
        allowed_roles=ALLOWED,
        depth="detailed",
        max_stories=50,
    )
    assert ok is True
    assert report["missing_persona_count"] == 0
    assert report["unexpected_persona_count"] == 0


def test_unexpected_persona_always_fails():
    stories = _make_stories(["Doctor", "Billing Officer"])
    ok, report = ba_persona_coverage_gate(
        stories=stories,
        allowed_roles=ALLOWED,
        depth="detailed",
        max_stories=50,
    )
    assert ok is False
    assert report["unexpected_persona_count"] > 0


def test_non_strict_mode_passes_with_missing():
    stories = _make_stories(["Doctor"])
    ok, report = ba_persona_coverage_gate(
        stories=stories,
        allowed_roles=ALLOWED,
        depth="standard",
        max_stories=50,
    )
    assert ok is True


def test_empty_allowed_roles_returns_pass():
    stories = _make_stories(["Doctor", "Nurse"])
    ok, report = ba_persona_coverage_gate(
        stories=stories,
        allowed_roles=[],
        depth="detailed",
        max_stories=50,
    )
    assert ok is True
    assert report["status"] == "pass"


def test_strict_flag_false_when_budget_below_role_count():
    stories = _make_stories(["Doctor", "Nurse"])
    ok, report = ba_persona_coverage_gate(
        stories=stories,
        allowed_roles=ALLOWED,
        depth="detailed",
        max_stories=3,  # below len(ALLOWED)=5
    )
    assert report["strict"] is False


def test_collect_required_flows_flattens_both_fields():
    caps = [
        {"selected_flows": ["flow_a", "flow_b"], "custom_flows": ["flow_c"]},
        {"selected_flows": [], "custom_flows": ["flow_d", "flow_e"]},
    ]
    flows = collect_required_flows(caps)
    assert set(flows) == {"flow_a", "flow_b", "flow_c", "flow_d", "flow_e"}


def test_collect_required_flows_dedupes():
    caps = [
        {"selected_flows": ["flow_x"], "custom_flows": ["flow_x"]},
    ]
    flows = collect_required_flows(caps)
    assert flows.count("flow_x") == 1


def test_flow_gate_100_percent_in_detailed():
    stories = [
        {"selected_flow_refs": ["flow_a", "flow_b"]},
        {"selected_flow_refs": ["flow_c"]},
    ]
    ok, report = ba_flow_coverage_gate(
        stories=stories,
        required_flows=["flow_a", "flow_b", "flow_c"],
        depth="detailed",
    )
    assert ok is True
    assert report["coverage_ratio"] == 1.0
    assert report["missing_flows"] == []


def test_flow_gate_fails_when_flow_missing_in_detailed():
    stories = [{"selected_flow_refs": ["flow_a"]}]
    ok, report = ba_flow_coverage_gate(
        stories=stories,
        required_flows=["flow_a", "flow_b"],
        depth="detailed",
    )
    assert ok is False
    assert "flow_b" in report["missing_flows"]


def test_flow_gate_80_percent_threshold_in_standard():
    stories = [
        {"selected_flow_refs": ["flow_a"]},
        {"selected_flow_refs": ["flow_b"]},
        {"selected_flow_refs": ["flow_c"]},
        {"selected_flow_refs": ["flow_d"]},
    ]
    ok, report = ba_flow_coverage_gate(
        stories=stories,
        required_flows=["flow_a", "flow_b", "flow_c", "flow_d", "flow_e"],
        depth="standard",
    )
    # 4/5 = 0.80 — exactly at threshold
    assert ok is True


def test_flow_gate_empty_required_flows_returns_pass():
    ok, report = ba_flow_coverage_gate(
        stories=[],
        required_flows=[],
        depth="detailed",
    )
    assert ok is True
