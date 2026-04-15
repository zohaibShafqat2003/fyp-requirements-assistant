from __future__ import annotations

import asyncio
from unittest.mock import patch

from maf.runner import MafRunResult


class _FakeDB:
    def close(self):
        return None


class _Latest:
    run_id = "run-benchmark-resume"
    session_id = "sess-benchmark-resume"
    node_id = "Business_Analyze"
    idx = 5
    af_checkpoint_id = "afcp:bench:Business_Analyze:5"
    af_state_sha256 = "abc123"


async def _fake_run_with_maf(*, run_id, session_id, brief, settings, db):
    return MafRunResult(
        ok=True,
        run_id=run_id,
        latest_checkpoint_node_id="Compose",
        note="resumed",
    )


def test_benchmark_resume_works_from_latest_checkpoint():
    import routers.maf as maf_router

    with patch.object(maf_router, "_get_db", lambda: _FakeDB()), patch.object(
        maf_router, "get_latest_checkpoint", lambda db, run_id: _Latest()
    ), patch.object(
        maf_router, "run_with_maf", _fake_run_with_maf
    ), patch.object(
        maf_router.settings, "USE_MAF", True, create=True
    ):
        resp = asyncio.run(maf_router.maf_resume_run("run-benchmark-resume"))

    assert resp.ok is True
    assert resp.data["run_id"] == "run-benchmark-resume"
    assert resp.data["resumed_from"] == "Business_Analyze"
    assert resp.data["latest_checkpoint_node_id"] == "Compose"


def test_benchmark_resume_works_after_crash_marker(monkeypatch):
    import routers.maf as maf_router

    # Sprint 0 crash simulation policy: crash after Business_Analyze, then resume.
    monkeypatch.setenv("CRASH_AFTER_NODE", "Business_Analyze")

    with patch.object(maf_router, "_get_db", lambda: _FakeDB()), patch.object(
        maf_router, "get_latest_checkpoint", lambda db, run_id: _Latest()
    ), patch.object(
        maf_router, "run_with_maf", _fake_run_with_maf
    ), patch.object(
        maf_router.settings, "USE_MAF", True, create=True
    ):
        resp = asyncio.run(maf_router.maf_resume_run("run-benchmark-resume"))

    assert resp.ok is True
    assert resp.data["resumed_from"] == "Business_Analyze"
