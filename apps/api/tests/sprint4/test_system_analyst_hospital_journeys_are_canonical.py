from __future__ import annotations

import re

from maf.agents.system_analyst import build_context_pack

from ._system_analyst_fixtures import hospital_inputs


_SNAKE_CASE_RE = re.compile(r"^[a-z][a-z0-9_]*$")


def test_sprint4_step8_journeys_are_canonical_and_bounded_for_hospital():
    payload = hospital_inputs()
    pack = build_context_pack(**payload)

    journeys = list(pack.get("core_journeys") or [])
    assert 6 <= len(journeys) <= 10
    assert all(_SNAKE_CASE_RE.match(journey) for journey in journeys)

    journey_set = set(journeys)
    assert "appointment_management" in journey_set
    assert "patient_monitoring" in journey_set
    assert "clinical_recording" in journey_set
    assert "lab_management" in journey_set
    assert "prescription_management" in journey_set
    assert "transaction_processing" in journey_set



def test_sprint4_step8_journeys_collapse_granular_aliases_to_canonical_ids():
    payload = hospital_inputs()
    pack = build_context_pack(**payload)

    journeys = set(pack.get("core_journeys") or [])

    # Granular aliases from hints/evidence should collapse to canonical IDs.
    assert "opd_consultation" not in journeys
    assert "emergency_intake" not in journeys
    assert "insurance_claim_processing" not in journeys
