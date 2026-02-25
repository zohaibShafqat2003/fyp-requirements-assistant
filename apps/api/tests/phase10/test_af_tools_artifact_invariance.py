from __future__ import annotations

import asyncio
import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class _Evt:
    idx: int
    ts: datetime
    agent: str
    type: str
    data_json: dict[str, Any]
    tool_calls: list[dict[str, Any]] | None = None
    latency_ms: int | None = None
    node_id: str | None = None


class _FakeDB:
    def __init__(self, *, config_json: dict[str, Any] | None = None):
        self._config_json = dict(config_json or {})

    def get(self, model: Any, key: Any) -> Any:
        # Compose only needs RunDB.config_json + optional provenance fields.
        class _Run:
            config_json = self._config_json
            rag_manifest_hash = None
            prompts_hash = None
            bundle_version = 1
            rules_version = None
            glossary_version = None
            index_version = None
            prompts_hash = None
            prompts_version = None
            config_fingerprint = None

        return _Run()


def test_phase10_af_tool_events_do_not_change_non_trace_artifacts_bytes():
    from unittest.mock import patch

    from maf.tools.compose import _compose_bundle_impl

    run_id = "r-test"
    session_id = "s-test"
    node_id = "compose"

    state = {
        "brief": {"title": "T", "scope": "S", "constraints": [], "run_config": {"seed": 1234, "temperature": 0.1, "provider": "fake", "model_id": "fake"}},
        "domain_pack": {
            "domain": "Hospital Management",
            "confidence": 1.0,
            "rationale": "test",
            "evidence": [],
            "journey": "appointments",
            "ontology_ref": "hospital-v1",
            "version": 1,
        },
        "context_pack": {"domain": "hospital", "main_goals": ["g1"], "key_personas": ["p1"], "core_journeys": ["j1"], "risks": [], "assumptions": [], "version": 1},
        "stories": [
            {
                "id": "S-1",
                "journey": "appointments",
                "persona": "patient",
                "title": "Book an appointment",
                "story": "As a patient, I want to book an appointment so that I can see a doctor.",
                "objective": "Allow patients to schedule appointments",
                "flow": ["Open booking", "Choose doctor", "Pick time", "Confirm"],
                "ac": ["Patient can choose a doctor", "Patient can pick an available time"],
                "tags": ["booking"],
                "links": {},
                "linked_nfr_ids": [],
            },
        ],
        "quality_report": {
            "story_scores": [],
            "global_summary": {
                "avg_invest": 1.0,
                "avg_iso": 1.0,
                "status": "warn",
                "thresholds_met": False,
            },
            "ambiguity_findings": [],
            "recommendations": [],
        },
        "gap_report": {
            "dedupe": {"merges": [], "clusters": []},
            "coverage": {
                "summary": {
                    "journeys_covered": [],
                    "journeys_missing": [],
                    "roles_covered": [],
                    "roles_missing": [],
                    "nfr_categories_covered": [],
                    "nfr_categories_missing": [],
                },
                "gaps": [],
            },
        },
        "pins": {"rag_manifest_hash": "a" * 64},
        "best_effort": False,
        "iter_no": 0,
        "quality_score": 0.2,
        "quality_score_prev": 0.1,
    }

    ts = datetime(2025, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    base_events = [
        _Evt(idx=1, ts=ts, agent="maf", type="run_started", data_json={"run_id": run_id}, node_id="runner"),
        _Evt(idx=2, ts=ts, agent="maf", type="maf.step_started", data_json={"node_id": "dda_prepare"}, node_id="dda_prepare"),
    ]
    af_tool_events = [
        *base_events,
        _Evt(idx=3, ts=ts, agent="af", type="af.tool_started", data_json={"tool": "dda_prepare", "args_sha256": "b" * 64}, node_id="dda_prepare"),
        _Evt(idx=4, ts=ts, agent="af", type="af.tool_completed", data_json={"tool": "dda_prepare", "result_sha256": "c" * 64}, node_id="dda_prepare"),
    ]

    def _capture_store(target: dict[str, bytes]):
        def _store(*, db: Any, run_id: str, kind: str, filename: str, data: bytes, content_type: str):
            target[filename] = data
            return {
                "name": filename,
                "kind": kind,
                "storage_key": f"{run_id}/{filename}",
                "content_type": content_type,
                "bytes": len(data),
                "sha256": _sha256(data),
            }

        return _store

    async def _compose_with_events(events: list[_Evt]) -> dict[str, bytes]:
        captured: dict[str, bytes] = {}
        db = _FakeDB()
        with (
            patch("maf.tools.compose.repo.get_trace_events", lambda _db, _run_id: events),
            patch("maf.tools.compose.store_artifact_bytes", _capture_store(captured)),
        ):
            await _compose_bundle_impl(
                db=db,
                session_id=session_id,
                run_id=run_id,
                node_id=node_id,
                state=state,
            )
        return captured

    base = asyncio.run(_compose_with_events(base_events))
    with_af = asyncio.run(_compose_with_events(af_tool_events))

    # Sanity: we produced the expected key artifacts.
    for name in ["stories.json", "stories.md", "srs.md", "trace.jsonl", "bundle.zip", "manifest.json", "checksums.txt"]:
        assert name in base
        assert name in with_af

    # AF tool trace events should only affect trace-derived artifacts.
    trace_derived = {"trace.jsonl", "bundle.zip", "manifest.json", "checksums.txt"}
    for filename, raw in base.items():
        if filename in trace_derived:
            continue
        assert raw == with_af[filename]

    # Manifest diffs should be confined to the file entries that are downstream of trace.
    mf0 = json.loads(base["manifest.json"].decode("utf-8"))
    mf1 = json.loads(with_af["manifest.json"].decode("utf-8"))

    def _strip_trace_derived_files(mf: dict[str, Any]) -> dict[str, Any]:
        mf = json.loads(json.dumps(mf))
        # Manifest generation sets generated_at_utc using wall-clock time; exclude from comparisons.
        mf.pop("generated_at_utc", None)
        files = list(mf.get("files") or [])
        mf["files"] = [f for f in files if str(f.get("name")) not in trace_derived]
        return mf

    assert _strip_trace_derived_files(mf0) == _strip_trace_derived_files(mf1)
