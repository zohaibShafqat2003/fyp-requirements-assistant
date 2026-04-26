from __future__ import annotations

import asyncio
import pytest

from maf.agents.journey_resolver import build_ba_journey_catalog, normalize_af_journeys
from af.agents.business_analyst import (
    _build_capability_journey_map,
    _finalize_af_journey_contract,
    _story_from_capability,
)
from tests.sprint5c.test_ba_af_source_observability import _run_ba_scenario, _stories


def _context_pack(journeys: list[str]) -> dict:
    return {"core_journeys": journeys}


def test_ba_af_repairable_journey_aliases_do_not_fallback():
    stories = [
        {
            "journey": "pharmacy_management",
            "persona": "Pharmacist",
            "capability_name": "Pharmacy and Prescriptions",
            "selected_flow_refs": ["prescription generation", "dispensing workflow"],
        },
        {
            "journey": "administration,_management",
            "persona": "Hospital Admin",
            "capability_name": "Administration, Privacy, and Audit",
            "selected_flow_refs": ["audit logging", "role-based access control"],
        },
    ]
    allowed = {"prescription_management", "audit_and_compliance"}
    catalog = build_ba_journey_catalog(
        _context_pack(sorted(allowed)),
        [
            {"name": "Pharmacy and Prescriptions", "selected_flows": ["prescription generation", "dispensing workflow"]},
            {"name": "Administration, Privacy, and Audit", "selected_flows": ["audit logging", "role-based access control"]},
        ],
    )

    fixed, errors, repairs, debug = normalize_af_journeys(stories, catalog, allowed)

    assert not errors
    assert fixed[0]["journey"] == "prescription_management"
    assert fixed[1]["journey"] == "audit_and_compliance"
    assert len(repairs) == 2
    assert all(d["confidence"] > 0 for d in debug)
    assert debug[0]["raw"] == "pharmacy_management"
    assert debug[0]["chosen"] == "prescription_management"
    assert debug[0]["candidates"]


def test_ba_af_capability_style_journey_aliases_from_logs_repair():
    stories = [
        {"journey": "appointments_management", "persona": "Receptionist", "title": "Receptionist Books Appointment Slot"},
        {"journey": "consultation_management", "persona": "Doctor", "title": "Doctor Records Consultation Notes"},
        {"journey": "diagnostics_management", "persona": "Lab Technician", "title": "Lab Technician Processes Diagnostic Sample"},
        {"journey": "emergency_management", "persona": "Nurse", "title": "Nurse Registers Emergency Admission"},
    ]
    allowed = {
        "appointment_management",
        "clinical_recording",
        "lab_management",
        "patient_onboarding",
    }
    catalog = build_ba_journey_catalog(
        _context_pack(sorted(allowed)),
        [
            {"name": "Appointments and OPD", "selected_flows": ["appointment booking"]},
            {"name": "Consultation and Clinical Workflows", "selected_flows": ["doctor consultation record"]},
            {"name": "Diagnostics and Lab", "selected_flows": ["sample collection tracking"]},
            {"name": "Emergency and Admission", "selected_flows": ["emergency intake", "admission approval"]},
        ],
    )

    fixed, errors, repairs, _debug = normalize_af_journeys(stories, catalog, allowed)

    assert not errors
    assert [s["journey"] for s in fixed] == [
        "appointment_management",
        "clinical_recording",
        "lab_management",
        "patient_onboarding",
    ]
    assert len(repairs) == 4


def test_ba_af_patient_management_ambiguous_does_not_blindly_resolve():
    stories = [{"journey": "patient_management", "persona": "Patient"}]
    allowed = {"patient_onboarding", "record_management"}
    catalog = build_ba_journey_catalog(
        _context_pack(sorted(allowed)),
        [
            {"name": "Patient Registration", "selected_flows": ["demographic update"]},
            {"name": "Patient Records", "selected_flows": ["patient record update"]},
        ],
    )

    fixed, errors, repairs, debug = normalize_af_journeys(stories, catalog, allowed)

    assert not fixed
    assert errors
    assert not repairs
    assert debug[0]["reason"].startswith("low_confidence_or_tie")


