from __future__ import annotations

from tests.sprint5e._af_harness import canonical_roles, run_af_output


def test_sprint5e_ba_af_preserves_roles():
    payload = run_af_output()
    stories = list(payload.get("stories") or [])
    personas = {str(s.get("persona") or "").strip() for s in stories if str(s.get("persona") or "").strip()}

    assert stories
    assert personas
    assert personas.issubset(set(canonical_roles()))
    assert "User" not in personas
