# -*- coding: utf-8 -*-
"""Regression guard: Vitalis-like brief (13 roles, 9 modules, ~20 flows)
must produce 0 unexpected personas, 0 missing personas, and flow_coverage=1.0
when BA story generation is mocked to return one story per role+flow combo."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from maf.runner import (
    ba_flow_coverage_gate,
    ba_persona_coverage_gate,
    collect_required_flows,
)

VITALIS_ROLES = [
    "Hospital Admin",
    "Doctor",
    "Nurse",
    "Pharmacist",
    "Lab Technician",
    "Radiologist",
    "Welfare Officer",
    "Supply Chain Manager",
    "Surgical Coordinator",
    "Data Protection Officer (DPO)",
    "Patient",
    "Receptionist",
    "Finance Manager",
]

VITALIS_FLOWS = [
    "patient_registration",
    "opd_consultation",
    "inpatient_admission",
    "discharge_processing",
    "pharmacy_dispensing",
    "narcotic_dispensing",
    "lab_test_ordering",
    "lab_result_reporting",
    "dicom_image_viewing",
    "radiology_report_generation",
    "sehat_sahulat_claim_submission",
    "zakat_eligibility_verification",
    "surgical_procedure_ot_booking",
    "sterile_supply_management",
    "inventory_restock_request",
    "unauthorized_access_audit",
    "hipaa_compliance_check",
    "roster_management",
    "billing_and_invoice",
    "patient_portal_access",
]


def _mock_stories_full_coverage():
    """One story per role and each story covers one flow (cycled)."""
    stories = []
    n_flows = len(VITALIS_FLOWS)
    for i, role in enumerate(VITALIS_ROLES):
        stories.append({
            "id": f"s_{i}",
            "persona": role,
            "title": f"{role} story",
            "selected_flow_refs": [VITALIS_FLOWS[i % n_flows]],
        })
    # Add one story per remaining flow not yet covered
    covered = {VITALIS_FLOWS[i % n_flows] for i in range(len(VITALIS_ROLES))}
    for j, flow in enumerate(VITALIS_FLOWS):
        if flow not in covered:
            stories.append({
                "id": f"sf_{j}",
                "persona": VITALIS_ROLES[0],
                "title": f"Flow {flow}",
                "selected_flow_refs": [flow],
            })
    return stories


def test_vitalis_full_coverage_no_unexpected():
    stories = _mock_stories_full_coverage()
    ok, report = ba_persona_coverage_gate(
        stories=stories,
        allowed_roles=VITALIS_ROLES,
        depth="detailed",
        max_stories=50,
    )
    assert report["unexpected_persona_count"] == 0, report


def test_vitalis_full_coverage_no_missing():
    stories = _mock_stories_full_coverage()
    ok, report = ba_persona_coverage_gate(
        stories=stories,
        allowed_roles=VITALIS_ROLES,
        depth="detailed",
        max_stories=50,
    )
    assert report["missing_persona_count"] == 0, report
    assert ok is True


def test_vitalis_flow_coverage_ratio_1():
    stories = _mock_stories_full_coverage()
    ok, report = ba_flow_coverage_gate(
        stories=stories,
        required_flows=VITALIS_FLOWS,
        depth="detailed",
    )
    assert report["coverage_ratio"] == 1.0, report
    assert report["missing_flows"] == [], report
    assert ok is True


def test_vitalis_collect_flows_from_caps():
    caps = [
        {"selected_flows": VITALIS_FLOWS[:10], "custom_flows": []},
        {"selected_flows": [], "custom_flows": VITALIS_FLOWS[10:]},
    ]
    flows = collect_required_flows(caps)
    assert set(flows) == set(VITALIS_FLOWS)


def test_billing_officer_not_in_allowed_is_unexpected():
    stories = [{"id": "s0", "persona": "Billing Officer", "selected_flow_refs": ["billing"]}]
    ok, report = ba_persona_coverage_gate(
        stories=stories,
        allowed_roles=VITALIS_ROLES,
        depth="detailed",
        max_stories=50,
    )
    assert report["unexpected_persona_count"] == 1
    assert ok is False
