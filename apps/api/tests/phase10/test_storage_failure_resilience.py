from __future__ import annotations

import asyncio
from unittest.mock import patch

import pytest


class _FakeDB:
    def get(self, *args, **kwargs):
        return None


def test_phase10_storage_failure_does_not_crash_compose_and_records_errors():
    """Unit-level resilience: tool_compose_bundle continues if one upload fails."""
    from maf.tools.compose import tool_compose_bundle

    async def _noop_tool_trace(*, db, session_id, run_id, node_id, tool_name, tool_args, input_summary, call, output_summary_fn):
        res = await call()
        return res

    # Fail only on bundle.zip upload.
    def _store_artifact_bytes(*, db, run_id: str, kind: str, filename: str, data: bytes, content_type: str):
        if filename == "bundle.zip":
            raise RuntimeError("boom")
        return {
            "name": filename,
            "kind": kind,
            "storage_key": f"{run_id}/{filename}",
            "content_type": content_type,
            "bytes": len(data),
            "sha256": "a" * 64,
        }

    state = {
        "brief": {"title": "T", "scope": "S", "constraints": []},
        "domain_pack": {"domain": "Hospital", "confidence": 1.0, "rationale": "x", "evidence": [], "journey": "core", "ontology_ref": "hospital-v1", "version": 1},
        "context_pack": {"domain": "Hospital", "main_goals": ["g"], "key_personas": ["Doctor"], "core_journeys": ["core"], "risks": [], "assumptions": [], "version": 1},
        "stories": [
            {
                "id": "story-001",
                "journey": "core",
                "persona": "Doctor",
                "title": "Core",
                "story": "As a Doctor, I want X so that Y.",
                "objective": "Z",
                "flow": ["Open"],
                "ac": ["ok"],
                "tags": [],
                "links": {},
                "linked_nfr_ids": [],
            }
        ],
        "quality_report": {"global_summary": {"avg_invest": 1, "avg_iso": 1, "status": "warn", "thresholds_met": False}, "story_scores": [], "ambiguity_findings": [], "recommendations": []},
        "gap_report": {"dedupe": {"merges": [], "clusters": []}, "coverage": {"summary": {}, "gaps": []}},
        "pins": {"rag_manifest_hash": "b" * 64},
    }

    with patch("maf.tools.compose.store_artifact_bytes", _store_artifact_bytes), patch(
        "maf.tools.compose.repo.get_trace_events", lambda *args, **kwargs: []
    ), patch(
        "maf.tools.compose.compute_workflow_version", lambda *args, **kwargs: "w" * 64
    ), patch("maf.tools.compose.tool_trace", _noop_tool_trace):
        out = asyncio.run(tool_compose_bundle(db=_FakeDB(), session_id="s", run_id="r", node_id="Compose", state=state))

    assert isinstance(out, dict)
    assert any(e.get("filename") == "bundle.zip" for e in (out.get("storage_errors") or []))
    # Should still return some artifacts (e.g. stories.json)
    assert isinstance(out.get("artifacts"), list)
