from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from dda.detector import detect_domain
from dda.models import BriefInput


BRIEFS_DIR = Path(__file__).resolve().parents[1] / "sprint2" / "hospital_briefs"
EXPECTED_JOURNEYS = {
    "hospital_opd.json": {"opd"},
    "hospital_emergency.json": {"emergency_intake", "ipd"},
    "hospital_inpatient.json": {"ipd", "bed_ward_transfer"},
    "hospital_lab.json": {"labs", "diagnostics_lab"},
    "hospital_pharmacy.json": {"pharmacy", "pharmacy_dispense"},
    "hospital_billing_insurance.json": {"billing", "billing_insurance"},
    "hospital_discharge_followup.json": {"followup_referral", "ipd", "pharmacy"},
    "hospital_ward_transfer.json": {"bed_ward_transfer", "ipd"},
    "hospital_compliance.json": {"approvals_compliance", "opd"},
    "hospital_admin_erp.json": {"hospital_admin_erp", "pharmacy", "opd"},
}


def _load(path: Path) -> BriefInput:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return BriefInput(**payload["brief"])


def test_hospital_briefs_produce_supported_journeys():
    for name, allowed in EXPECTED_JOURNEYS.items():
        dp = detect_domain(_load(BRIEFS_DIR / name))
        assert dp.domain_id == "hospital"
        assert dp.journey in allowed, f"{name}: got {dp.journey}, expected one of {sorted(allowed)}"
