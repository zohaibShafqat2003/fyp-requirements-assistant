from __future__ import annotations

import asyncio
import sys
import types
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest

from tests.phase10._harness import HOSPITAL_BRIEF, extract_journeys, validate_story_shape


class _FakeModelClient:
    """Deterministic stand-in for the old pipeline ModelClient."""

    def __init__(self, *args, **kwargs):
        pass

    def complete_json(self, *, system_prompt: str, user_prompt: str, schema=None) -> dict[str, Any]:
        # System analyst prompt: returns ContextPack
        if "Now produce a ContextPack JSON" in user_prompt:
            return {
                "domain": "Hospital Management",
                "main_goals": ["Enable hospital operations", "Ensure auditability"],
                "key_personas": ["Doctor", "Nurse", "Receptionist"],
                "core_journeys": ["appointments", "patient_records"],
                "risks": ["PII exposure"],
                "assumptions": ["Users are authenticated"],
                "version": 1,
            }

        # Business analyst prompt: returns StorySet
        if 'Return an object: { "stories":' in system_prompt or '"stories": [Story' in user_prompt:
            stories = []
            journeys = ["appointments", "patient_records"]
            personas = ["Doctor", "Receptionist"]
            idx = 1
            for j in journeys:
                for p in personas:
                    stories.append(
                        {
                            "id": f"story-{idx:03d}",
                            "journey": j,
                            "persona": p,
                            "title": f"{j.title()}: {p} workflow",
                            "story": f"As a {p}, I want to manage {j} so that I can complete my tasks efficiently.",
                            "objective": f"Support {j} for {p}.",
                            "flow": ["Open", "Review", "Act", "Confirm"],
                            "ac": [
                                "System shows required fields.",
                                "User can complete the primary action.",
                                "System logs the action.",
                            ],
                            "tags": ["usability"],
                            "links": {},
                            "linked_nfr_ids": [],
                        }
                    )
                    idx += 1
            return {"stories": stories[:10], "version": 1}

        return {}


async def _run_old_pipeline() -> list[dict[str, Any]]:
    # Avoid importing native FAISS wheels in test env.
    if "faiss" not in sys.modules:
        m = types.ModuleType("faiss")
        m.Index = object  # used for type annotations
        sys.modules["faiss"] = m

    from dda.models import BriefInput
    from orchestrator.runner import run_brief_pipeline

    brief = BriefInput(
        title=str(HOSPITAL_BRIEF["title"]),
        scope=str(HOSPITAL_BRIEF["scope"]),
        constraints=list(HOSPITAL_BRIEF.get("constraints") or []),
    )

    async def _noop_emit_trace(*args, **kwargs):
        return None

    async def _noop_persist_trace_event(*args, **kwargs):
        return {}

    # Patch: avoid external Gemini + avoid DB trace writes + stabilize RAG.
    with patch("orchestrator.runner.ModelClient", _FakeModelClient), patch(
        "orchestrator.trace.persist_trace_event", _noop_persist_trace_event
    ), patch(
        "validate.dedupe._get_embed_model", lambda: None
    ), patch(
        "orchestrator.runner._get_rag_hits",
        lambda *args, **kwargs: ([{"id": "x", "text": "example"}], "a" * 64),
    ):
        bundle = await run_brief_pipeline(session_id="s-old", run_id="r-old", brief=brief, db=None)

    # Bundle stories are Pydantic models
    stories = []
    for s in bundle.stories:
        if hasattr(s, "model_dump"):
            stories.append(s.model_dump())
        else:
            stories.append(dict(s))
    return stories


