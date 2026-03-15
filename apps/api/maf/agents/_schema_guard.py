# -*- coding: utf-8 -*-
from __future__ import annotations

import hashlib
import json
from typing import Annotated, Any, Iterable

from pydantic import BaseModel, Field


MAX_STORIES_DEFAULT = 12
MAX_AC_DEFAULT = 6

# Canonical journey ID type: snake_case lowercase only.
# This ensures LLM output that leaks title-case gets rejected at schema-validation
# time (before it ever enters RunState) and retried.
SnakeCaseJourneyId = Annotated[
    str,
    Field(pattern=r"^[a-z0-9_]+$", min_length=2, description="Canonical snake_case journey ID"),
]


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
    # Each entry MUST be a canonical snake_case journey ID (e.g. "lab_management").
    # Title-case or human strings will fail Pydantic validation and trigger a retry.
    core_journeys: list[SnakeCaseJourneyId] = Field(default_factory=list)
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
    ac = [str(s).strip() for s in (out.get("ac") or out.get("acceptance_criteria") or out.get("acceptanceCriteria") or [])]
    tags = [str(s).strip() for s in (out.get("tags") or [])]

    out["flow"] = flow
    out["ac"] = _clamp_list(ac, max_items=max_ac)
    # Remove all known aliases — `ac` is the sole canonical key.
    out.pop("acceptance_criteria", None)
    out.pop("acceptanceCriteria", None)
    out["tags"] = sorted([t for t in tags if t])

    # Ensure optional containers exist.
    if "links" not in out or out.get("links") is None:
        out["links"] = {}
    if "linked_nfr_ids" not in out or out.get("linked_nfr_ids") is None:
        out["linked_nfr_ids"] = []

    # ── Phase 1 traceability fields — safe defaults ──────────────────────────
    if "trace_hints" not in out or not isinstance(out.get("trace_hints"), dict):
        out["trace_hints"] = {}
    th = out["trace_hints"]
    for k in ("screen_hints", "api_hints", "entity_hints", "nfr_hint_ids"):
        if not isinstance(th.get(k), list):
            th[k] = []
    for k in ("primary_action", "business_value"):
        if not isinstance(out.get(k), str):
            out[k] = ""
    for k in ("preconditions", "postconditions", "entities"):
        if not isinstance(out.get(k), list):
            out[k] = []

    # Strip whitespace for key strings.
    for k in ["journey", "persona", "title", "story", "objective"]:
        if k in out and out[k] is not None:
            out[k] = str(out[k]).strip()

    # Guarantee the required `story` narrative is present.
    # If the LLM omitted it, synthesise a minimal one so downstream validators
    # and compose tools never see a missing required field.
    if not out.get("story"):
        title = out.get("title") or ""
        persona = out.get("persona") or "user"
        out["story"] = (
            f"As a {persona}, I want to {title.lower().rstrip('.')}."
            if title
            else "As a user, I want to achieve this goal."
        )

    # Guarantee required scalar fields that the LLM might skip.
    if not out.get("objective"):
        out["objective"] = out.get("story") or out.get("title") or "achieve goal"
    if not out.get("persona"):
        out["persona"] = "user"
    if not out.get("title"):
        out["title"] = out.get("story", "Untitled story")[:80]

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

        # ALWAYS generate a fresh stable id from the canonical payload (minus id).
        # This prevents LLM-echoed RAG IDs or duplicated IDs from causing collisions.
        payload_no_id = dict(s2)
        payload_no_id.pop("id", None)
        s2["id"] = stable_story_id(payload_no_id)

        normalized.append(s2)

    # Dedupe by id — first occurrence wins.  This catches stories that hash
    # to the same id (identical canonical content) without relying on full-
    # payload hash which missed id-only collisions.
    seen_ids: set[str] = set()
    seen_hashes: set[str] = set()
    deduped: list[dict[str, Any]] = []
    for s in normalized:
        sid = s["id"]
        h = sha256_of_obj(s)
        if sid in seen_ids or h in seen_hashes:
            continue
        seen_ids.add(sid)
        seen_hashes.add(h)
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


