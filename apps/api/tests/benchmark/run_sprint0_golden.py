from __future__ import annotations

import json
import os
import sys
import time
import urllib.request
from pathlib import Path
from urllib.error import HTTPError, URLError


ROOT = Path(__file__).resolve().parents[4]
BRIEF_PATH = ROOT / "apps" / "api" / "tests" / "benchmarks" / "hospital_management_benchmark_edition.json"
OUTPUT_PATH = ROOT / "docs" / "debug" / "SPRINT0_GOLDEN_RUN.generated.json"


def _post_json(url: str, payload: dict) -> dict:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _get_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"Accept": "application/json"}, method="GET")
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _wait_for_artifacts(base_url: str, session_id: str, timeout_s: int = 180) -> list[dict]:
    deadline = time.time() + timeout_s
    info_url = f"{base_url.rstrip('/')}/download/{session_id}/info"
    while time.time() < deadline:
        info = _get_json(info_url)
        data = info.get("data") if isinstance(info, dict) else None
        artifacts = data.get("artifacts") if isinstance(data, dict) else None
        if isinstance(artifacts, list) and artifacts:
            return [a for a in artifacts if isinstance(a, dict)]
        time.sleep(2)
    return []


def main() -> int:
    base_url = os.getenv("SPRINT0_BASE_URL", "http://127.0.0.1:8000")

    if not BRIEF_PATH.exists():
        print(f"Missing benchmark brief: {BRIEF_PATH}")
        return 2

    brief_payload = json.loads(BRIEF_PATH.read_text(encoding="utf-8"))
    if isinstance(brief_payload, dict) and ("rich_brief" in brief_payload or "brief" in brief_payload):
        request_payload = brief_payload
    else:
        request_payload = {"brief": brief_payload}

    try:
        hello = _post_json(f"{base_url.rstrip('/')}/maf/hello", request_payload)
    except (HTTPError, URLError) as exc:
        print(f"Failed to call /maf/hello: {exc}")
        print("Start API first, then run this script again.")
        return 3

    data = hello.get("data") if isinstance(hello, dict) else None
    if not isinstance(data, dict):
        print(f"Unexpected /maf/hello response: {hello!r}")
        return 4

    run_id = data.get("run_id")
    session_id = data.get("session_id")
    if not isinstance(run_id, str) or not isinstance(session_id, str):
        print(f"Invalid run identifiers: {data!r}")
        return 5

    artifacts = _wait_for_artifacts(base_url=base_url, session_id=session_id)

    record = {
        "base_url": base_url,
        "benchmark_brief": str(BRIEF_PATH.relative_to(ROOT)).replace("\\", "/"),
        "run_id": run_id,
        "session_id": session_id,
        "artifacts": artifacts,
        "artifact_count": len(artifacts),
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(record, indent=2), encoding="utf-8")

    print(f"Golden run started: run_id={run_id} session_id={session_id}")
    print(f"Artifacts discovered: {len(artifacts)}")
    print(f"Saved record: {OUTPUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
