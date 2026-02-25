from __future__ import annotations

import re
from typing import Any

from maf.workflow import (
    RAG_SEARCH,
    SYSTEM_ANALYZE,
    BUSINESS_ANALYZE,
    UIUX_DESIGN,
    LEADDEV_PLAN,
    VALIDATE,
    GAP_APPLY,
    COMPOSE,
)


_WS_RE = re.compile(r"\s+")


def normalize_query(text: str) -> str:
    """Normalize query text for deterministic hashing."""
    s = (text or "").strip()
    s = _WS_RE.sub(" ", s)
    return s.lower()


def _brief_text(brief: dict[str, Any] | None) -> str:
    if not brief:
        return ""

    parts: list[str] = []
    for key in ("title", "requirements", "scope", "domain"):
        v = brief.get(key)
        if v is None:
            continue
        if isinstance(v, str) and v.strip():
            parts.append(v.strip())
        elif isinstance(v, list):
            joined = " ".join(str(x).strip() for x in v if str(x).strip())
            if joined:
                parts.append(joined)
        elif isinstance(v, dict):
            # Keep stable subset of keys (avoid huge prompt-like blobs)
            for k2 in sorted(v.keys()):
                vv = v.get(k2)
                if isinstance(vv, str) and vv.strip():
                    parts.append(vv.strip())
    return " ".join(parts)


_STEP_HINTS: dict[str, str] = {
    RAG_SEARCH: "requirements context glossary workflows",
    SYSTEM_ANALYZE: "requirements domain glossary workflows",
    BUSINESS_ANALYZE: "user stories acceptance criteria roles flows",
    UIUX_DESIGN: "ui ux guidelines screens forms validation patterns",
    LEADDEV_PLAN: "api endpoints database schema rbac services",
    VALIDATE: "quality checklist coverage gaps duplicates",
    GAP_APPLY: "gap remediation patch actions coverage",
    COMPOSE: "bundle artifacts manifest checksums",
}


def build_query_for_step(*, state: Any, node_id: str, cap_chars: int = 800) -> str:
    """Deterministically build a RAG query for a workflow node.

    Uses stable fields only (brief + domain label + step hints). Avoids timestamps
    and large generated outputs.
    """
    brief_txt = _brief_text(getattr(state, "brief", None) or None)

    domain_pack = getattr(state, "domain_pack", None) or {}
    domain_label = str(domain_pack.get("domain") or "generic").strip()

    hint = _STEP_HINTS.get(str(node_id), "requirements")

    raw = f"{domain_label} {brief_txt} {hint}".strip()
    raw = _WS_RE.sub(" ", raw)
    if cap_chars and len(raw) > int(cap_chars):
        raw = raw[: int(cap_chars)].rstrip()
    return raw
