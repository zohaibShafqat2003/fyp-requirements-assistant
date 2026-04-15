from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from dda.detector import detect_domain
from dda.models import BriefInput


def test_healthcare_hint_maps_to_hospital_and_is_high_confidence():
    brief = BriefInput(
        title="Generic Operations",
        scope="Scheduling and records",
        domain_hint="healthcare",
        roles=["Patient", "Doctor"],
    )

    dp = detect_domain(brief)
    assert dp.domain_id == "hospital"
    assert dp.confidence >= 0.9


def test_unknown_hint_fails_closed():
    brief = BriefInput(
        title="Any Platform",
        scope="Some scope",
        domain_hint="madeup_domain",
    )

    try:
        detect_domain(brief)
    except ValueError as exc:
        assert "Unknown domain_hint" in str(exc)
    else:
        raise AssertionError("Expected ValueError for invalid domain_hint")
