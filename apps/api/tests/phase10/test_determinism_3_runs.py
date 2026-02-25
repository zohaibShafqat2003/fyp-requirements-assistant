from __future__ import annotations

import asyncio
import uuid
from unittest.mock import patch

from tests.phase10._harness import HOSPITAL_BRIEF, canonical_json_digest


def test_phase10_determinism_same_brief_three_runs_same_digests():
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
            "domain_pack": {"domain": "Hospital Management", "ontology_ref": "hospital-v1", "journey": "appointments"},
            "agent_kit": {"domain_pack": {"domain": "Hospital Management"}, "agents": [{"role": "Doctor"}], "policies": [], "routing_hints": {}, "version": 1},
            "counts": {"agents": 1},
        }

    async def _fake_rag(*, db, session_id: str, run_id: str, node_id: str, domain: str, query: str, k: int, pinned_manifest_hash=None):
        return {
            "hits": [
                {"id": "hit-1", "score": 0.9, "source": "test", "title": "Example"},
                {"id": "hit-2", "score": 0.8, "source": "test", "title": "Example2"},
            ],
            "pins": {"rag_manifest_hash": "a" * 64},
            "counts": {"hits": 2},
        }

    async def _fake_compose_bundle(*, db, session_id: str, run_id: str, node_id: str, state: dict):
        stories = list(state.get("stories") or [])
        quality = state.get("quality_report") or {}
        gaps = state.get("gap_report") or {}
        manifest = {
            "schema_version": "bundle-manifest/v2",
            "run_id": run_id,
            "session_id": session_id,
            "rag_manifest_hash": ((state.get("pins") or {}).get("rag_manifest_hash") or "a" * 64),
            "workflow_version": "w" * 64,
            "prompts_version": "p" * 64,
            "rules_version": "r" * 64,
            "run_config": {"seed": 1234, "temperature": 0.1, "provider": "fake", "model_id": "fake-model"},
            "files": [],
        }
        return {
            "artifacts": [
                {"kind": "stories_json", "filename": "stories.json", "sha256": "b" * 64, "storage_key": f"{run_id}/stories.json"},
                {"kind": "quality_report_json", "filename": "quality_report.json", "sha256": "c" * 64, "storage_key": f"{run_id}/quality_report.json"},
                {"kind": "gap_report_json", "filename": "gap_report.json", "sha256": "d" * 64, "storage_key": f"{run_id}/gap_report.json"},
                {"kind": "manifest_json", "filename": "manifest.json", "sha256": "e" * 64, "storage_key": f"{run_id}/manifest.json"},
            ],
            "counts": {"artifacts": 4, "stories": len(stories)},
            "pins": state.get("pins") or {},
            "storage_errors": [],
            "_snapshot": {
                "stories": stories,
                "quality": quality,
                "gaps": gaps,
                "manifest": manifest,
            },
        }

    class _Ckpt:
        def __init__(self, node_id: str):
            self.node_id = node_id

    def _fake_save_checkpoint(db, *, run_id: str, session_id: str, node_id: str, state: dict):
        return _Ckpt(node_id)

    async def _run() -> list[dict[str, str]]:
        digests: list[dict[str, str]] = []
        with (
            patch("maf.runner.emit_run_event", _noop_emit_run_event),
            patch("maf.runner.emit_trace", _noop_emit_trace),
            patch("orchestrator.trace.persist_trace_event", _noop_persist_trace_event),
            patch("validate.dedupe._get_embed_model", lambda: None),
            patch("maf.runner._ensure_session_and_run_exist", lambda *args, **kwargs: None),
            patch("maf.runner.get_latest_checkpoint", lambda *args, **kwargs: None),
            patch("maf.runner.save_checkpoint", _fake_save_checkpoint),
            patch("maf.runner.tool_dda_prepare", _fake_dda),
            patch("maf.runner.tool_rag_search", _fake_rag),
            patch("maf.runner.tool_compose_bundle", _fake_compose_bundle),
        ):
            for i in range(3):
                run_id = f"r-maf-{uuid.uuid4()}"
                session_id = f"s-maf-{uuid.uuid4()}"
                res = await run_with_maf(
                    run_id=run_id,
                    session_id=session_id,
                    brief=HOSPITAL_BRIEF,
                    settings=_S(),
                    db=object(),
                )
                assert res.ok

                state = res.final_state or {}
                # Determinism proof: stable digest of the core JSON outputs.
                digests.append(
                    {
                        "stories": canonical_json_digest(state.get("stories") or []),
                        "quality": canonical_json_digest(state.get("quality_report") or {}),
                        "gaps": canonical_json_digest(state.get("gap_report") or {}),
                        "pins": canonical_json_digest(state.get("pins") or {}),
                    }
                )
        return digests

    digests = asyncio.run(_run())
    assert digests[0] == digests[1] == digests[2]
