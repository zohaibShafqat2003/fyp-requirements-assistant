from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
GENERATED = ROOT / "docs" / "debug" / "SPRINT0_GOLDEN_RUN.generated.json"


def _get_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"Accept": "application/json"}, method="GET")
    with urllib.request.urlopen(req, timeout=8) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _post_json(url: str) -> tuple[int, dict]:
    req = urllib.request.Request(
        url,
        data=b"{}",
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="ignore")
        try:
            payload = json.loads(body)
        except Exception:
            payload = {"raw": body}
        return exc.code, payload


def main() -> int:
    if not GENERATED.exists():
        print(f"Missing generated file: {GENERATED}")
        return 2

    data = json.loads(GENERATED.read_text(encoding="utf-8"))
    base_url = str(data.get("base_url") or "http://127.0.0.1:8000").rstrip("/")
    run_id = str(data["run_id"])
    session_id = str(data["session_id"])

    artifacts: list[dict] = []
    run_status = "unknown"
    for _ in range(75):
        try:
            info = _get_json(f"{base_url}/download/{session_id}/info")
            info_data = info.get("data") if isinstance(info, dict) else None
            if isinstance(info_data, dict):
                run_status = str(info_data.get("status") or run_status)
                raw_artifacts = info_data.get("artifacts")
                if isinstance(raw_artifacts, list):
                    artifacts = [a for a in raw_artifacts if isinstance(a, dict)]
                    if artifacts:
                        break
        except Exception:
            pass
        time.sleep(2)

    replay_status, replay_body = _post_json(f"{base_url}/maf/replay/{run_id}")
    resume_status, resume_body = _post_json(f"{base_url}/maf/resume/{run_id}")

    data["artifact_count"] = len(artifacts)
    data["artifacts"] = artifacts
    data["run_status"] = run_status
    data["replay"] = {
        "ok": replay_status == 200 and bool((replay_body or {}).get("ok")),
        "status": replay_status,
        "body": replay_body,
    }
    data["resume"] = {
        "ok": resume_status == 200 and bool((resume_body or {}).get("ok")),
        "status": resume_status,
        "body": resume_body,
    }
    data["generated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    GENERATED.write_text(json.dumps(data, indent=2), encoding="utf-8")

    print(f"updated {GENERATED}")
    print(f"artifact_count={data['artifact_count']}")
    print(f"run_status={data['run_status']}")
    print(f"replay_status={replay_status}")
    print(f"resume_status={resume_status}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
