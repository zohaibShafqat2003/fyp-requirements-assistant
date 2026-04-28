from __future__ import annotations

import asyncio
import os
from unittest.mock import AsyncMock, patch

from maf.agents.system_analyst import build_context_pack

from ._system_analyst_fixtures import hospital_inputs


def test_sprint4_step9_hospital_risks_are_contextual_and_not_generic():
    payload = hospital_inputs()
    pack = build_context_pack(**payload)

    risks = list(pack.get("risks") or [])
    assert 5 <= len(risks) <= 8

    risks_text = " ".join(risks).lower()
    assert "patient" in risks_text
    assert "billing" in risks_text or "insurance" in risks_text
    assert "audit" in risks_text or "compliance" in risks_text

    # Step 9 intent: replace old generic boilerplate risks.
    assert "ambiguous requirements may reduce testability" not in risks_text
    assert "security/privacy requirements may be under-specified" not in risks_text


def test_sprint4_step10_assumptions_are_contextual_and_include_rag_pin():
    payload = hospital_inputs()
    pack = build_context_pack(**payload)

    assumptions = list(pack.get("assumptions") or [])
    assert 5 <= len(assumptions) <= 8

    assumptions_text = " ".join(assumptions).lower()
    assert "role-based" in assumptions_text or "role based" in assumptions_text
    assert "scheduled" in assumptions_text and "walk-in" in assumptions_text
    assert "audit" in assumptions_text

    assert any("rag pinned manifest hash:" in a.lower() for a in assumptions)
    assert any(payload["rag_manifest_hash"] in a for a in assumptions)

    # Step 10 intent: replace old generic boilerplate assumptions.
    assert "requirements are captured as user stories" not in assumptions_text


def test_sprint4_step11_rag_semantics_influence_risks_and_assumptions():
    payload = hospital_inputs()
    pack_with_rag = build_context_pack(**payload)

    payload_without_rag = dict(payload)
    payload_without_rag["rag_hits"] = []
    payload_without_rag["rag_manifest_hash"] = None
    pack_without_rag = build_context_pack(**payload_without_rag)

    with_risks_text = " ".join(pack_with_rag.get("risks") or []).lower()
    without_risks_text = " ".join(pack_without_rag.get("risks") or []).lower()
    assert "evidence-heavy workflows" in with_risks_text
    assert "evidence-heavy workflows" not in without_risks_text

    with_assumptions_text = " ".join(pack_with_rag.get("assumptions") or []).lower()
    without_assumptions_text = " ".join(pack_without_rag.get("assumptions") or []).lower()
    assert "retrieved evidence themes" in with_assumptions_text
    assert "retrieved evidence themes" not in without_assumptions_text


def test_sprint4_step12_af_active_postprocess_matches_native_semantic_fields():
    payload = hospital_inputs(use_alias_roles=True)
    expected = build_context_pack(**payload)

    async def _fake_run_with_schema(**kwargs):
        _ = kwargs
        from af.agents.base import AgentRunResult
        from maf.agents._schema_guard import ContextPackMaf

        seed = ContextPackMaf(
            domain=payload["domain_pack"]["domain"],
            main_goals=["placeholder goal"],
            key_personas=["User"],
            core_journeys=["user_journey"],
            risks=["placeholder risk"],
            assumptions=["placeholder assumption"],
            rag_hit_ids=["stub-id"],
            rag_hit_titles=["stub-title"],
            rag_manifest_hash=payload["rag_manifest_hash"],
            version=1,
        )
        return AgentRunResult(value=seed, usage={}, raw_text="{}", parse_errors=[])

    async def _run_af():
        from af.agents.system_analyst import run_system_analyst_agent_af

        with patch("af.agents.system_analyst.run_with_schema", _fake_run_with_schema), patch(
            "af.agents.system_analyst.emit_trace", new=AsyncMock()
        ):
            return await run_system_analyst_agent_af(
                db=object(),
                session_id="s-sprint4",
                run_id="r-sprint4",
                node_id="System_Analyze",
                brief=payload["brief"],
                domain_pack=payload["domain_pack"],
                agent_kit=payload["agent_kit"],
                rag_hits=payload["rag_hits"],
                rag_manifest_hash=payload["rag_manifest_hash"],
            )

    old_af_mock = os.environ.get("AF_MOCK_MODE")
    os.environ["AF_MOCK_MODE"] = "0"
    try:
        result = asyncio.run(_run_af())
    finally:
        if old_af_mock is None:
            os.environ.pop("AF_MOCK_MODE", None)
        else:
            os.environ["AF_MOCK_MODE"] = old_af_mock

    output = result.output or {}
    assert output.get("key_personas") == expected.get("key_personas")
    assert output.get("core_journeys") == expected.get("core_journeys")
    assert output.get("main_goals") == expected.get("main_goals")
    assert output.get("risks") == expected.get("risks")
    assert output.get("assumptions") == expected.get("assumptions")
