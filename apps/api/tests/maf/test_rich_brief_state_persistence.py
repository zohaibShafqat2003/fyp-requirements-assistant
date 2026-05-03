# -*- coding: utf-8 -*-
"""Verify that key V2 rich brief fields survive pipeline state construction."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from maf.state.contracts import RunState


VITALIS_ROLES = [
    "Hospital Admin", "Doctor", "Nurse", "Pharmacist", "Lab Technician",
    "Radiologist", "Welfare Officer", "Supply Chain Manager",
    "Surgical Coordinator", "Data Protection Officer (DPO)",
    "Patient", "Receptionist", "Finance Manager",
]

VITALIS_CAPS = [
    {
        "label": "Patient Registration",
        "module_id": "patient_reg",
        "selected_flows": ["patient_registration"],
        "custom_flows": [],
        "integrations": ["HIS"],
        "entities": ["Patient", "RegistrationRecord"],
        "edge_cases": "duplicate NIC",
    },
    {
        "label": "DICOM Image Viewing",
        "module_id": "dicom_viewer",
        "selected_flows": [],
        "custom_flows": ["dicom_image_viewing", "pacs_retrieval"],
        "integrations": ["PACS_server"],
        "entities": ["DICOMStudy", "RadiologyImage"],
        "edge_cases": "corrupted DICOM file",
    },
    {
        "label": "Sehat Sahulat Claims",
        "module_id": "sehat_claim",
        "selected_flows": [],
        "custom_flows": ["sehat_sahulat_claim_submission"],
        "integrations": ["NHIS_portal"],
        "entities": ["SehatCardClaim"],
        "edge_cases": "expired sehat card",
    },
]


def _make_state(**overrides):
    import uuid
    base = dict(
        run_id=str(uuid.uuid4()),
        session_id=str(uuid.uuid4()),
        brief={"title": "Vitalis", "domain": "hospital"},
        allowed_roles=VITALIS_ROLES,
        rich_capabilities=VITALIS_CAPS,
        max_stories=50,
        depth="detailed",
        rich_brief_schema_version="v2",
    )
    base.update(overrides)
    return RunState(**base)


def test_rich_brief_schema_version_v2_persists():
    state = _make_state()
    assert state.rich_brief_schema_version == "v2"


def test_allowed_roles_all_13_persist():
    state = _make_state()
    assert len(state.allowed_roles) == 13
    assert set(state.allowed_roles) == set(VITALIS_ROLES)


def test_rich_capabilities_non_empty_entities_persist():
    state = _make_state()
    for cap in state.rich_capabilities:
        if cap["module_id"] in {"dicom_viewer", "sehat_claim"}:
            assert len(cap["entities"]) > 0, f"entities empty for {cap['module_id']}"


def test_max_stories_50_persists():
    state = _make_state()
    assert state.max_stories == 50


def test_depth_detailed_persists():
    state = _make_state()
    assert state.depth == "detailed"


def test_state_copy_preserves_allowed_roles():
    state = _make_state()
    new_state = state.model_copy(update={"stories": []})
    assert new_state.allowed_roles == VITALIS_ROLES


def test_state_copy_preserves_rich_capabilities():
    state = _make_state()
    new_state = state.model_copy(update={"stories": []})
    assert len(new_state.rich_capabilities) == 3


def test_state_copy_preserves_schema_version():
    state = _make_state()
    new_state = state.model_copy(update={"governance_summary": {"foo": "bar"}})
    assert new_state.rich_brief_schema_version == "v2"
