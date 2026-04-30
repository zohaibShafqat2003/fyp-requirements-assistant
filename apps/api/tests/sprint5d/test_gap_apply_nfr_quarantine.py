from __future__ import annotations

from maf.agents.gap_agent import apply_gap_patches
from maf.runner import _ba_select_winner_with_tolerance
from maf.utils.nfr_quarantine import quarantine_nfr_like_stories, merge_dedupe_derived_nfrs


def test_sprint5d_ba_winner_keeps_af_within_tolerance_without_hard_gates():
    winner = _ba_select_winner_with_tolerance(
        native_score=0.972,
        af_score=0.94,
        threshold=0.05,
        hard_gate_errors=[],
    )
    assert winner == "af"


def test_sprint5d_ba_winner_falls_back_when_af_is_below_tolerance():
    winner = _ba_select_winner_with_tolerance(
        native_score=0.97,
        af_score=0.89,
        threshold=0.05,
        hard_gate_errors=[],
    )
    assert winner == "native"


def test_sprint5d_ba_winner_hard_gate_always_blocks_af():
    winner = _ba_select_winner_with_tolerance(
        native_score=0.94,
        af_score=0.94,
        threshold=0.05,
        hard_gate_errors=["nfr_leakage_detected"],
    )
    assert winner == "native"


def test_sprint5d_gap_quarantine_routes_nfr_story_to_derived_nfrs():
    stories = [
        {
            "id": "story_nfr_gap_1",
            "title": "Ensure System Availability During Peak Hours",
            "journey": "availability",
            "persona": "User",
            "story": "As a User, I want the system to meet availability targets, so that uptime remains stable.",
            "objective": "Maintain availability during peak periods.",
            "flow": ["Observe dashboard", "Review alerts"],
            "ac": ["Availability is monitored against target thresholds."],
            "tags": ["nfr", "availability"],
        }
    ]

    clean_stories, routed_nfrs, routed_ids = quarantine_nfr_like_stories(stories)
    derived_nfrs = merge_dedupe_derived_nfrs([], routed_nfrs)

    assert clean_stories == []
    assert len(derived_nfrs) == 1
    assert derived_nfrs[0]["category"] == "availability"
    assert len(routed_ids) == 1
    assert routed_ids == ["story_nfr_gap_1"]


def test_sprint5d_gap_quarantine_keeps_functional_story_in_stories():
    stories = [
        {
            "id": "story_fn_gap_1",
            "title": "Receptionist Registers Walk-In Patient",
            "journey": "patient_onboarding",
            "persona": "Receptionist",
            "story": "As a Receptionist, I want to register walk-in patients, so that intake starts quickly.",
            "objective": "Start intake for walk-in patients.",
            "flow": ["Open intake", "Capture patient details", "Confirm registration"],
            "ac": ["Required registration fields are validated before save."],
            "tags": ["patient_onboarding"],
        }
    ]

    clean_stories, routed_nfrs, routed_ids = quarantine_nfr_like_stories(stories)
    derived_nfrs = merge_dedupe_derived_nfrs([], routed_nfrs)

    assert len(clean_stories) == 1
    assert clean_stories[0]["id"] == "story_fn_gap_1"
    assert derived_nfrs == []
    assert routed_ids == []


def test_sprint5d_gap_quarantine_keeps_real_functional_stories_with_security_text():
    stories = [
        {
            "id": "story_doc_admit",
            "title": "Doctor Approve Admissions",
            "journey": "patient_onboarding",
            "persona": "Doctor",
            "story": "As a Doctor, I want to approve patient admissions, so that inpatient admissions are authorized.",
            "flow": ["Review admission request", "Approve request", "Record decision"],
            "selected_flow_refs": ["admission approval"],
            "tags": ["doctor", "security", "usability"],
            "ac": [
                "Only authorized roles can perform this action and unauthorized attempts return 403.",
                "Action writes actor ID, UTC timestamp, and correlation ID to audit log.",
            ],
        },
        {
            "id": "story_rx_warning",
            "title": "Pharmacist Drug Interaction Warning",
            "journey": "prescription_management",
            "persona": "Pharmacist",
            "story": "As a Pharmacist, I want to review drug interaction warnings, so that unsafe combinations are identified.",
            "flow": ["Open prescription", "Review interactions", "Confirm decision"],
            "selected_flow_refs": ["drug interaction warning"],
            "tags": ["pharmacist", "security"],
            "ac": ["System logs interaction checks with actor ID and UTC timestamp."],
        },
    ]
    clean_stories, routed_nfrs, routed_ids = quarantine_nfr_like_stories(
        stories,
        allowed_journeys={"patient_onboarding", "prescription_management"},
    )
    derived_nfrs = merge_dedupe_derived_nfrs([], routed_nfrs)

    assert len(clean_stories) == 2
    assert derived_nfrs == []
    assert routed_ids == []


def test_sprint5d_gap_agent_nfr_category_prefers_existing_story_patch():
    gap_report = {
        "coverage": {
            "gaps": [
                {
                    "type": "nfr_category",
                    "id": "availability",
                    "severity": "high",
                    "message": "Add availability coverage.",
                }
            ]
        }
    }
    stories = [
        {
            "id": "story_fn_1",
            "title": "Receptionist Registers Walk-In Patient",
            "journey": "patient_onboarding",
            "persona": "Receptionist",
            "story": "As a Receptionist, I want to register walk-in patients so that intake begins quickly.",
            "objective": "Capture intake details",
            "flow": ["Open intake", "Capture fields", "Save registration"],
            "ac": ["Fields are validated before save."],
            "tags": ["patient_onboarding"],
            "links": {},
            "linked_nfr_ids": [],
        }
    ]

    new_stories, _patch = apply_gap_patches(
        gap_report=gap_report,
        quality_report=None,
        stories=stories,
        domain_pack={"domain": "hospital"},
        max_patches=5,
        max_stories=50,
    )

    assert len(new_stories) == 1
    story = new_stories[0]
    assert "nfr" in list(story.get("tags") or [])
    assert "availability" in list(story.get("tags") or [])
    assert ((story.get("links") or {}).get("nfr") or {}).get("category") == "availability"
