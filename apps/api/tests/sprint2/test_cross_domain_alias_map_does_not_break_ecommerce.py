from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from maf.agents.normalize_guard import resolve_persona_to_canonical


def test_ecommerce_alias_resolution_keeps_non_hospital_roles_safe():
    allowed = ["Customer", "Seller", "Support"]

    admin_resolved, admin_mapped, admin_reason = resolve_persona_to_canonical(
        "admin",
        allowed_roles=allowed,
        domain_id="ecommerce",
    )
    assert admin_resolved == "admin"
    assert admin_mapped is False
    assert admin_reason.startswith("unresolved")

    shopper_resolved, shopper_mapped, _ = resolve_persona_to_canonical(
        "shopper",
        allowed_roles=allowed,
        domain_id="ecommerce",
    )
    assert shopper_resolved == "Customer"
    assert shopper_mapped is True
