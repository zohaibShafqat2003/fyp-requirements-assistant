from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from maf.agents.normalize_guard import resolve_persona_to_canonical


def test_finance_alias_resolution_does_not_force_hospital_roles():
    allowed = ["Applicant", "Loan Officer", "Underwriter"]

    resolved, mapped, reason = resolve_persona_to_canonical(
        "admin",
        allowed_roles=allowed,
        domain_id="finance",
    )
    assert resolved == "admin"
    assert mapped is False
    assert reason.startswith("unresolved")
