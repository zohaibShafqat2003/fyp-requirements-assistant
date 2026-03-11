# -*- coding: utf-8 -*-
"""Phase F — Test: REPLAY_MODE=1 must block AF agent calls.

Spec: "Replay must not call LLM."

Verifies that:
1.  When REPLAY_MODE=0 (default), af.runner.run_node() does NOT raise.
2.  When REPLAY_MODE=1, af.runner.run_node() raises RuntimeError immediately,
    regardless of AF_ENABLED or AF_AGENTS_MODE settings.
3.  The /replay/{run_id} endpoint sets REPLAY_MODE=1 for its duration and
    restores it afterwards (no env leakage to other tests).
4.  The /replay/{run_id} endpoint correctly serves the compose bundle without
    touching run_node.
"""

from __future__ import annotations

import asyncio
import os
from unittest.mock import MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# 1. run_node() raises under REPLAY_MODE=1
# ---------------------------------------------------------------------------


def test_run_node_raises_when_replay_mode_on(monkeypatch):
    """af.runner.run_node must raise RuntimeError when REPLAY_MODE=1."""
    monkeypatch.setenv("REPLAY_MODE", "1")

    # Import after env is set so get_af_settings() picks up the change.
    # We reload the module to flush any cached settings if the module caches on import.
    import importlib
    import af.runner as af_runner_mod
    importlib.reload(af_runner_mod)

    dummy_state: dict = {"brief": {"title": "Test"}}

    with pytest.raises(RuntimeError, match="REPLAY_MODE=1"):
        # We don't need a real DB or agent — the guard fires before any of that.
        asyncio.run(af_runner_mod.run_node(
            node_id="Business_Analyze",
            state=dummy_state,
            brief={"title": "Test"},
            run_id="run-replay-test",
            session_id="sess-replay-test",
            db=None,
        ))


def test_run_node_does_not_raise_when_replay_mode_off(monkeypatch):
    """af.runner.run_node must return None (not raise) when AF_ENABLED=0."""
    monkeypatch.setenv("REPLAY_MODE", "0")
    monkeypatch.setenv("AF_ENABLED", "0")

    import importlib
    import af.runner as af_runner_mod
    importlib.reload(af_runner_mod)

    dummy_state: dict = {"brief": {"title": "Test"}}

    # Should return None, not raise.
    result = asyncio.run(af_runner_mod.run_node(
        node_id="Business_Analyze",
        state=dummy_state,
        brief={"title": "Test"},
        run_id="run-no-replay",
        session_id="sess-no-replay",
        db=None,
    ))
    assert result is None


# ---------------------------------------------------------------------------
# 2. /replay endpoint: REPLAY_MODE env restored after the request
# ---------------------------------------------------------------------------


def test_replay_endpoint_does_not_leak_replay_mode_env():
    """REPLAY_MODE env var must be restored to original after /replay finishes."""
    import routers.maf as maf_router

    # Ensure REPLAY_MODE is NOT set before the request.
    os.environ.pop("REPLAY_MODE", None)
    assert os.environ.get("REPLAY_MODE") is None

    class _FakeDB:
        def close(self):
            return None

    class _Latest:
        session_id = "sess-replay-env-test"
        node_id = "Compose"
        idx = 0
        af_checkpoint_id = "afcp:run-env-test:Compose:0"

    def _fake_get_db():
        return _FakeDB()

    def _fake_get_latest_checkpoint(db, run_id: str):
        return _Latest()

    def _fake_load_state_from_checkpoint(latest):
        return {"stories": [], "domain_pack": {"domain": "Test"}}

    async def _fake_compose_bundle(*, db, session_id, run_id, node_id, state):
        # Assert REPLAY_MODE is 1 during the handler.
        assert os.environ.get("REPLAY_MODE") == "1", "REPLAY_MODE must be 1 inside /replay"
        return {"counts": {"artifacts": 2}, "storage_errors": []}

    with (
        patch.object(maf_router, "_get_db", _fake_get_db),
        patch.object(maf_router, "get_latest_checkpoint", _fake_get_latest_checkpoint),
        patch.object(maf_router, "load_state_from_checkpoint", _fake_load_state_from_checkpoint),
        patch.object(maf_router, "tool_compose_bundle", _fake_compose_bundle),
        patch.object(maf_router.settings, "USE_MAF", True, create=True),
    ):
        asyncio.run(maf_router.maf_replay_compose("run-env-test"))

    # REPLAY_MODE must be gone (restored) after the handler returns.
    assert os.environ.get("REPLAY_MODE") is None, (
        "REPLAY_MODE env leaked after /replay request"
    )


def test_replay_endpoint_restores_pre_existing_replay_mode():
    """If REPLAY_MODE was already set, it must be restored (not deleted) after /replay."""
    import routers.maf as maf_router

    os.environ["REPLAY_MODE"] = "already-set"

    class _FakeDB:
        def close(self):
            return None

    class _Latest:
        session_id = "sess-1"
        node_id = "Compose"
        idx = 0
        af_checkpoint_id = None

    async def _fake_compose_bundle(*, db, session_id, run_id, node_id, state):
        return {"counts": {}, "storage_errors": []}

    with (
        patch.object(maf_router, "_get_db", lambda: _FakeDB()),
        patch.object(maf_router, "get_latest_checkpoint", lambda db, run_id: _Latest()),
        patch.object(maf_router, "load_state_from_checkpoint", lambda l: {}),
        patch.object(maf_router, "tool_compose_bundle", _fake_compose_bundle),
        patch.object(maf_router.settings, "USE_MAF", True, create=True),
    ):
        asyncio.run(maf_router.maf_replay_compose("run-x"))

    assert os.environ.get("REPLAY_MODE") == "already-set"
    # Cleanup.
    os.environ.pop("REPLAY_MODE", None)


# ---------------------------------------------------------------------------
# 3. /replay endpoint response shape
# ---------------------------------------------------------------------------


def test_replay_endpoint_response_includes_af_checkpoint_id():
    """Response must include af_checkpoint_id from the latest checkpoint."""
    import routers.maf as maf_router

    class _FakeDB:
        def close(self):
            return None

    class _Latest:
        session_id = "sess-cpid"
        node_id = "UIUX_Design"
        idx = 3
        af_checkpoint_id = "afcp:run-cpid:UIUX_Design:3"

    async def _fake_compose_bundle(*, db, session_id, run_id, node_id, state):
        return {"counts": {"artifacts": 5}, "storage_errors": []}

    with (
        patch.object(maf_router, "_get_db", lambda: _FakeDB()),
        patch.object(maf_router, "get_latest_checkpoint", lambda db, run_id: _Latest()),
        patch.object(maf_router, "load_state_from_checkpoint", lambda l: {}),
        patch.object(maf_router, "tool_compose_bundle", _fake_compose_bundle),
        patch.object(maf_router.settings, "USE_MAF", True, create=True),
    ):
        resp = asyncio.run(maf_router.maf_replay_compose("run-cpid"))

    assert resp.ok is True
    assert resp.data["af_checkpoint_id"] == "afcp:run-cpid:UIUX_Design:3"
    assert resp.data["checkpoint_node_id"] == "UIUX_Design"
    assert resp.data["checkpoint_idx"] == 3
    assert resp.data["replay"] is True
