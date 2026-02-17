"""Phase 10: Export golden + replay evidence packs.

Creates two folders on disk for a single run_id:

- data/evidence/<run_id>/golden/
  - manifest.json
  - checksums.txt
  - trace.jsonl
  - stories.json
  - quality_report.json

- data/evidence/<run_id>/replay/
  - replay_response.json           (response from POST /maf/replay/{run_id})
  - manifest.json                  (re-downloaded after replay)
  - checksums.txt                  (re-downloaded after replay)

Prereqs (same as golden script):
- API running locally (default: http://127.0.0.1:8000)
- API started with USE_MAF=1
- DB configured and migrations applied
- Storage configured so signed URLs work (Supabase env vars)

Run:
  cd apps/api
  .\.venv\Scripts\python.exe scripts/phase10/export_evidence_packs.py

Optional (use existing run/session):
  .\.venv\Scripts\python.exe scripts/phase10/export_evidence_packs.py --run-id <RUN_ID> --session-id <SESSION_ID>
"""

from __future__ import annotations

import argparse
import json
import os
import time
import uuid
from pathlib import Path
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


def _wait_for_artifacts(*, base_url: str, session_id: str, timeout_s: int = 60) -> list[dict[str, Any]]:
    info_url = f"{base_url.rstrip('/')}/download/{session_id}/info"
    deadline = time.time() + timeout_s

    while time.time() < deadline:
        info = _get_json(info_url)
        data = info.get("data") if isinstance(info, dict) else None
        if isinstance(data, dict):
            artifacts = data.get("artifacts")
            if isinstance(artifacts, list) and artifacts:
                # Only return dict entries
                return [a for a in artifacts if isinstance(a, dict)]
        time.sleep(1)

    return []


def _by_name(artifacts: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for a in artifacts:
        name = a.get("name")
        if isinstance(name, str) and name:
            out[name] = a
    return out


def _write_file(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def _download_named(artifacts_by_name: dict[str, dict[str, Any]], *, name: str) -> bytes:
    rec = artifacts_by_name.get(name)
    if not rec:
        raise RuntimeError(f"Missing artifact '{name}' in /download/{{session}}/info")
    url = rec.get("url")
    if not isinstance(url, str) or not url:
        raise RuntimeError(f"Artifact '{name}' has no signed URL (storage not configured?)")
    return _download_bytes(url)


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--base-url", default="http://127.0.0.1:8000")
    p.add_argument("--run-id", default=None)
    p.add_argument("--session-id", default=None)
    p.add_argument("--timeout", type=int, default=90)
    p.add_argument(
        "--out-dir",
        default=None,
        help="Output directory root for evidence packs (default: apps/data/evidence)",
    )
    args = p.parse_args()

    base_url = str(args.base_url)

    run_id = str(args.run_id or "").strip() or str(uuid.uuid4())
    session_id = str(args.session_id or "").strip() or str(uuid.uuid4())

    if not args.run_id or not args.session_id:
        hello_url = f"{base_url.rstrip('/')}/maf/hello"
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
            print("Unexpected /maf/hello response:")
            print(resp)
            return 2

        run_id = str(data.get("run_id") or run_id)
        session_id = str(data.get("session_id") or session_id)

    print("run_id:", run_id)
    print("session_id:", session_id)

    # ------------------------------------------------------------------
    # Golden evidence pack
    # ------------------------------------------------------------------
    artifacts = _wait_for_artifacts(base_url=base_url, session_id=session_id, timeout_s=int(args.timeout))
    if not artifacts:
        print("No artifacts returned by /download/{session_id}/info")
        print("This usually means storage is not configured for signed URLs.")
        return 3

    byname = _by_name(artifacts)

    default_root = Path(__file__).resolve().parents[3] / "data" / "evidence"
    out_root = Path(str(args.out_dir)).expanduser() if args.out_dir else default_root
    evidence_root = out_root / run_id
    golden_dir = evidence_root / "golden"

    golden_files = [
        "manifest.json",
        "checksums.txt",
        "trace.jsonl",
        "stories.json",
        "quality_report.json",
    ]

    for fname in golden_files:
        data = _download_named(byname, name=fname)
        _write_file(golden_dir / fname, data)

    # ------------------------------------------------------------------
    # Replay evidence pack
    # ------------------------------------------------------------------
    replay_url = f"{base_url.rstrip('/')}/maf/replay/{run_id}"
    print(f"POST {replay_url}")
    replay_resp = _post_json(replay_url, {})

    replay_dir = evidence_root / "replay"
    _write_file(replay_dir / "replay_response.json", json.dumps(replay_resp, ensure_ascii=False, indent=2).encode("utf-8"))

    # Fetch fresh signed URLs (manifest/checksums are overwritten via upsert)
    artifacts2 = _wait_for_artifacts(base_url=base_url, session_id=session_id, timeout_s=int(args.timeout))
    if not artifacts2:
        print("No artifacts returned after replay; cannot export replay manifest/checksums")
        return 4

    byname2 = _by_name(artifacts2)
    for fname in ["manifest.json", "checksums.txt"]:
        data = _download_named(byname2, name=fname)
        _write_file(replay_dir / fname, data)

    print("Evidence packs written to:")
    print(str(evidence_root))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
