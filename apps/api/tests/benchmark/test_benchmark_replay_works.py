from __future__ import annotations

import asyncio
from unittest.mock import patch


def test_benchmark_replay_works_without_agent_calls():
    import routers.maf as maf_router

    class _FakeDB:
        def close(self):
            return None

    class _Latest:
        session_id = "sess-benchmark-replay"
        node_id = "Compose"
        idx = 10
        af_checkpoint_id = "afcp:bench:Compose:10"

    async def _fake_compose_bundle(*, db, session_id: str, run_id: str, node_id: str, state: dict):
        return {"counts": {"artifacts": 4}, "storage_errors": []}

    with patch.object(maf_router, "_get_db", lambda: _FakeDB()), patch.object(
        maf_router, "get_latest_checkpoint", lambda db, run_id: _Latest()
    ), patch.object(
        maf_router, "load_state_from_checkpoint", lambda latest: {"stories": []}
    ), patch.object(
        maf_router, "tool_compose_bundle", _fake_compose_bundle
    ), patch.object(
        maf_router.settings, "USE_MAF", True, create=True
    ):
        resp = asyncio.run(maf_router.maf_replay_compose("run-benchmark-replay"))

    assert resp.ok is True
    assert resp.data["replay"] is True
    assert resp.data["run_id"] == "run-benchmark-replay"
    assert resp.data["checkpoint_node_id"] == "Compose"
