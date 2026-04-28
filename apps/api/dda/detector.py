# -*- coding: utf-8 -*-
"""
L1 DDA Detector – rules-first domain and journey detection with keyword scoring.

Phase 1 refactor adds keyword/negative keyword scoring via domain_catalog.yaml,
plus a new DomainDetectionResult for traceability and determinism.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from .loaders import load_domain_catalog, load_journeys
from .models import BriefInput, DomainPack
from .trace import emit_trace


# ============================================================
# Helpers
# ============================================================


def _normalize(text: str) -> str:
    """Normalize text: lowercase and collapse whitespace."""
    return " ".join((text or "").lower().split())


@dataclass
class DomainDetectionResult:
    """Result of keyword-based domain detection."""

    domain: str
    scores: Dict[str, int]
    confidence: float
    reason: str = "rules"


def _scoring_catalog() -> Dict[str, Dict[str, Any]]:
    """
    Build mapping of domain_id -> {label, keywords, negative_keywords}
    from domain_catalog.yaml.
    Supports both list-based ("domains": [...]) and flat mappings.
    """
    raw = load_domain_catalog()

    if isinstance(raw, dict) and "domains" in raw:
        entries = raw.get("domains", []) or []
    else:
        # flattened mapping (domain_id -> cfg)
        entries = []
        for dom_id, cfg in (raw or {}).items():
            if dom_id == "version":
                continue
            entries.append({"id": dom_id, **(cfg or {})})

    catalog: Dict[str, Dict[str, Any]] = {}
    for entry in entries:
        dom_id = str(entry.get("id", "")).lower()
        if not dom_id:
            continue

        catalog[dom_id] = {
            "label": entry.get("label") or entry.get("name") or dom_id.title(),
            "keywords": [
                str(k).lower()
                for k in (
                    entry.get("keywords")
                    or entry.get("strong_keywords")
                    or []
                )
            ],
            "negative_keywords": [
                str(k).lower() for k in (entry.get("negative_keywords") or [])
            ],
        }

    return catalog


def _score_domain(text: str, cfg: Dict[str, Any]) -> Tuple[int, List[str]]:
    """Return score and matched positive keywords for a domain."""
    score = 0
    hits: List[str] = []

    for kw in cfg.get("keywords", []):
        if kw and kw in text:
            hits.append(kw)
            score += 1

    for neg in cfg.get("negative_keywords", []):
        if neg and neg in text:
            score -= 2

    return score, hits


def detect_domain_from_brief(brief_text: str) -> DomainDetectionResult:
    """
    Deterministically detect domain from free-text brief using keyword scoring.

    Confidence heuristic: best_score / (best_score + max(second_score, 0)).
    Falls back to "generic" with low confidence if no matches.
    """
    text = _normalize(brief_text)
    catalog = _scoring_catalog()
    if not catalog:
        raise RuntimeError("Domain catalog is empty; cannot detect domain.")

    scores: Dict[str, int] = {}
    for domain, cfg in catalog.items():
        score, _ = _score_domain(text, cfg)
        scores[domain] = score

    sorted_items = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    best_domain, best_score = sorted_items[0]

    # No positive evidence anywhere → fallback
    if best_score <= 0:
        return DomainDetectionResult(
            domain="generic",
            scores=scores,
            confidence=0.1,
            reason="rules",
        )

    # Use all positive scores to compute confidence
    positive_scores = [max(s, 0) for _, s in sorted_items]
    total_positive = sum(positive_scores)

    # Denominator:
    # - total_positive when multiple domains have hits
    # - at least best_score + 1 so we never hit exactly 1.0
    denom = max(total_positive, best_score + 1, 1)
    confidence = best_score / denom
    confidence = max(min(confidence, 0.99), 0.0)  # clamp, cap at 0.99

    return DomainDetectionResult(
        domain=best_domain,
        scores=scores,
        confidence=confidence,
        reason="rules",
    )


def _score_journeys(domain_id: str, text: str) -> Optional[Tuple[str, List[str]]]:
    """
    Compute journey id for a given domain based on verb matches.

    Returns:
      (journey_id, matched_verbs) or None if nothing matches.
    """
    journeys_data = load_journeys(domain_id)
    journeys = journeys_data.get("journeys", []) or []
    normalized = _normalize(text)

    best_id: Optional[str] = None
    best_hits: List[str] = []
    best_score: float = 0.0

    for j in journeys:
        verbs = [str(v).lower() for v in (j.get("verbs") or [])]
        matched: List[str] = []

        for v in verbs:
            if v and v in normalized:
                matched.append(v)

        score = (len(matched) / len(verbs)) if verbs else 0.0

        if score > best_score and score > 0:
            best_score = score
            best_id = str(j.get("id"))
            best_hits = matched

    if best_id is None:
        return None

    return best_id, best_hits


# ============================================================
# Public API
# ============================================================


def detect_journey(domain_id: str, text: str) -> Optional[str]:
    """
    Public journey detection API.

    Args:
        domain_id: Domain identifier (e.g., 'hospital')
        text: Text to analyze for journey verbs

    Returns:
        journey_id (e.g. 'opd', 'labs', 'billing') or None.
    """
    if not domain_id:
        return None

    scored = _score_journeys(domain_id, text)
    if scored is None:
        return None
    journey_id, _hits = scored
    return journey_id


# ── Domain governance constants ──────────────────────────────────────────────
KNOWN_DOMAIN_IDS: frozenset[str] = frozenset({"hospital", "school", "ecommerce", "finance", "generic"})

# Map UI/alias hints → canonical domain slugs
UI_DOMAIN_ALIAS: dict[str, str] = {
    "healthcare":   "hospital",
    "health":       "hospital",
    "medical":      "hospital",
    "health_system": "hospital",
    "hospital_management": "hospital",
    "e-commerce":   "ecommerce",
    "e_commerce":   "ecommerce",
    "shop":         "ecommerce",
    "education":    "school",
    "generic":      "generic",
    "unknown":      "generic",
}


def detect_domain(brief: BriefInput) -> DomainPack:
    """
    Rules-first domain + journey detection with keyword scoring and overrides.
    """
    brief_text = "\n".join(
        [
            brief.title or "",
            brief.scope or "",
            " ".join(brief.constraints or []),
        ]
    )
    normalized_text = _normalize(brief_text)

    detection = detect_domain_from_brief(brief_text)
    catalog = _scoring_catalog()

    # Resolve hint through alias map, then validate against known domains
    _hint = brief.domain_hint.strip().lower() if isinstance(brief.domain_hint, str) and brief.domain_hint.strip() else None
    if _hint:
        _hint = UI_DOMAIN_ALIAS.get(_hint, _hint)
        if _hint not in KNOWN_DOMAIN_IDS:
            raise ValueError(
                f"Unknown domain_hint '{brief.domain_hint}' (resolved to '{_hint}'). "
                f"Must be one of {sorted(KNOWN_DOMAIN_IDS)} or a known alias."
            )
    final_domain_id = _hint if _hint else detection.domain
    overridden = bool(_hint)
    domain_cfg = catalog.get(final_domain_id)

    domain_label = (
        domain_cfg["label"] if domain_cfg else final_domain_id.title()
    )

    evidence: List[str] = []
    if domain_cfg:
        _, hits = _score_domain(normalized_text, domain_cfg)
        evidence = hits

    confidence = (
        max(detection.confidence, 0.9) if overridden else detection.confidence
    )
    rationale = (
        f"Domain selected using domain_hint='{brief.domain_hint}'."
        if overridden
        else f"Domain selected based on keyword scores (best='{detection.domain}')."
    )

    journey_id = (
        detect_journey(final_domain_id, normalized_text)
        if final_domain_id in catalog
        else None
    )
    ontology_ref = f"{final_domain_id}-v1"

    domain_pack = DomainPack(
        domain_id=final_domain_id,
        domain=domain_label,
        journey=journey_id,
        ontology_ref=ontology_ref,
        confidence=confidence,
        rationale=rationale,
        evidence=evidence,
        version=1,
    )

    emit_trace(
        {
            "type": "dda.domain.detected",
            "agent": "DomainDetector",
            # IDs
            "auto_domain_id": detection.domain,
            "final_domain_id": final_domain_id,
            # Names
            "auto_domain_name": catalog.get(detection.domain, {}).get("label", detection.domain.title()),
            "final_domain_name": domain_label,
            # Metrics
            "confidence": detection.confidence,
            "scores": detection.scores,
            "overridden": overridden,
            # Extras
            "journey": journey_id,
            "ontology_ref": ontology_ref,
            "evidence": evidence,
            "rationale": rationale,
            "version": domain_pack.version,
        }
    )

    return domain_pack

