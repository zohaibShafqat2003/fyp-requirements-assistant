from __future__ import annotations

import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

# Ensure imports resolve when tests are run from repo root.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from main import app


def _load_benchmark_brief() -> dict:
    fixture_path = Path(__file__).resolve().parents[1] / "benchmarks" / "university_management_benchmark.json"
    return json.loads(fixture_path.read_text(encoding="utf-8"))


class _FakeDB:
    def close(self) -> None:
        return None


class _DummyTask:
    def cancel(self) -> None:
        return None


def test_benchmark_run_starts_and_returns_ids(monkeypatch):
    import maf.runner as maf_runner
    import routers.maf as maf_router

    client = TestClient(app)
    brief = _load_benchmark_brief()

    monkeypatch.setattr(maf_router.settings, "USE_MAF", True, raising=False)
    monkeypatch.setattr(maf_router, "_get_db", lambda: _FakeDB())
    monkeypatch.setattr(maf_runner, "_ensure_session_and_run_exist", lambda *args, **kwargs: None)

    # Prevent test-time background scheduling side effects.
    def _fake_create_task(coro):
        coro.close()
        return _DummyTask()

    monkeypatch.setattr(maf_router.asyncio, "create_task", _fake_create_task)

    resp = client.post(
        "/maf/hello",
        json={
            "run_id": "sprint0-run-start",
            "session_id": "sprint0-session-start",
            "brief": brief,
        },
    )

    assert resp.status_code == 200
    body = resp.json()
    assert body["ok"] is True
    assert body["data"]["run_id"] == "sprint0-run-start"
    assert body["data"]["session_id"] == "sprint0-session-start"
