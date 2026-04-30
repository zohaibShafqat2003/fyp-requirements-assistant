from __future__ import annotations

from maf.agents.leaddev_readiness import (
    check_leaddev_source_alignment,
    repair_devplan_story_refs,
)


def _should_fail_leaddev_source_gate(
    *,
    strict_leaddev_gates: bool,
    source_check: dict,
    source_alignment_min: float,
) -> bool:
    aligned = bool(source_check.get("story_id_source_aligned"))
    ratio = float(source_check.get("source_alignment_ratio") or 0.0)
    if strict_leaddev_gates:
        return not aligned
    return ratio < source_alignment_min


def test_leaddev_source_refs_are_repaired_before_strict_gate() -> None:
    valid_story_ids = {"story_a", "story_b"}
    dev_plan = {
        "tasks": [{"id": "TASK-API", "story_ids": ["story_a", "story_fake"]}],
        "api_endpoints": [
            {
                "endpoint_id": "GET /x",
                "derived_from_story_ids": ["story_b", "story_missing"],
            }
        ],
        "ui_contracts": [
            {"contract_id": "c1", "derived_from_story_ids": ["story_a", "story_fake_2"]}
        ],
    }

    repaired, summary = repair_devplan_story_refs(dev_plan=dev_plan, valid_story_ids=valid_story_ids)
    assert summary["removed_invalid_story_ref_count"] == 3
    assert repaired["tasks"][0]["story_ids"] == ["story_a"]
    assert repaired["api_endpoints"][0]["derived_from_story_ids"] == ["story_b"]
    assert repaired["ui_contracts"][0]["derived_from_story_ids"] == ["story_a"]


def test_strict_leaddev_gate_fails_when_invalid_refs_remain_after_repair() -> None:
    valid_story_ids = {"story_a"}
    dev_plan = {"tasks": [{"id": "t1", "story_ids": ["story_a", "story_fake"]}]}
    source_check = check_leaddev_source_alignment(dev_plan=dev_plan, valid_story_ids=valid_story_ids)

    assert _should_fail_leaddev_source_gate(
        strict_leaddev_gates=True,
        source_check=source_check,
        source_alignment_min=0.90,
    )


def test_non_strict_leaddev_gate_allows_threshold_pass_with_warning() -> None:
    source_check = {
        "story_id_source_aligned": False,
        "missing_from_input": ["story_fake"],
        "source_alignment_ratio": 0.92,
    }
    assert not _should_fail_leaddev_source_gate(
        strict_leaddev_gates=False,
        source_check=source_check,
        source_alignment_min=0.90,
    )


def test_non_strict_leaddev_gate_fails_below_threshold() -> None:
    source_check = {
        "story_id_source_aligned": False,
        "missing_from_input": ["story_fake"],
        "source_alignment_ratio": 0.50,
    }
    assert _should_fail_leaddev_source_gate(
        strict_leaddev_gates=False,
        source_check=source_check,
        source_alignment_min=0.90,
    )
