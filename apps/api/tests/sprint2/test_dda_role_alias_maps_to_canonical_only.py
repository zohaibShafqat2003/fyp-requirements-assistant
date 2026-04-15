from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from maf.agents.normalize_guard import resolve_persona_to_canonical


def test_role_aliases_resolve_toward_canonical_only():
    allowed = ["Hospital Admin", "Receptionist", "Patient"]

    assert resolve_persona_to_canonical("admin", allowed_roles=allowed, domain_id="hospital")[0] == "Hospital Admin"
    assert resolve_persona_to_canonical("clerk", allowed_roles=allowed, domain_id="hospital")[0] == "Receptionist"

    # Canonical role labels must remain unchanged.
    assert resolve_persona_to_canonical("Hospital Admin", allowed_roles=allowed, domain_id="hospital")[0] == "Hospital Admin"
    assert resolve_persona_to_canonical("Receptionist", allowed_roles=allowed, domain_id="hospital")[0] == "Receptionist"
