from __future__ import annotations

import hashlib
import json
import os
import time
import uuid
from typing import Any
from urllib.request import Request, urlopen

import pytest


def _get_json(url: str) -> dict[str, Any]:
    req = Request(url, headers={"Accept": "application/json"}, method="GET")
    with urlopen(req, timeout=120) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _post_json(url: str, payload: dict[str, Any]) -> dict[str, Any]:
    body = json.dumps(payload).encode("utf-8")
    req = Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    with urlopen(req, timeout=180) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _download_bytes(url: str) -> bytes:
    req = Request(url, headers={"Accept": "*/*"}, method="GET")
    with urlopen(req, timeout=180) as resp:
        return resp.read()


def _sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _parse_checksums_txt(data: bytes) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in data.decode("utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or "  " not in line:
            continue
        sha, name = line.split("  ", 1)
        sha = sha.strip()
        name = name.strip()
        if sha and name:
            out[name] = sha
    return out


def _wait_for_artifacts(*, base_url: str, session_id: str, timeout_s: int) -> list[dict[str, Any]]:
    info_url = f"{base_url.rstrip('/')}/download/{session_id}/info"
    deadline = time.time() + timeout_s

    while time.time() < deadline:
        info = _get_json(info_url)
        data = info.get("data") if isinstance(info, dict) else None
        if isinstance(data, dict):
            artifacts = data.get("artifacts")
            if isinstance(artifacts, list) and artifacts:
                return [a for a in artifacts if isinstance(a, dict)]
        time.sleep(1)

    return []
def test_phase10_golden_run_integration_download_hashes_and_pinned_run_config():
    """Integration-grade proof: hits FastAPI endpoints, downloads signed URLs, verifies hashes."""

    if os.getenv("PHASE10_INTEGRATION", "0") != "1":
        pytest.skip("Set PHASE10_INTEGRATION=1 to run live integration test")

    base_url = os.getenv("PHASE10_BASE_URL", "http://127.0.0.1:8000").strip() or "http://127.0.0.1:8000"

    run_id = str(uuid.uuid4())
    session_id = str(uuid.uuid4())

    # Intentionally omit brief.run_config to prove the system pins a non-null config even when LLM is disabled.
    hello = _post_json(
        f"{base_url.rstrip('/')}/maf/hello",
        {
            "run_id": run_id,
            "session_id": session_id,
            "brief": {
                "title": "Phase10 Integration",
                "scope": "Integration test run",
                "constraints": [],
                "domain_hint": "hospital",
            },
        },
    )

    data = hello.get("data") if isinstance(hello, dict) else None
    assert isinstance(data, dict)

    artifacts = _wait_for_artifacts(base_url=base_url, session_id=session_id, timeout_s=120)
    assert artifacts, "No artifacts returned by /download/{session_id}/info"

    by_name: dict[str, dict[str, Any]] = {}
    for a in artifacts:
        name = a.get("name")
        if isinstance(name, str) and name:
            by_name[name] = a

    assert "manifest.json" in by_name
    assert "checksums.txt" in by_name

    checksums_bytes = _download_bytes(str(by_name["checksums.txt"]["url"]))
    checksums = _parse_checksums_txt(checksums_bytes)

    # checksums.txt is self-excluded by design; manifest.json is expected to be present.
    assert "manifest.json" in checksums

    for name, expected_sha in checksums.items():
        rec = by_name.get(name)
        assert rec is not None, f"Missing artifact in /info for checksummed file: {name}"

        url = rec.get("url")
        assert isinstance(url, str) and url, f"Missing signed URL for: {name}"

        data_bytes = _download_bytes(url)
        actual_sha = _sha256_hex(data_bytes)
        assert actual_sha == expected_sha, f"Hash mismatch for {name}"

    # Validate manifest.run_config pinned
    manifest_bytes = _download_bytes(str(by_name["manifest.json"]["url"]))
    manifest = json.loads(manifest_bytes.decode("utf-8"))

    run_config = manifest.get("run_config")
    assert isinstance(run_config, dict)

    assert isinstance(run_config.get("provider"), str) and run_config.get("provider")
    assert isinstance(run_config.get("model_id"), str) and run_config.get("model_id")

    assert run_config.get("seed") is not None
    assert run_config.get("temperature") is not None

    # Manifest should be self-describing (includes meta files as self_excluded placeholders)
    files = manifest.get("files")
    assert isinstance(files, list)

    def _find(name: str) -> dict[str, Any] | None:
        for f in files:
            if isinstance(f, dict) and f.get("name") == name:
                return f
        return None

    mf = _find("manifest.json")
    cf = _find("checksums.txt")
    assert isinstance(mf, dict) and mf.get("self_excluded") is True
    assert isinstance(cf, dict) and cf.get("self_excluded") is True
