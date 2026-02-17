from __future__ import annotations

import hashlib
import json
from typing import Any, Iterable

from pydantic import BaseModel, Field


MAX_STORIES_DEFAULT = 12
MAX_AC_DEFAULT = 6


def canonical_json_bytes(obj: Any) -> bytes:
    return json.dumps(
        obj,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        default=str,
    ).encode("utf-8")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_of_obj(obj: Any) -> str:
    return sha256_hex(canonical_json_bytes(obj))


class ContextPackMaf(BaseModel):
    """Phase 5 context pack stored in MAF RunState.

    This is intentionally slim + deterministic; it references RAG hits by id/title only.
    """

    domain: str
    main_goals: list[str] = Field(default_factory=list)
    key_personas: list[str] = Field(default_factory=list)
    core_journeys: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)

    rag_hit_ids: list[str] = Field(default_factory=list)
    rag_hit_titles: list[str] = Field(default_factory=list)

    rag_manifest_hash: str | None = None
    version: int = 1


def _clamp_list(items: list[Any], *, max_items: int) -> list[Any]:
    if max_items < 0:
        return items
    return list(items)[:max_items]


def stable_story_id(story_payload_without_id: dict[str, Any]) -> str:
    """Generate stable story id: story_<8 hex> from canonical payload."""

    digest = sha256_of_obj(story_payload_without_id)
    return f"story_{digest[:8]}"


def canonicalize_story_dict(
    story: dict[str, Any],
    *,
    max_ac: int = MAX_AC_DEFAULT,
) -> dict[str, Any]:
    """Canonicalize a story dict deterministically and enforce limits."""

    out = dict(story)

    # Normalize lists deterministically.
    flow = [str(s).strip() for s in (out.get("flow") or [])]
    ac = [str(s).strip() for s in (out.get("ac") or out.get("acceptance_criteria") or [])]
    tags = [str(s).strip() for s in (out.get("tags") or [])]

    out["flow"] = flow
    out["ac"] = _clamp_list(ac, max_items=max_ac)
    out["tags"] = sorted([t for t in tags if t])

    # Ensure optional containers exist.
    if "links" not in out or out.get("links") is None:
        out["links"] = {}
    if "linked_nfr_ids" not in out or out.get("linked_nfr_ids") is None:
        out["linked_nfr_ids"] = []

    # Strip whitespace for key strings.
    for k in ["journey", "persona", "title", "story", "objective"]:
        if k in out and out[k] is not None:
            out[k] = str(out[k]).strip()

    return out


def canonicalize_stories(
    stories: Iterable[dict[str, Any]],
    *,
    max_stories: int = MAX_STORIES_DEFAULT,
    max_ac: int = MAX_AC_DEFAULT,
) -> list[dict[str, Any]]:
    """Enforce story limits, stable ids, stable ordering, and canonical story shapes."""

    normalized: list[dict[str, Any]] = []

    for s in stories:
        s2 = canonicalize_story_dict(dict(s), max_ac=max_ac)

        # Stable id derived from canonical payload excluding id.
        payload_no_id = dict(s2)
        payload_no_id.pop("id", None)
        sid = s2.get("id") or stable_story_id(payload_no_id)
        s2["id"] = str(sid)

        normalized.append(s2)

    # Dedupe exact duplicates by canonical hash.
    seen: set[str] = set()
    deduped: list[dict[str, Any]] = []
    for s in normalized:
        h = sha256_of_obj(s)
        if h in seen:
            continue
        seen.add(h)
        deduped.append(s)

    # Stable ordering: (journey, persona, title, id)
    deduped.sort(
        key=lambda x: (
            (x.get("journey") or "").lower(),
            (x.get("persona") or "").lower(),
            (x.get("title") or "").lower(),
            (x.get("id") or ""),
        )
    )

    return _clamp_list(deduped, max_items=max_stories)
