# apps/api/tests/test_maf_hello_endpoint.py
"""Integration-ish tests for the Phase 3 MAF hello endpoint.

These tests avoid DB usage by stubbing the MAF runner.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Add apps/api to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from fastapi.testclient import TestClient

from main import app


client = TestClient(app)


def test_maf_hello_accepts_missing_body(monkeypatch):
    """POST /maf/hello should accept an empty/missing JSON body."""
    import routers.maf as maf_router
    from maf.runner import MafRunResult

    monkeypatch.setattr(maf_router.settings, "USE_MAF", True, raising=False)

    calls: dict[str, object] = {}

    async def fake_run_with_maf(*, run_id: str, session_id: str, brief: dict, settings):
        calls["run_id"] = run_id
        calls["session_id"] = session_id
        calls["brief"] = brief
        return MafRunResult(
            ok=True,
            run_id=run_id,
            latest_checkpoint_node_id="Compose",
            final_state={"notes": ["hello", "hello world"]},
        )

    monkeypatch.setattr(maf_router, "run_with_maf", fake_run_with_maf)

    resp = client.post("/maf/hello")
    assert resp.status_code == 200

    body = resp.json()
    assert body["ok"] is True
    assert body["data"]["latest_checkpoint_node_id"] == "Compose"
    assert body["data"]["final_notes"] == ["hello", "hello world"]
    assert body["data"]["run_id"] == calls["run_id"]
    assert body["data"]["session_id"] == calls["session_id"]
    assert calls["brief"] == {}
