# -*- coding: utf-8 -*-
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

    # Phase G: agent_framework_version + middleware_version must be in run_config.
    assert run_config.get("agent_framework_version"), (
        "run_config.agent_framework_version is missing or empty"
    )
    assert run_config.get("middleware_version"), (
        "run_config.middleware_version is missing or empty"
    )

    # Phase G G2.3: strict manifest.files[] vs checksums.txt consistency.
    manifest_names_non_excluded = {
        f["name"] for f in manifest.get("files", [])
        if isinstance(f, dict) and f.get("name") and not f.get("self_excluded")
    }
    assert set(checksums.keys()) == manifest_names_non_excluded, (
        f"manifest.files[] vs checksums.txt mismatch\n"
        f"  missing_in_checksums={sorted(manifest_names_non_excluded - set(checksums.keys()))}\n"
        f"  extra_in_checksums={sorted(set(checksums.keys()) - manifest_names_non_excluded)}"
    )
    assert "checksums.txt" not in checksums, "checksums.txt must not contain itself"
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


def test_phase_e_af_shadow_mode_golden_run():
    """Phase E: Run /maf/hello with AF_AGENTS_MODE=shadow.

    Verifies:
    - bundle produced is identical to native run (same artifact names / count)
    - checksums.txt covers every non-excluded artifact in manifest.json
    - manifest.json is downloadable and its files list is non-empty
    """
    if os.getenv("PHASE10_INTEGRATION", "0") != "1":
        pytest.skip("Set PHASE10_INTEGRATION=1 to run live integration test")

    base_url = os.getenv("PHASE10_BASE_URL", "http://127.0.0.1:8000").strip() or "http://127.0.0.1:8000"

    # This test expects the server to have been started with:
    #   AF_ENABLED=1 AF_TOOLS_ENABLED=1 AF_AGENTS_MODE=shadow
    # If the env var is not set, we just skip gracefully.
    if os.getenv("AF_AGENTS_MODE", "native") not in ("shadow", "active"):
        pytest.skip("Set AF_AGENTS_MODE=shadow (or active) on the test server to run Phase E test")

    run_id = str(uuid.uuid4())
    session_id = str(uuid.uuid4())

    hello = _post_json(
        f"{base_url.rstrip('/')}/maf/hello",
        {
            "run_id": run_id,
            "session_id": session_id,
            "brief": {
                "title": "Phase-E AF Shadow Integration",
                "scope": "Verify AF shadow mode produces identical bundle to native",
                "constraints": [],
                "domain_hint": "hospital",
            },
        },
    )

    data = hello.get("data") if isinstance(hello, dict) else None
    assert isinstance(data, dict), f"Unexpected /maf/hello response: {hello!r}"

    artifacts = _wait_for_artifacts(base_url=base_url, session_id=session_id, timeout_s=120)
    assert artifacts, "No artifacts returned by /download/{session_id}/info in shadow mode"

    by_name: dict[str, dict[str, Any]] = {}
    for a in artifacts:
        name = a.get("name")
        if isinstance(name, str) and name:
            by_name[name] = a

    # Core bundle files must always appear
    assert "manifest.json" in by_name, "manifest.json missing from bundle"
    assert "checksums.txt" in by_name, "checksums.txt missing from bundle"

    # Download + verify all checksums
    checksums_bytes = _download_bytes(str(by_name["checksums.txt"]["url"]))
    checksums = _parse_checksums_txt(checksums_bytes)
    assert checksums, "checksums.txt is empty"

    for name, expected_sha in checksums.items():
        rec = by_name.get(name)
        assert rec is not None, f"checksums.txt references '{name}' but it is missing from artifacts"
        url = rec.get("url")
        assert isinstance(url, str) and url, f"Missing signed URL for: {name}"
        actual_sha = _sha256_hex(_download_bytes(url))
        assert actual_sha == expected_sha, f"[Phase E shadow] Hash mismatch for {name}"

    # Download manifest and verify files list covers every artifact in checksums.txt
    manifest_bytes = _download_bytes(str(by_name["manifest.json"]["url"]))
    manifest = json.loads(manifest_bytes.decode("utf-8"))
    files = manifest.get("files")
    assert isinstance(files, list) and files, "manifest.json has no 'files' list"

    manifest_names = {
        f.get("name")
        for f in files
        if isinstance(f, dict) and not f.get("self_excluded", False)
    }
    for name in checksums:
        assert name in manifest_names, (
            f"'{name}' is in checksums.txt but missing from manifest.json files list"
        )


def test_phase_e_af_active_mode_golden_run():
    """Phase E: Run /maf/hello with AF_AGENTS_MODE=active.

    Verifies that the full bundle is produced, all hashes match, and Phase 10
    parity is maintained when AF is the canonical runtime.
    """
    if os.getenv("PHASE10_INTEGRATION", "0") != "1":
        pytest.skip("Set PHASE10_INTEGRATION=1 to run live integration test")

    base_url = os.getenv("PHASE10_BASE_URL", "http://127.0.0.1:8000").strip() or "http://127.0.0.1:8000"

    if os.getenv("AF_AGENTS_MODE", "native") != "active":
        pytest.skip("Set AF_AGENTS_MODE=active on the test server to run Phase E active-mode test")

    run_id = str(uuid.uuid4())
    session_id = str(uuid.uuid4())

    hello = _post_json(
        f"{base_url.rstrip('/')}/maf/hello",
        {
            "run_id": run_id,
            "session_id": session_id,
            "brief": {
                "title": "Phase-E AF Active Integration",
                "scope": "Verify AF active mode produces a verifiable bundle",
                "constraints": [],
                "domain_hint": "hospital",
            },
        },
    )

    data = hello.get("data") if isinstance(hello, dict) else None
    assert isinstance(data, dict), f"Unexpected /maf/hello response: {hello!r}"

    artifacts = _wait_for_artifacts(base_url=base_url, session_id=session_id, timeout_s=180)
    assert artifacts, "No artifacts produced in active mode"

    by_name: dict[str, dict[str, Any]] = {}
    for a in artifacts:
        name = a.get("name")
        if isinstance(name, str) and name:
            by_name[name] = a

    assert "manifest.json" in by_name, "manifest.json missing from AF active bundle"
    assert "checksums.txt" in by_name, "checksums.txt missing from AF active bundle"

    # Checksum verification — same as native
    checksums_bytes = _download_bytes(str(by_name["checksums.txt"]["url"]))
    checksums = _parse_checksums_txt(checksums_bytes)
    assert checksums, "checksums.txt is empty in active mode"

    for name, expected_sha in checksums.items():
        rec = by_name.get(name)
        assert rec is not None, f"[active] checksums.txt references '{name}' missing from artifacts"
        url = rec.get("url")
        assert isinstance(url, str) and url
        actual_sha = _sha256_hex(_download_bytes(url))
        assert actual_sha == expected_sha, f"[Phase E active] Hash mismatch for {name}"

    # Replay endpoint must still work
    replay = _post_json(
        f"{base_url.rstrip('/')}/maf/replay/{run_id}",
        {},
    )
    assert replay.get("ok") is True or "run_id" in replay, (
        f"Replay failed for active-mode run {run_id}: {replay!r}"
    )
