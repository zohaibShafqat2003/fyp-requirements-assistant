from __future__ import annotations

import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from dda.detector import detect_domain
from dda.models import BriefInput


def test_domain_trace_contains_key_fields(caplog):
    caplog.set_level(logging.INFO, logger="dda.trace")

    brief = BriefInput(
        title="Hospital Audit and Consent",
        scope="Consent tracking, audit logging, compliance reporting, and ward operations",
        domain_hint="healthcare",
        roles=["Hospital Admin", "Doctor"],
    )

    dp = detect_domain(brief)
    assert dp.domain_id == "hospital"

    logs = "\n".join(m.message for m in caplog.records if m.name == "dda.trace")
    assert "dda.domain.detected" in logs
    assert "final_domain_id" in logs
    assert "confidence" in logs
    assert "rationale" in logs
    assert "evidence" in logs
