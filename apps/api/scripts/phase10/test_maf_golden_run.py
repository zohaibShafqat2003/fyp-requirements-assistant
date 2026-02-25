"""Phase 10: Golden run script (viva-ready).

Runs a fixed-seed MAF run, then downloads/validates manifest + checksums.

Prereqs:
- API running locally (default: http://127.0.0.1:8000)
- API started with USE_MAF=1
- DB configured and migrations applied
- Storage configured so signed URLs work (Supabase env vars)

Run:
  cd apps/api
  .\.venv\Scripts\python.exe scripts/phase10/test_maf_golden_run.py

Optional:
  .\.venv\Scripts\python.exe scripts/phase10/test_maf_golden_run.py --base-url http://127.0.0.1:8000
"""

from __future__ import annotations

import argparse
import hashlib
import json
import time
import uuid
from typing import Any
from urllib.request import Request, urlopen


GOLDEN_CONFIG = {
    "provider": "gemini",
    "model_id": "gemini-2.0-flash",
    "temperature": 0.1,
    "seed": 1234,
}

GOLDEN_BRIEF = {
    "title": "Hospital Management System",
    "scope": "Manage appointments, patient records, billing, lab requests, and staff workflows.",
    "constraints": [
        "Role-based access control",
        "Audit logging for critical actions",
        "PII handling and privacy safeguards",
    ],
    "domain_hint": "hospital",
}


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


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--base-url", default="http://127.0.0.1:8000")
    args = p.parse_args()

    run_id = str(uuid.uuid4())
    session_id = str(uuid.uuid4())

    hello_url = f"{args.base_url.rstrip('/')}/maf/hello"
    print(f"POST {hello_url}")

    resp = _post_json(
        hello_url,
        {
            "run_id": run_id,
            "session_id": session_id,
            "brief": {**GOLDEN_BRIEF, "run_config": GOLDEN_CONFIG},
        },
    )

    data = resp.get("data") if isinstance(resp, dict) else None
    if not isinstance(data, dict):
        print("Unexpected response:")
        print(resp)
        return 2

    print("run_id:", data.get("run_id"))
    print("session_id:", data.get("session_id"))

    # Fetch run info to find signed URLs
    info_url = f"{args.base_url.rstrip('/')}/download/{session_id}/info"

    artifact_list = None
    for _ in range(30):
        info = _get_json(info_url)
        info_data = info.get("data") if isinstance(info, dict) else None
        if isinstance(info_data, dict):
            artifact_list = info_data.get("artifacts")
            if isinstance(artifact_list, list) and artifact_list:
                break
        time.sleep(1)

    if not isinstance(artifact_list, list) or not artifact_list:
        print("No artifacts found via /download/{session}/info")
        print("This usually means storage is not configured for signed URLs.")
        return 3

    by_name = {str(a.get("name")): a for a in artifact_list if isinstance(a, dict) and a.get("name")}

    if "manifest.json" not in by_name or "checksums.txt" not in by_name:
        print("Missing manifest.json or checksums.txt in artifacts list")
        print("Have:", sorted(by_name.keys())[:20])
        return 4

    manifest_bytes = _download_bytes(str(by_name["manifest.json"]["url"]))
    checksums_bytes = _download_bytes(str(by_name["checksums.txt"]["url"]))

    manifest = json.loads(manifest_bytes.decode("utf-8"))
    print("manifest.schema_version:", manifest.get("schema_version"))
    print("manifest.rag_manifest_hash:", manifest.get("rag_manifest_hash"))
    print("manifest.workflow_version:", manifest.get("workflow_version"))
    print("manifest.prompts_version:", manifest.get("prompts_version"))
    print("manifest.rules_version:", manifest.get("rules_version"))
    print("manifest.run_config:", manifest.get("run_config"))

    # Verify checksums for artifacts we can download
    lines = [ln.strip() for ln in checksums_bytes.decode("utf-8").splitlines() if ln.strip()]
    checks = {}
    for ln in lines:
        if "  " in ln:
            h, name = ln.split("  ", 1)
            checks[name] = h

    verified = 0
    missing = 0
    mismatched = 0

    for name, expected in sorted(checks.items()):
        rec = by_name.get(name)
        if not rec or not rec.get("url"):
            missing += 1
            continue
        data = _download_bytes(str(rec["url"]))
        actual = _sha256(data)
        if actual != expected:
            mismatched += 1
        else:
            verified += 1

    print(f"checksums: verified={verified}, missing_urls={missing}, mismatched={mismatched}")
    if mismatched:
        return 5

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
