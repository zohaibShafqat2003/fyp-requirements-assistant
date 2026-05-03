# -*- coding: utf-8 -*-
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from maf.runner import sanitize_context_pack_personas


def test_removes_unselected_ontology_persona():
    cp = {"key_personas": ["Billing Officer", "Welfare Officer", "Patient"]}
    allowed = ["Welfare Officer", "Patient", "Hospital Admin"]
    fixed, report = sanitize_context_pack_personas(cp, allowed)
    assert "Billing Officer" not in fixed["key_personas"]
    assert report["status"] == "repaired"
    assert "Billing Officer" in report["removed_unselected_personas"]


def test_adds_missing_selected_role():
    cp = {"key_personas": ["Welfare Officer", "Patient"]}
    allowed = ["Welfare Officer", "Patient", "Hospital Admin"]
    fixed, report = sanitize_context_pack_personas(cp, allowed)
    assert "Hospital Admin" in fixed["key_personas"]
    assert "Hospital Admin" in report["added_missing_selected_roles"]


def test_final_personas_equal_allowed_roles():
    cp = {"key_personas": ["Billing Officer", "Nurse", "Patient"]}
    allowed = ["Doctor", "Nurse", "Patient", "Welfare Officer"]
    fixed, report = sanitize_context_pack_personas(cp, allowed)
    assert fixed["key_personas"] == allowed
    assert report["final_personas"] == allowed


def test_pass_status_when_already_matching():
    allowed = ["Doctor", "Nurse"]
    cp = {"key_personas": ["Doctor", "Nurse"]}
    fixed, report = sanitize_context_pack_personas(cp, allowed)
    assert report["status"] == "pass"
    assert report["removed_unselected_personas"] == []
    assert report["added_missing_selected_roles"] == []


def test_skipped_when_allowed_roles_empty():
    cp = {"key_personas": ["Billing Officer", "Anyone"]}
    fixed, report = sanitize_context_pack_personas(cp, [])
    assert fixed["key_personas"] == ["Billing Officer", "Anyone"]
    assert report["status"] == "skipped"


def test_skipped_when_context_pack_none():
    fixed, report = sanitize_context_pack_personas(None, ["Doctor"])
    assert report["status"] == "skipped"


def test_regression_system_analyze_cannot_readd_ontology_persona_when_roles_selected():
    """Billing Officer injected by System_Analyze must be stripped when allowed_roles are set."""
    cp = {"key_personas": ["Hospital Admin", "Welfare Officer", "Billing Officer", "Patient"]}
    allowed_roles = ["Hospital Admin", "Welfare Officer", "Patient"]
    fixed, report = sanitize_context_pack_personas(cp, allowed_roles)
    assert fixed["key_personas"] == allowed_roles
    assert "Billing Officer" in report["removed_unselected_personas"]
    assert report["status"] == "repaired"


def test_preserves_user_selected_order():
    cp = {"key_personas": ["Nurse", "Doctor", "Admin"]}
    allowed = ["Doctor", "Nurse", "Pharmacist"]
    fixed, report = sanitize_context_pack_personas(cp, allowed)
    assert fixed["key_personas"] == allowed
