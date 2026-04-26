from __future__ import annotations

from maf.agents.system_analyst import build_context_pack

from ._system_analyst_fixtures import hospital_inputs


def test_sprint4_step6_hospital_main_goals_are_specific_and_grounded():
    payload = hospital_inputs()
    pack = build_context_pack(**payload)

    goals = list(pack.get("main_goals") or [])
    assert len(goals) >= 5

    goals_text = " ".join(goals).lower()
    assert "appointment" in goals_text
    assert "billing" in goals_text
    assert "insurance" in goals_text
    assert "audit" in goals_text or "compliance" in goals_text
    assert "evidence themes" in goals_text

    # Step 6 intent: avoid generic two-line context-pack goals.
    assert "deterministic pipeline" not in goals_text


def test_sprint4_step6_context_pack_keeps_rag_binding_fields():
    payload = hospital_inputs()
    pack = build_context_pack(**payload)

    assert len(pack.get("rag_hit_ids") or []) == 6
    assert len(pack.get("rag_hit_titles") or []) == 6
    assert pack.get("rag_manifest_hash") == "3" * 64
