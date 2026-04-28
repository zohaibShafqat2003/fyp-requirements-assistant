from __future__ import annotations

from maf.agents.system_analyst import build_context_pack

from ._system_analyst_fixtures import hospital_inputs


def test_sprint4_step7_personas_use_canonical_hospital_roles_in_priority_order():
    payload = hospital_inputs(use_alias_roles=True)
    pack = build_context_pack(**payload)

    assert list(pack.get("key_personas") or []) == [
        "Patient",
        "Doctor",
        "Nurse",
        "Receptionist",
        "Lab Technician",
        "Pharmacist",
        "Billing Officer",
        "Hospital Admin",
    ]


def test_sprint4_step7_personas_exclude_generic_user_when_specific_roles_exist():
    payload = hospital_inputs(use_alias_roles=True)
    pack = build_context_pack(**payload)

    persona_keys = {str(p).strip().lower() for p in list(pack.get("key_personas") or [])}
    assert "user" not in persona_keys
