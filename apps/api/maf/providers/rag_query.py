from __future__ import annotations

import re
from typing import Any

from rag.glossary import load_domain_glossary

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
_TOKEN_RE = re.compile(r"[a-z0-9_]+")


def normalize_query(text: str) -> str:
    """Normalize query text for deterministic hashing."""
    s = (text or "").strip()
    s = _WS_RE.sub(" ", s)
    return s.lower()


def _brief_text(brief: dict[str, Any] | None) -> str:
    if not brief:
        return ""

    parts: list[str] = []

    # Top-level scalar fields
    for key in ("title", "requirements", "scope", "domain", "domain_hint", "primary_objective"):
        v = brief.get(key)
        if isinstance(v, str) and v.strip():
            parts.append(v.strip())

    # Top-level list fields
    for key in ("constraints", "roles", "allowed_roles"):
        v = brief.get(key)
        if isinstance(v, list):
            joined = " ".join(str(x).strip() for x in v if str(x).strip())
            if joined:
                parts.append(joined)

    # Nested capability fields — include after enrichment so entities are non-empty
    capabilities = brief.get("capabilities") or []
    if isinstance(capabilities, list):
        for cap in capabilities:
            if not isinstance(cap, dict):
                continue
            for key in ("label", "module_id", "edge_cases"):
                v = cap.get(key)
                if isinstance(v, str) and v.strip():
                    parts.append(v.strip())
            for key in ("selected_flows", "custom_flows", "integrations", "entities"):
                vals = cap.get(key) or []
                if isinstance(vals, list):
                    joined = " ".join(str(x).strip() for x in vals if str(x).strip())
                    if joined:
                        parts.append(joined)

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


def _domain_from_state(state: Any) -> str:
    domain_pack = getattr(state, "domain_pack", None)
    if isinstance(domain_pack, dict):
        return str(domain_pack.get("domain") or "generic").strip().lower()
    if domain_pack is not None:
        value = getattr(domain_pack, "domain", None)
        if isinstance(value, str) and value.strip():
            return value.strip().lower()
    return "generic"


def _state_context_terms(state: Any) -> tuple[list[str], list[str]]:
    journeys: list[str] = []
    personas: list[str] = []
    context_pack = getattr(state, "context_pack", None)
    if isinstance(context_pack, dict):
        journeys = [str(x).strip().lower() for x in (context_pack.get("core_journeys") or []) if str(x).strip()]
        personas = [str(x).strip().lower() for x in (context_pack.get("key_personas") or []) if str(x).strip()]
    elif context_pack is not None:
        jv = getattr(context_pack, "core_journeys", []) or []
        pv = getattr(context_pack, "key_personas", []) or []
        journeys = [str(x).strip().lower() for x in jv if str(x).strip()]
        personas = [str(x).strip().lower() for x in pv if str(x).strip()]
    return journeys[:8], personas[:8]


def _glossary_enrichment(domain_label: str, text: str) -> tuple[list[str], list[str], list[str]]:
    if not domain_label or domain_label == "generic":
        return [], [], []

    try:
        glossary = load_domain_glossary(domain_label)
    except Exception:
        return [], [], []

    dom = glossary.get_domain(domain_label) or {}
    hay = (text or "").lower()
    tokens = set(_TOKEN_RE.findall(hay))

    matched_canonicals: list[str] = []
    for canonical, payload in sorted((dom.get("canonicals") or {}).items()):
        c = str(canonical).strip().lower()
        if not c:
            continue
        if c in hay or c in tokens:
            matched_canonicals.append(c)
            continue
        synonyms = payload.get("synonyms") or []
        for syn in synonyms:
            s = str(syn).strip().lower()
            if not s:
                continue
            if s in hay or s in tokens:
                matched_canonicals.append(c)
                break

    verbs = [str(v).strip().lower() for v in (dom.get("verbs") or []) if str(v).strip()][:10]
    entities = [str((e or {}).get("name") or "").strip().lower() for e in (dom.get("entities") or []) if str((e or {}).get("name") or "").strip()][:10]

    seen: set[str] = set()
    canonicals_final: list[str] = []
    for c in matched_canonicals:
        if c not in seen:
            canonicals_final.append(c)
            seen.add(c)
        if len(canonicals_final) >= 10:
            break

    return canonicals_final, verbs, entities


def build_query_for_step(*, state: Any, node_id: str, cap_chars: int = 800) -> str:
    """Deterministically build a RAG query for a workflow node.

    Uses stable fields only (brief + domain label + step hints). Avoids timestamps
    and large generated outputs.
    """
    brief_txt = _brief_text(getattr(state, "brief", None) or None)

    domain_label = _domain_from_state(state)
    journeys, personas = _state_context_terms(state)

    hint = _STEP_HINTS.get(str(node_id), "requirements")

    base_text = " ".join([domain_label, brief_txt, hint, " ".join(journeys), " ".join(personas)]).strip()
    canonicals, verbs, entities = _glossary_enrichment(domain_label, base_text)

    glossary_block = " ".join(
        [
            "canonicals " + " ".join(canonicals) if canonicals else "",
            "verbs " + " ".join(verbs[:8]) if verbs else "",
            "entities " + " ".join(entities[:8]) if entities else "",
        ]
    ).strip()

    raw = f"{domain_label} {brief_txt} {hint} {' '.join(journeys)} {' '.join(personas)} {glossary_block}".strip()
    raw = _WS_RE.sub(" ", raw)
    if cap_chars and len(raw) > int(cap_chars):
        raw = raw[: int(cap_chars)].rstrip()
    return raw
