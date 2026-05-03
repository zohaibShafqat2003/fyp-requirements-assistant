# -*- coding: utf-8 -*-
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from maf.runner import (
    _add_multipurpose_governance_stories,
    _build_ba_multipurpose_pairings,
    _effective_ba_story_budget,
    _repair_selected_flow_refs_and_metadata,
)
from maf.state.contracts import RunState


def _make_state(**overrides) -> RunState:
    base = dict(
        run_id="r1",
        session_id="s1",
        brief={"title": "x"},
        depth="detailed",
        max_stories=None,
    )
    base.update(overrides)
    return RunState(**base)


def test_effective_ba_story_budget_detailed_minimum_when_max_missing():
    state = _make_state(depth="detailed", max_stories=None)
    budget = _effective_ba_story_budget(
        state=state,
        stories=[{"id": "s1"}],
        ba_target=3,
    )
    assert budget == 12


def test_effective_ba_story_budget_prefers_explicit_max_stories():
    state = _make_state(depth="detailed", max_stories=30)
    budget = _effective_ba_story_budget(
        state=state,
        stories=[{"id": "s1"}, {"id": "s2"}],
        ba_target=12,
    )
    assert budget == 30


def test_multipurpose_pairings_assign_flows_to_missing_personas():
    pairings = _build_ba_multipurpose_pairings(
        missing_personas=["Radiologist", "Welfare Officer"],
        missing_flows=["dicom_image_viewing", "sehat_sahulat_claim_submission"],
        domain_id="hospital",
    )
    assert len(pairings) == 2
    all_flows = {flow for pair in pairings for flow in list(pair.get("flows") or [])}
    assert "dicom_image_viewing" in all_flows
    assert "sehat_sahulat_claim_submission" in all_flows


def test_add_multipurpose_governance_stories_respects_cap_and_covers_flow():
    stories = [
        {
            "id": "s_existing",
            "persona": "Doctor",
            "title": "Doctor reviews records",
            "journey": "care_management",
            "story": "As a Doctor, I want to review records so that care is safe.",
            "flow": ["Doctor opens chart", "Doctor reviews history", "Doctor saves note"],
            "ac": ["Audit logs exist", "Only authorized users can view", "Validation errors shown"],
            "selected_flow_refs": ["patient_record_review"],
            "tags": ["doctor"],
        }
    ]
    capabilities = [
        {
            "label": "DICOM Viewer",
            "module_id": "dicom_viewer",
            "selected_flows": [],
            "custom_flows": ["dicom_image_viewing"],
            "entities": ["DICOMStudy", "RadiologyImage"],
        },
        {
            "label": "Sehat Claims",
            "module_id": "sehat_claim",
            "selected_flows": [],
            "custom_flows": ["sehat_sahulat_claim_submission"],
            "entities": ["SehatCardClaim"],
        },
    ]

    repaired, summary = _add_multipurpose_governance_stories(
        stories=stories,
        missing_personas=["Radiologist", "Welfare Officer"],
        missing_flows=["dicom_image_viewing", "sehat_sahulat_claim_submission"],
        repair_story_cap=3,
        domain_id="hospital",
        allowed_roles=["Doctor", "Radiologist", "Welfare Officer"],
        capabilities=capabilities,
    )

    assert len(repaired) == 3
    assert int(summary.get("added_count") or 0) == 2
    for item in list(summary.get("added") or []):
        assert list(item.get("flow_bundle") or [])


def test_repair_selected_flow_refs_patches_existing_stories_before_additions():
    stories = [
        {
            "id": "s1",
            "persona": "Radiologist",
            "title": "Radiologist reviews dicom",
            "story": "As a Radiologist, I want to review dicom images so that diagnosis is faster.",
            "objective": "Read studies and annotate findings",
            "selected_flow_refs": [],
            "entities": [],
            "capability_name": "",
            "flow": ["Open viewer", "Inspect images", "Save report"],
            "ac": ["Study loads", "Report can be saved", "Audit logs kept"],
            "tags": ["radiology"],
        }
    ]
    capabilities = [
        {
            "label": "DICOM Viewer",
            "module_id": "dicom_viewer",
            "selected_flows": [],
            "custom_flows": ["dicom_image_viewing"],
            "entities": ["DICOMStudy", "RadiologyImage"],
        }
    ]

    repaired, summary = _repair_selected_flow_refs_and_metadata(
        stories=stories,
        capabilities=capabilities,
        required_flows=["dicom_image_viewing"],
    )

    assert int(summary.get("flows_added_count") or 0) >= 1
    assert repaired[0]["selected_flow_refs"]
    assert repaired[0].get("capability_name")
