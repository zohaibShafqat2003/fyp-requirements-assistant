from __future__ import annotations

from maf.agents.system_analyst import build_context_pack

from ._system_analyst_fixtures import hospital_inputs


def test_sprint4_step14_context_pack_keeps_rag_bindings_when_hits_exist():
    payload = hospital_inputs()
    pack = build_context_pack(**payload)

    assert len(pack.get("rag_hit_ids") or []) == len(payload["rag_hits"])
    assert len(pack.get("rag_hit_titles") or []) == len(payload["rag_hits"])
    assert pack.get("rag_manifest_hash") == payload["rag_manifest_hash"]


def test_sprint4_step14_context_pack_handles_empty_rag_bindings():
    payload = hospital_inputs()
    payload["rag_hits"] = []
    payload["rag_manifest_hash"] = None

    pack = build_context_pack(**payload)

    assert (pack.get("rag_hit_ids") or []) == []
    assert (pack.get("rag_hit_titles") or []) == []
    assert pack.get("rag_manifest_hash") is None
