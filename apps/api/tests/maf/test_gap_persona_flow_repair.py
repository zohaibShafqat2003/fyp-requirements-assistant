# -*- coding: utf-8 -*-
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from maf.agents.gap_agent import apply_gap_patches
from maf.utils.story_governance import add_missing_persona_story, repair_unexpected_story_personas

ALLOWED = ["Welfare Officer", "Hospital Admin", "Doctor", "Nurse", "Patient"]


# ── story_governance unit tests ───────────────────────────────────────────────

def test_add_missing_persona_story_has_correct_persona():
    story = add_missing_persona_story(
        persona="Welfare Officer",
        domain="hospital",
        journey="welfare_workflow",
        flow="sehat_sahulat_claim_submission",
        allowed_roles=ALLOWED,
    )
    assert story["persona"] == "Welfare Officer"


def test_add_missing_persona_story_has_selected_flow_refs():
    story = add_missing_persona_story(
        persona="Welfare Officer",
        domain="hospital",
        journey="welfare_workflow",
        flow="sehat_sahulat_claim_submission",
        allowed_roles=ALLOWED,
    )
    assert "sehat_sahulat_claim_submission" in story["selected_flow_refs"]


def test_add_missing_persona_story_tags_include_domain():
    story = add_missing_persona_story(
        persona="Doctor",
        domain="hospital",
        journey="consultation",
        flow=None,
        allowed_roles=ALLOWED,
    )
    assert "hospital" in story.get("tags", [])
    assert "persona_coverage" in story.get("tags", [])


def test_add_missing_persona_story_has_3_acs():
    story = add_missing_persona_story(
        persona="Nurse",
        domain="hospital",
        journey="nursing",
        flow="patient_care",
        allowed_roles=ALLOWED,
    )
    assert len(story["ac"]) == 3


def test_add_missing_persona_story_deterministic_id():
    s1 = add_missing_persona_story(
        persona="Doctor",
        domain="hospital",
        journey="opd",
        flow="opd_consultation",
        allowed_roles=ALLOWED,
    )
    s2 = add_missing_persona_story(
        persona="Doctor",
        domain="hospital",
        journey="opd",
        flow="opd_consultation",
        allowed_roles=ALLOWED,
    )
    assert s1["id"] == s2["id"]


def test_repair_unexpected_personas_replaces_billing_officer():
    stories = [
        {"id": "s1", "persona": "Billing Officer", "title": "Billing story",
         "selected_flow_refs": ["billing_invoice"], "journey": "billing"},
    ]
    repaired, report = repair_unexpected_story_personas(
        stories=stories,
        allowed_roles=ALLOWED,
        domain="hospital",
    )
    assert repaired[0]["persona"] != "Billing Officer"
    assert repaired[0]["persona"] in ALLOWED
    assert report["repaired_count"] == 1


def test_repair_unexpected_personas_leaves_valid_personas_untouched():
    stories = [
        {"id": "s1", "persona": "Doctor", "title": "Doctor story",
         "selected_flow_refs": ["opd"], "journey": "opd"},
    ]
    repaired, report = repair_unexpected_story_personas(
        stories=stories,
        allowed_roles=ALLOWED,
        domain="hospital",
    )
    assert repaired[0]["persona"] == "Doctor"
    assert report["repaired_count"] == 0


# ── apply_gap_patches integration tests ──────────────────────────────────────

def _make_gap_report(gaps):
    return {"coverage": {"gaps": gaps}, "dedupe": {"merges": []}}


def _make_domain_pack():
    return {"domain": "hospital"}


def test_apply_gap_patches_missing_persona_adds_story():
    gap_report = _make_gap_report([
        {"type": "missing_persona", "id": "Welfare Officer", "severity": "high",
         "message": "Missing persona", "journey": "welfare_workflow", "flow": "sehat_claim"}
    ])
    stories, patch = apply_gap_patches(
        gap_report=gap_report,
        quality_report=None,
        stories=[],
        domain_pack=_make_domain_pack(),
        max_patches=5,
        max_stories=50,
        allowed_roles=ALLOWED,
    )
    personas = [s.get("persona") for s in stories]
    assert "Welfare Officer" in personas


def test_apply_gap_patches_missing_flow_adds_story_with_flow_refs():
    gap_report = _make_gap_report([
        {"type": "missing_flow", "id": "dicom_image_viewing", "severity": "high",
         "message": "Missing flow", "journey": "radiology"}
    ])
    stories, patch = apply_gap_patches(
        gap_report=gap_report,
        quality_report=None,
        stories=[],
        domain_pack=_make_domain_pack(),
        max_patches=5,
        max_stories=50,
        allowed_roles=ALLOWED,
    )
    flow_refs_all = []
    for s in stories:
        flow_refs_all.extend(s.get("selected_flow_refs") or [])
    assert "dicom_image_viewing" in flow_refs_all


def test_apply_gap_patches_unexpected_persona_repairs_in_place():
    existing = [
        {"id": "s1", "persona": "Billing Officer", "title": "Old story",
         "selected_flow_refs": ["billing"], "journey": "billing"},
    ]
    gap_report = _make_gap_report([
        {"type": "unexpected_persona", "id": "Billing Officer", "severity": "high",
         "message": "Unexpected persona"},
    ])
    stories, patch = apply_gap_patches(
        gap_report=gap_report,
        quality_report=None,
        stories=existing,
        domain_pack=_make_domain_pack(),
        max_patches=5,
        max_stories=50,
        allowed_roles=ALLOWED,
    )
    personas = [s.get("persona") for s in stories]
    assert "Billing Officer" not in personas


def test_apply_gap_patches_gap_synthesis_from_repair_advice():
    gap_report = {
        "coverage": {"gaps": []},
        "dedupe": {"merges": []},
        "repair_advice": {
            "persona_coverage_failed": True,
            "missing_personas": ["Nurse"],
            "flow_coverage_failed": True,
            "missing_flows": ["lab_test_ordering"],
        },
    }
    stories, patch = apply_gap_patches(
        gap_report=gap_report,
        quality_report=None,
        stories=[],
        domain_pack=_make_domain_pack(),
        max_patches=10,
        max_stories=50,
        allowed_roles=ALLOWED,
    )
    personas = [s.get("persona") for s in stories]
    flow_refs_all = []
    for s in stories:
        flow_refs_all.extend(s.get("selected_flow_refs") or [])
    assert "Nurse" in personas
    assert "lab_test_ordering" in flow_refs_all
