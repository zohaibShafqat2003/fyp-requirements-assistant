from __future__ import annotations

from maf.agents.system_analyst import build_context_pack

from ._system_analyst_fixtures import ecommerce_inputs


def test_sprint4_step14_ecommerce_context_pack_has_no_hospital_bleed():
    payload = ecommerce_inputs()
    pack = build_context_pack(**payload)

    personas = {str(p).strip().lower() for p in (pack.get("key_personas") or [])}
    journeys = {str(j).strip() for j in (pack.get("core_journeys") or [])}
    domain = str(pack.get("domain") or "").lower()

    assert "ecommerce" in domain

    hospital_personas = {
        "patient",
        "doctor",
        "nurse",
        "receptionist",
        "lab technician",
        "pharmacist",
        "billing officer",
        "hospital admin",
    }
    assert not personas.intersection(hospital_personas)

    hospital_journeys = {
        "patient_onboarding",
        "patient_monitoring",
        "clinical_recording",
        "lab_management",
        "prescription_management",
    }
    assert not journeys.intersection(hospital_journeys)

    ecommerce_journeys = {"browsing", "checkout", "postpurchase"}
    assert journeys.intersection(ecommerce_journeys)