def test_ba_af_unknown_journey_still_fails():
    stories = [{"journey": "random_unknown_workflow"}]
    allowed = {"appointment_management"}
    catalog = build_ba_journey_catalog(_context_pack(sorted(allowed)), [])

    fixed, errors, repairs, _debug = normalize_af_journeys(stories, catalog, allowed)

    assert errors
    assert not fixed
    assert not repairs


def test_ba_af_capability_fallback_story_uses_canonical_journey():
    capabilities = [
        {
            "name": "Pharmacy and Prescriptions",
            "selected_flows": ["prescription generation", "dispensing workflow"],
        }
    ]
    catalog = build_ba_journey_catalog(
        _context_pack(["prescription_management"]),
        capabilities,
    )
    cap_map = _build_capability_journey_map(capabilities, catalog)
    cap_info = next(iter(cap_map.values()))

    story = _story_from_capability(cap_info, ["Pharmacist"])

    assert story["journey"] == "prescription_management"
    assert story["capability_name"] == "Pharmacy and Prescriptions"
    assert story["selected_flow_refs"] == ["prescription generation", "dispensing workflow"]


def test_ba_af_capability_fallback_story_requires_canonical_journey():
    with pytest.raises(ValueError):
        _story_from_capability(
            {"cap_name": "Unknown Capability", "flows": ["unknown flow"]},
            ["User"],
        )


def test_ba_af_final_contract_replaces_unresolved_invalid_journey():
    core_journeys = ["patient_onboarding", "record_management"]
    catalog = build_ba_journey_catalog(
        _context_pack(core_journeys),
        [
            {"name": "Patient Registration", "selected_flows": ["demographic update"]},
            {"name": "Patient Records", "selected_flows": ["patient record update"]},
        ],
    )
    stories = [
        {
            "id": "ambiguous",
            "journey": "patient_management",
            "persona": "Patient",
            "title": "",
            "story": "",
            "flow": [],
            "ac": [],
        }
    ]

    fixed, errors, repairs, replacements, debug = _finalize_af_journey_contract(
        stories=stories,
        core_journeys=core_journeys,
        journey_catalog=catalog,
        allowed_personas=["Patient"],
    )

    assert errors == ["invalid_journey:patient_management->patient_onboarding"]
    assert not repairs
    assert replacements
    assert len(fixed) == 1
    assert fixed[0]["journey"] in set(core_journeys)
    assert fixed[0]["journey"] != "patient_management"
    assert debug[0]["chosen"] is None


def test_ba_af_final_contract_repairs_confident_invalid_journey():
    core_journeys = ["appointment_management", "clinical_recording"]
    catalog = build_ba_journey_catalog(
        _context_pack(core_journeys),
        [{"name": "Appointments and OPD", "selected_flows": ["appointment booking"]}],
    )
    stories = [
        {
            "journey": "appointments_management",
            "persona": "Nurse",
            "title": "Nurse Books Appointment Slot",
        }
    ]

    fixed, errors, repairs, replacements, debug = _finalize_af_journey_contract(
        stories=stories,
        core_journeys=core_journeys,
        journey_catalog=catalog,
        allowed_personas=["Nurse"],
    )

    assert not errors
    assert not replacements
    assert repairs == ["journey_repaired:appointments_management->appointment_management"]
    assert fixed[0]["journey"] == "appointment_management"
    assert debug[0]["chosen"] == "appointment_management"


def test_ba_af_can_be_selected_after_journey_repairs():
    af_stories = _stories("af-alias")
    af_stories[0]["journey"] = "consultation_management"
    af_stories[1]["journey"] = "appointments_management"
    af_contract = {"stories": af_stories, "derived_nfrs": []}

    state = asyncio.run(_run_ba_scenario(af_mode="active", af_output=af_contract, af_ok=True))

    assert state.get("ba_source") == "af_llm"
    assert state.get("ba_fallback_reason") is None
    assert list(state.get("ba_af_normalization_errors") or []) == []
    assert len(list(state.get("ba_af_journey_repairs") or [])) > 0
