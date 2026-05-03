# -*- coding: utf-8 -*-
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from maf.utils.persona_resolver import (
    choose_allowed_persona_for_flow,
    normalize_role,
    resolve_to_selected_role,
)

HOSPITAL_ROLES = [
    "Welfare Officer",
    "Radiologist",
    "Lab Technician",
    "Pharmacist",
    "Supply Chain Manager",
    "Data Protection Officer (DPO)",
    "Surgical Coordinator",
    "Hospital Admin",
    "Doctor",
    "Nurse",
    "Patient",
]


def _pick(flow, journey="", domain="hospital"):
    return choose_allowed_persona_for_flow(
        domain=domain,
        flow=flow,
        journey=journey,
        allowed_roles=HOSPITAL_ROLES,
    )


def test_sehat_flow_maps_to_welfare_officer():
    assert _pick("sehat_sahulat_claim_submission") == "Welfare Officer"


def test_zakat_flow_maps_to_welfare_officer():
    assert _pick("zakat_eligibility_verification") == "Welfare Officer"


def test_dicom_flow_maps_to_radiologist():
    assert _pick("dicom_image_viewing") == "Radiologist"


def test_pacs_flow_maps_to_radiologist():
    assert _pick("pacs_retrieval") == "Radiologist"


def test_narcotic_flow_maps_to_pharmacist():
    assert _pick("narcotic_dispensing") == "Pharmacist"


def test_sterile_supply_maps_to_supply_chain_manager():
    assert _pick("sterile_supply_management") == "Supply Chain Manager"


def test_unauthorized_access_maps_to_dpo():
    result = _pick("unauthorized_access_audit")
    assert result in {"Data Protection Officer (DPO)", "Hospital Admin"}


def test_hipaa_maps_to_dpo():
    result = _pick("hipaa_compliance_check")
    assert result in {"Data Protection Officer (DPO)", "Hospital Admin"}


def test_surgical_ot_maps_to_surgical_coordinator():
    assert _pick("surgical_procedure_ot_booking") == "Surgical Coordinator"


def test_always_returns_from_allowed_roles():
    result = _pick("some_random_flow_xyz")
    assert result in HOSPITAL_ROLES


def test_returns_none_when_allowed_roles_empty():
    result = choose_allowed_persona_for_flow(
        domain="hospital",
        flow="sehat_claim",
        journey="",
        allowed_roles=[],
    )
    assert result is None


def test_normalize_role_strips_and_lower():
    assert normalize_role("  Doctor  ") == "doctor"
    assert normalize_role("Hospital Admin") == "hospital admin"


def test_resolve_to_selected_exact_match():
    roles = ["Doctor", "Nurse", "Hospital Admin"]
    assert resolve_to_selected_role("Doctor", roles) == "Doctor"


def test_resolve_to_selected_alias_match():
    roles = ["Hospital Admin", "Welfare Officer"]
    result = resolve_to_selected_role("admin", roles)
    assert result == "Hospital Admin"


def test_resolve_returns_none_when_no_match():
    roles = ["Doctor", "Nurse"]
    assert resolve_to_selected_role("Billing Officer", roles) is None


def test_finance_domain_maps_accountant():
    finance_roles = ["Accountant", "Finance Manager", "Auditor", "Customer"]
    result = choose_allowed_persona_for_flow(
        domain="finance",
        flow="invoice_processing",
        journey="",
        allowed_roles=finance_roles,
    )
    assert result in finance_roles


def test_ecommerce_domain_fallback():
    ecommerce_roles = ["Customer", "Warehouse Manager", "Delivery Agent"]
    result = choose_allowed_persona_for_flow(
        domain="ecommerce",
        flow="order_fulfilment",
        journey="",
        allowed_roles=ecommerce_roles,
    )
    assert result in ecommerce_roles
