"""
L1 DDA Detector — Rules-first domain and journey detection.

This module provides deterministic detection of:
- Domain (e.g., Hospital Management, School, E-commerce)
- Journey (e.g., OPD, Labs, Billing)

Detection is rules-based (no LLM calls) using keyword matching.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from .loaders import load_domain_catalog, load_journeys
from .models import BriefInput, DomainPack
from .trace import emit_trace


# ============================================================
# Internal helpers
# ============================================================


def _normalize(text: str) -> str:
    """Normalize text: lowercase and collapse whitespace."""
    return " ".join(text.lower().split())


def _collect_domain_defs() -> List[Dict[str, Any]]:
    """
    Return the list of domain entries from domain_catalog.yaml.

    Each entry is expected to have:
      - id
      - name
      - synonyms
      - strong_keywords
    """
    catalog = load_domain_catalog()
    return catalog.get("domains", []) or []


def _match_domain_hint(
    hint: str,
    domains: List[Dict[str, Any]],
) -> Optional[Dict[str, Any]]:
    """
    Try to match a user-provided domain_hint against:
      - domain id
      - domain name
      - synonyms

    Returns the matching domain entry or None.
    """
    if not hint:
        return None

    hint_norm = hint.strip().lower()

    for d in domains:
        dom_id = str(d.get("id", "")).lower()
        dom_name = str(d.get("name", "")).lower()
        synonyms = [str(s).lower() for s in (d.get("synonyms") or [])]

        if hint_norm == dom_id:
            return d
        if hint_norm == dom_name:
            return d
        if hint_norm in synonyms:
            return d

    return None


@dataclass
class DomainScore:
    """Internal data class for domain scoring results."""

    domain_entry: Dict[str, Any]
    hits: List[str]
    score: float


def _score_domains(text: str, domains: List[Dict[str, Any]]) -> List[DomainScore]:
    """
    Compute a simple score per domain based on how many strong_keywords
    appear in the text.

    score = matched_keywords / total_keywords
    """
    normalized = _normalize(text)
    results: List[DomainScore] = []

    for d in domains:
        keywords = [str(k).lower() for k in (d.get("strong_keywords") or [])]
        matched: List[str] = []

        for kw in keywords:
            if kw and kw in normalized:
                matched.append(kw)

        score = (len(matched) / len(keywords)) if keywords else 0.0
        results.append(DomainScore(domain_entry=d, hits=matched, score=score))

    # Sort by score descending
    results.sort(key=lambda ds: ds.score, reverse=True)
    return results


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
    scored = _score_journeys(domain_id, text)
    if scored is None:
        return None
    journey_id, _hits = scored
    return journey_id


def detect_domain(brief: BriefInput) -> DomainPack:
    """
    Rules-first domain + journey detection.

    Steps:
      1) Normalize input text (title + scope).
      2) Load domains from catalog.
      3) If domain_hint present and matches, use that domain with high confidence.
      4) Otherwise, score domains by keyword hits and choose best.
      5) Detect journey within chosen domain using journey verbs.
      6) Build DomainPack with rationale, evidence, and confidence.

    Args:
        brief: User brief input containing title, scope, and optional domain_hint.

    Returns:
        DomainPack with detected domain, journey, ontology_ref, confidence, etc.

    Raises:
        RuntimeError: If no domains are defined in the catalog.
    """
    # 1) Normalize text
    text = f"{brief.title} {brief.scope}"
    normalized_text = _normalize(text)

    # 2) Get all domains from catalog
    domains = _collect_domain_defs()
    if not domains:
        # Hard failure: no domains defined at all
        raise RuntimeError("No domains defined in domain_catalog.yaml")

    # 3) Try domain_hint first (if provided)
    selected_domain_entry: Optional[Dict[str, Any]] = None
    evidence: List[str] = []
    confidence: float = 0.0
    rationale: str

    if brief.domain_hint:
        matched = _match_domain_hint(brief.domain_hint, domains)
        if matched is not None:
            selected_domain_entry = matched
            confidence = 0.9  # high confidence because hint matched
            rationale = (
                f"Domain selected using domain_hint={brief.domain_hint!r} "
                f"matching domain id/name/synonyms."
            )
            # Still compute evidence from keywords for transparency
            scored = _score_domains(normalized_text, [matched])[0]
            evidence = scored.hits
        else:
            # domain_hint provided but not matched; we still continue to scoring
            rationale = (
                f"domain_hint={brief.domain_hint!r} did not match any known domain; "
                f"falling back to keyword-based detection."
            )
    else:
        rationale = "No domain_hint provided; using keyword-based detection."

    # 4) If no domain selected yet, score all domains and pick best
    if selected_domain_entry is None:
        scores = _score_domains(normalized_text, domains)
        best = scores[0]
        selected_domain_entry = best.domain_entry
        evidence = best.hits
        confidence = float(best.score)

        if best.score == 0.0:
            # No strong keyword match at all; still choose something but mark low confidence
            rationale = (
                "No strong keywords matched any domain; selected the first domain as a fallback "
                f"with low confidence."
            )
            # keep confidence at 0.0 to signal low certainty
        else:
            rationale = (
                f"Domain selected based on keyword matches: {', '.join(best.hits)} "
                f"with score={best.score:.2f}."
            )

    # 5) Detect journey for the selected domain
    domain_id = str(selected_domain_entry.get("id"))
    domain_name = str(selected_domain_entry.get("name") or domain_id)
    journey_id = detect_journey(domain_id, normalized_text)

    # 6) Construct ontology_ref from naming convention
    ontology_ref = f"{domain_id}-v1"

    # Build DomainPack
    domain_pack = DomainPack(
        domain=domain_name,
        journey=journey_id,
        ontology_ref=ontology_ref,
        confidence=confidence,
        rationale=rationale,
        evidence=evidence,
        version=1,
    )

    # Emit trace event for domain detection
    emit_trace(
        {
            "type": "dda.domain.detected",
            "domain": domain_pack.domain,
            "journey": domain_pack.journey,
            "confidence": domain_pack.confidence,
            "evidence": domain_pack.evidence,
            "ontology_ref": domain_pack.ontology_ref,
            "rationale": domain_pack.rationale,
            "version": domain_pack.version,
        }
    )

    return domain_pack

