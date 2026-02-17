from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any, Iterable


GOLDEN_RUN_CONFIG: dict[str, Any] = {
    "seed": 1234,
    "temperature": 0.1,
    "provider": "fake",
    "model_id": "fake-model",
}


HOSPITAL_BRIEF: dict[str, Any] = {
    "title": "Hospital Management System",
    "scope": "Manage appointments, patient records, billing, lab requests, and staff workflows.",
    "constraints": [
        "Role-based access control",
        "Audit logging for critical actions",
        "PII handling and privacy safeguards",
    ],
    "domain_hint": "hospital",
}


_TIMESTAMP_KEYS = {
    "ts",
    "created_at",
    "updated_at",
    "generated_at_utc",
    "started_at",
    "completed_at",
}


def _drop_timestamps(obj: Any) -> Any:
    if isinstance(obj, dict):
        out: dict[str, Any] = {}
        for k, v in obj.items():
            if str(k) in _TIMESTAMP_KEYS:
                continue
            out[str(k)] = _drop_timestamps(v)
        return out
    if isinstance(obj, list):
        return [_drop_timestamps(v) for v in obj]
    return obj


def canonical_json_digest(obj: Any) -> str:
    """Stable digest for tests (drops known timestamp keys)."""
    cleaned = _drop_timestamps(obj)
    raw = json.dumps(cleaned, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def extract_journeys(stories: Iterable[dict[str, Any]]) -> set[str]:
    out: set[str] = set()
    for s in stories:
        j = str(s.get("journey") or "").strip()
        if j:
            out.add(j)
    return out


def validate_story_shape(story: dict[str, Any]) -> tuple[bool, str]:
    persona = str(story.get("persona") or "").strip()
    story_text = str(story.get("story") or "").strip()
    objective = str(story.get("objective") or "").strip()
    ac = list(story.get("ac") or [])

    if not persona:
        return False, "missing persona"
    if not objective:
        return False, "missing objective"
    if "as a" not in story_text.lower() or "so that" not in story_text.lower():
        return False, "story sentence missing 'As a ... so that ...'"
    if not isinstance(ac, list) or not ac:
        return False, "missing acceptance criteria"
    if len(ac) > 6:
        return False, "too many acceptance criteria (>6)"
    return True, "ok"


@dataclass
class FakeArtifact:
    kind: str
    filename: str
    sha256: str
    content_type: str = "application/octet-stream"
    storage_key: str | None = None


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
