from __future__ import annotations

import asyncio
from unittest.mock import patch

import pytest


def test_phase10_replay_endpoint_composes_without_agent_calls():
    import routers.maf as maf_router

    class _FakeDB:
        def close(self):
            return None

    class _Latest:
        session_id = "sess-1"
        node_id = "Compose"
        idx = 0
        af_checkpoint_id = None

    def _fake_get_db():
        return _FakeDB()

    def _fake_get_latest_checkpoint(db, run_id: str):
        return _Latest()

    def _fake_load_state_from_checkpoint(latest):
        return {"stories": [], "domain_pack": {"domain": "Hospital"}}

    async def _fake_compose_bundle(*, db, session_id: str, run_id: str, node_id: str, state: dict):
        return {"counts": {"artifacts": 1}, "storage_errors": []}

    with patch.object(maf_router, "_get_db", _fake_get_db), patch.object(
        maf_router, "get_latest_checkpoint", _fake_get_latest_checkpoint
    ), patch.object(
        maf_router, "load_state_from_checkpoint", _fake_load_state_from_checkpoint
    ), patch.object(
        maf_router, "tool_compose_bundle", _fake_compose_bundle
    ), patch.object(maf_router.settings, "USE_MAF", True, create=True):
        resp = asyncio.run(maf_router.maf_replay_compose("run-1"))

    assert resp.ok is True
    assert resp.data["replay"] is True
    assert resp.data["run_id"] == "run-1"
