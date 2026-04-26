from __future__ import annotations

from maf.agents.system_analyst import build_context_pack

from ._system_analyst_fixtures import hospital_inputs


def test_sprint4_system_analyst_context_pack_is_deterministic_for_same_inputs():
    payload = hospital_inputs(use_alias_roles=True)

    first = build_context_pack(**payload)
    second = build_context_pack(**payload)

    assert first == second