# ── Auto-link NFR IDs for stories that have empty linked_nfr_ids ─────────────
# Rule-based mapping: story keywords → NFR IDs.
# Runs after canonicalization to backfill gaps left by the LLM.

_NFR_KEYWORD_RULES: list[tuple[list[str], list[str]]] = [
    # If story touches PHI/PII data
    (["patient", "medical", "clinical", "diagnosis", "prescription", "lab",
      "health", "record", "ehr", "phi", "pii", "sensitive", "personal",
      "contact", "email", "address", "demographic", "mrn", "consultation",
      "billing", "invoice", "payment"],
     ["NFR-CONF-001", "NFR-RBAC-001", "NFR-AUD-001", "NFR-RETAIN-001"]),
    # If story involves external API / integration
    (["integration", "third-party", "third_party", "api", "external",
      "gateway", "webhook", "sms", "email gateway"],
     ["NFR-SECAPI-001", "NFR-AUD-001"]),
    # If story involves search / performance
    (["search", "filter", "dashboard", "reporting", "analytics",
      "performance", "monitoring", "scalability", "load"],
     ["NFR-PERF-001"]),
    # If story involves auth / access control
    (["login", "authentication", "rbac", "role", "permission", "access",
      "user management", "check-in", "check_in"],
     ["NFR-RBAC-001", "NFR-AUD-001"]),
    # If story involves audit / compliance
    (["audit", "compliance", "archival", "retention", "backup"],
     ["NFR-AUD-001", "NFR-CONF-001", "NFR-RETAIN-001"]),
    # If story involves notifications
    (["notification", "reminder", "alert", "sms", "email"],
     ["NFR-AUD-001"]),
]


def auto_link_nfr_ids(stories: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Backfill empty linked_nfr_ids on stories using keyword-based rules.

    Only fills stories where linked_nfr_ids is empty or missing.
    Already-populated stories are left untouched.
    Returns the stories list (modified in-place).
    """
    for s in stories:
        existing = s.get("linked_nfr_ids") or []
        if existing:
            continue  # Already has NFR links — skip

        # Build searchable text from title + story + journey + tags
        text = " ".join([
            str(s.get("title") or ""),
            str(s.get("story") or ""),
            str(s.get("journey") or ""),
            " ".join(str(t) for t in (s.get("tags") or [])),
        ]).lower()

        matched_nfrs: set[str] = set()
        for keywords, nfr_ids in _NFR_KEYWORD_RULES:
            if any(kw in text for kw in keywords):
                matched_nfrs.update(nfr_ids)

        # Always ensure at least AUD for any story that modifies data
        if any(kw in text for kw in ["create", "update", "delete", "register",
                                      "submit", "save", "process", "configure",
                                      "generate", "enter", "record", "manage"]):
            matched_nfrs.add("NFR-AUD-001")

        s["linked_nfr_ids"] = sorted(matched_nfrs)

    return stories


# ============================================================================
# Phase 2+3 — Stable deterministic IDs for UIUX and LeadDev artifacts
# ============================================================================

def normalize_resource_name(path: str) -> str:
    """Normalise /patient_registration and /patient-registration to the same key."""
    return path.lower().strip("/").replace("-", "_")


def stable_screen_id(screen_name: str, journey: str, story_ids: list[str]) -> str:
    """Deterministic screen ID: scr_<10hex>."""
    payload = {"name": screen_name, "journey": journey, "stories": sorted(story_ids)}
    return "scr_" + sha256_of_obj(payload)[:10]


def stable_contract_id(screen_id: str, story_ids: list[str]) -> str:
    """Deterministic contract ID: ctr_<10hex>."""
    payload = {"screen_id": screen_id, "stories": sorted(story_ids)}
    return "ctr_" + sha256_of_obj(payload)[:10]


def stable_endpoint_id(method: str, path: str) -> str:
    """Deterministic endpoint ID: ep_<10hex>."""
    payload = {"method": method.upper(), "path": normalize_resource_name(path)}
    return "ep_" + sha256_of_obj(payload)[:10]
