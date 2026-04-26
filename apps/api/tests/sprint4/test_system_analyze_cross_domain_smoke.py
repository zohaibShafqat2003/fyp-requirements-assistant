from __future__ import annotations

import asyncio
import uuid
from typing import Any
from unittest.mock import patch

from maf.agents.system_analyst import build_context_pack

from ._system_analyst_fixtures import ecommerce_inputs, finance_inputs


async def _run_cross_domain_smoke(payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    from maf.runner import run_with_maf

    class _S:
        USE_MAF = True
        MAF_STRICT_JSON = True
        MAF_MAX_ITERS = 1
        MAF_MIN_QUALITY_DELTA = 0.05
        MAF_RAG_K = 8

    captured_ba_context: dict[str, Any] = {}

    async def _noop_emit_run_event(*args, **kwargs):
        return None

    async def _noop_persist_trace_event(*args, **kwargs):
        return {}

    async def _noop_push_trace_event(*args, **kwargs):
        return None

    async def _fake_dda(*, db, session_id: str, run_id: str, node_id: str, brief: dict, role_state=None):
        _ = db, session_id, run_id, node_id, brief, role_state
        roles = [str(a.get("role") or "").strip() for a in (payload.get("agent_kit") or {}).get("agents") or []]
        return {
            "domain_pack": {
                "domain": payload["domain_pack"]["domain"],
                "domain_id": payload["domain_pack"]["domain_id"],
                "ontology_ref": f"{payload['domain_pack']['domain_id']}-v1",
                "journey": payload["domain_pack"]["journey"],
            },
            "agent_kit": payload["agent_kit"],
            "rich_roles": roles,
            "counts": {"agents": len(roles)},
        }

    async def _fake_rag(
        *,
        db,
        session_id: str,
        run_id: str,
        node_id: str,
        domain: str,
        query: str,
        k: int,
        pinned_manifest_hash=None,
    ):
        _ = db, session_id, run_id, node_id, domain, query, k, pinned_manifest_hash
        return {
            "hits": payload["rag_hits"],
            "pins": {"rag_manifest_hash": payload["rag_manifest_hash"]},
            "counts": {"hits": len(payload["rag_hits"])},
        }

    async def _fake_af_run_node(node_id: str, *, db, state, brief, run_id, session_id):
        _ = node_id, db, state, brief, run_id, session_id
        return None

    async def _fake_business_agent(*, db, session_id, run_id, node_id, context_pack, agent_kit, rag_hits=None, rag_manifest_hash=None):
        _ = db, session_id, run_id, node_id, agent_kit, rag_hits, rag_manifest_hash
        captured_ba_context["value"] = dict(context_pack or {})
        journeys = list((context_pack or {}).get("core_journeys") or ["core_workflow"])
        personas = list((context_pack or {}).get("key_personas") or ["User"])
        out = []
        for idx, journey in enumerate(journeys, start=1):
            persona = personas[(idx - 1) % len(personas)]
            out.append(
                {
                    "id": f"story_{idx}",
                    "title": f"{journey}: smoke",
                    "story": (
                        f"As a {persona}, I want to manage {journey.replace('_', ' ')} "
                        "so that domain outcomes are delivered."
                    ),
                    "objective": "Smoke validation for cross-domain run.",
                    "journey": str(journey),
                    "persona": str(persona),
                    "ac": ["Story generated from domain context pack."],
                    "flow": ["Open", "Perform", "Complete"],
                    "tags": ["smoke"],
                }
            )
        return out

    async def _fake_uiux(*_args, **_kwargs):
        return {
            "information_architecture": {"sections": [{"name": "Home"}], "navigation": ["Home"]},
            "screens": [{"name": "Home", "purpose": "Entry", "components": []}],
            "design_tokens": {"colors": [], "typography": [], "spacing": []},
            "ui_acceptance_criteria": {},
            "risks": [],
        }

    async def _fake_leaddev(*_args, **_kwargs):
        return {
            "architecture_notes": [],
            "api_endpoints": [{"resource": "health", "method": "GET", "path": "/health"}],
            "data_models": [{"name": "Entity", "key_fields": []}],
            "tasks": [{"id": "T-1", "title": "Setup", "category": "setup"}],
            "non_functional_plan": [],
        }

    async def _fake_validator(*_args, **_kwargs):
        quality_report = {
            "story_scores": [],
            "global_summary": {
                "avg_invest": 6.0,
                "avg_iso": 5.0,
                "status": "pass",
                "thresholds_met": True,
                "total_stories": 1,
            },
            "ambiguity_findings": [],
            "recommendations": [],
        }
        gap_report = {"dedupe": {"merges": [], "clusters": []}, "coverage": {"summary": {}, "gaps": []}}
        return quality_report, gap_report

    async def _fake_compose_bundle(*, db, session_id: str, run_id: str, node_id: str, state: dict):
        _ = db, session_id, run_id, node_id
        return {
            "artifacts": [],
            "counts": {"artifacts": 0, "stories": len(list(state.get("stories") or []))},
            "pins": state.get("pins") or {},
            "storage_errors": [],
        }

    class _Ckpt:
        def __init__(self, node_id: str, idx: int):
            self.node_id = node_id
            self.idx = idx
            self.state_hash = f"state-hash-{idx}"

    ckpt_idx = {"value": 0}

    def _fake_save_checkpoint(db, *, run_id: str, session_id: str, node_id: str, state: dict):
        _ = db, run_id, session_id, state
        ckpt_idx["value"] += 1
        return _Ckpt(node_id, ckpt_idx["value"])

    run_id = f"r-cross-{uuid.uuid4()}"
    session_id = f"s-cross-{uuid.uuid4()}"

    with (
        patch("maf.runner.emit_run_event", _noop_emit_run_event),
        patch("orchestrator.trace.persist_trace_event", _noop_persist_trace_event),
        patch("orchestrator.trace.push_trace_event", _noop_push_trace_event),
        patch("validate.dedupe._get_embed_model", lambda: None),
        patch("maf.runner._ensure_session_and_run_exist", lambda *args, **kwargs: None),
        patch("maf.runner.get_latest_checkpoint", lambda *args, **kwargs: None),
        patch("maf.runner.save_checkpoint", _fake_save_checkpoint),
        patch("maf.runner.tool_dda_prepare", _fake_dda),
        patch("maf.runner.tool_rag_search", _fake_rag),
        patch("maf.runner._af_run_node", _fake_af_run_node),
        patch("maf.runner.run_business_analyst_agent", _fake_business_agent),
        patch("maf.runner.run_uiux_agent", _fake_uiux),
        patch("maf.runner.run_leaddev_agent", _fake_leaddev),
        patch("maf.runner.run_validator_agent", _fake_validator),
        patch("maf.runner.tool_compose_bundle", _fake_compose_bundle),
    ):
        result = await run_with_maf(
            run_id=run_id,
            session_id=session_id,
            brief=payload["brief"],
            settings=_S(),
            db=object(),
        )
        assert result.ok
        return result.final_state or {}, captured_ba_context


def test_sprint4_step18_finance_end_to_end_smoke_no_hospital_bleed():
    payload = finance_inputs()
    expected = build_context_pack(**payload)

    final_state, captured_ba_context = asyncio.run(_run_cross_domain_smoke(payload))
    context_pack = dict(final_state.get("context_pack") or {})
    ba_context = dict(captured_ba_context.get("value") or {})

    assert str(context_pack.get("domain") or "").lower().startswith("finance")
    assert context_pack.get("core_journeys") == expected.get("core_journeys")
    assert context_pack.get("key_personas") == expected.get("key_personas")
    assert str(ba_context.get("domain") or "").lower().startswith("finance")
    assert not {"patient", "doctor", "nurse"}.intersection(
        {str(p).strip().lower() for p in (context_pack.get("key_personas") or [])}
    )
    assert final_state.get("stories")


def test_sprint4_step18_ecommerce_end_to_end_smoke_no_hospital_bleed():
    payload = ecommerce_inputs()
    expected = build_context_pack(**payload)

    final_state, captured_ba_context = asyncio.run(_run_cross_domain_smoke(payload))
    context_pack = dict(final_state.get("context_pack") or {})
    ba_context = dict(captured_ba_context.get("value") or {})

    assert str(context_pack.get("domain") or "").lower().startswith("ecommerce")
    assert context_pack.get("core_journeys") == expected.get("core_journeys")
    assert context_pack.get("key_personas") == expected.get("key_personas")
    assert str(ba_context.get("domain") or "").lower().startswith("ecommerce")
    assert not {"patient", "doctor", "nurse"}.intersection(
        {str(p).strip().lower() for p in (context_pack.get("key_personas") or [])}
    )
    assert final_state.get("stories")