async def _run_maf_pipeline() -> list[dict[str, Any]]:
    from maf.runner import run_with_maf

    class _S:
        USE_MAF = True
        MAF_STRICT_JSON = True
        MAF_MAX_ITERS = 2
        MAF_MIN_QUALITY_DELTA = 0.05
        MAF_RAG_K = 8

    async def _noop_emit_run_event(*args, **kwargs):
        return None

    async def _noop_emit_trace(*args, **kwargs):
        return None

    async def _noop_persist_trace_event(*args, **kwargs):
        return {}

    async def _fake_dda(*, db, session_id: str, run_id: str, node_id: str, brief: dict):
        return {
            "domain_pack": {"domain": "Hospital Management", "ontology_ref": "hospital-v1"},
            "agent_kit": {"domain_pack": {"domain": "Hospital Management"}, "agents": [{"role": "Doctor"}], "policies": [], "routing_hints": {}, "version": 1},
            "counts": {"agents": 1},
        }

    async def _fake_rag(*, db, session_id: str, run_id: str, node_id: str, domain: str, query: str, k: int, pinned_manifest_hash=None):
        return {
            "hits": [{"id": "story-001", "score": 0.99, "source": "test", "title": "T"}],
            "pins": {"rag_manifest_hash": "a" * 64},
            "counts": {"hits": 1},
        }

    async def _fake_compose_bundle(*, db, session_id: str, run_id: str, node_id: str, state: dict):
        # Minimal artifacts contract for Phase 10 parity metrics.
        stories = list(state.get("stories") or [])
        return {
            "artifacts": [
                {"kind": "stories_json", "filename": "stories.json", "sha256": "b" * 64, "storage_key": f"{run_id}/stories.json"},
                {"kind": "manifest_json", "filename": "manifest.json", "sha256": "c" * 64, "storage_key": f"{run_id}/manifest.json"},
                {"kind": "checksums_txt", "filename": "checksums.txt", "sha256": "d" * 64, "storage_key": f"{run_id}/checksums.txt"},
            ],
            "counts": {"artifacts": 3, "stories": len(stories)},
            "pins": state.get("pins") or {},
            "storage_errors": [],
        }

    async def _fake_business_agent(*, db, session_id: str, run_id: str, node_id: str, context_pack: dict | None, agent_kit: dict | None, rag_hits: list[dict] | None, rag_manifest_hash: str | None):
        stories = []
        journeys = ["appointments", "patient_records"]
        personas = ["Doctor", "Receptionist"]
        idx = 1
        for j in journeys:
            for p in personas:
                stories.append(
                    {
                        "id": f"story-{idx:03d}",
                        "journey": j,
                        "persona": p,
                        "title": f"{j.title()}: {p} workflow",
                        "story": f"As a {p}, I want to manage {j} so that I can complete my tasks efficiently.",
                        "objective": f"Support {j} for {p}.",
                        "flow": ["Open", "Review", "Act", "Confirm"],
                        "ac": [
                            "System shows required fields.",
                            "User can complete the primary action.",
                            "System logs the action.",
                        ],
                        "tags": ["usability"],
                        "links": {},
                        "linked_nfr_ids": [],
                    }
                )
                idx += 1
        return stories

    class _Ckpt:
        def __init__(self, node_id: str):
            self.node_id = node_id

    def _fake_save_checkpoint(db, *, run_id: str, session_id: str, node_id: str, state: dict):
        return _Ckpt(node_id)

    # Patch MAF runner to avoid DB + storage; keep deterministic agents.
    with patch("maf.runner.emit_run_event", _noop_emit_run_event), patch(
        "maf.runner.emit_trace", _noop_emit_trace
    ), patch(
        "orchestrator.trace.persist_trace_event", _noop_persist_trace_event
    ), patch(
        "validate.dedupe._get_embed_model", lambda: None
    ), patch(
        "maf.runner._ensure_session_and_run_exist", lambda *args, **kwargs: None
    ), patch(
        "maf.runner.get_latest_checkpoint", lambda *args, **kwargs: None
    ), patch(
        "maf.runner.save_checkpoint", _fake_save_checkpoint
    ), patch(
        "maf.runner.run_business_analyst_agent", _fake_business_agent
    ), patch(
        "maf.runner._af_run_node", AsyncMock(return_value=None)
    ), patch(
        "maf.runner._decide_after_validate", lambda *args, **kwargs: ("compose", None, "forced", 0.0)
    ), patch(
        "maf.runner.tool_dda_prepare", _fake_dda
    ), patch(
        "maf.runner.tool_rag_search", _fake_rag
    ), patch(
        "maf.runner.tool_compose_bundle", _fake_compose_bundle
    ):
        res = await run_with_maf(run_id="r-maf", session_id="s-maf", brief=HOSPITAL_BRIEF, settings=_S(), db=object())

    assert res.ok
    assert isinstance(res.final_state, dict)
    return list(res.final_state.get("stories") or [])


def test_phase10_parity_old_vs_maf_metrics_within_bounds():
    """Phase 10 parity check (semantic-only).

    Viva note:
    - Strict byte/hash parity is not expected when a live LLM is involved.
    - The goal is bounded/semantic parity: shapes, counts, and coverage-like metrics remain within limits.
    """
    old_stories = asyncio.run(_run_old_pipeline())
    maf_stories = asyncio.run(_run_maf_pipeline())

    assert abs(len(old_stories) - len(maf_stories)) <= 2

    old_j = extract_journeys(old_stories)
    maf_j = extract_journeys(maf_stories)

    assert len(maf_j) >= len(old_j)

    for s in old_stories:
        ok, reason = validate_story_shape(s)
        assert ok, reason

    for s in maf_stories:
        ok, reason = validate_story_shape(s)
        assert ok, reason
