# -*- coding: utf-8 -*-
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Any

@dataclass(frozen=True)
class PersonaDecision:
    persona: str | None
    confidence: float
    reason: str
    candidates: list[str]


def persona_confidence_threshold() -> float:
    try:
        return float(os.getenv("BA_PERSONA_CONFIDENCE_MIN", "0.60"))
    except Exception:
        return 0.60


def _norm(value: str) -> str:
    return " ".join(str(value or "").strip().lower().split())


def _role_tokens(role: str) -> set[str]:
    return {
        t
        for t in re.findall(r"[a-z0-9]+", _norm(role))
        if len(t) >= 3 and t not in {"and", "for", "the", "with"}
    }


def _overlap_score(role: str, blob: str) -> float:
    role_toks = _role_tokens(role)
    blob_toks = _role_tokens(blob)
    if not role_toks or not blob_toks:
        return 0.0
    overlap = role_toks & blob_toks
    return float(len(overlap)) / float(len(role_toks))


def decide_persona_for_flow(
    *,
    flow: str,
    allowed_roles: list[str] | None,
    domain: str | None = None,
    journey: str | None = None,
    capability_name: str | None = None,
    flow_policy_owner: str | None = None,
    preferred_personas: list[str] | None = None,
    journey_personas: list[str] | None = None,
    min_confidence: float | None = None,
) -> PersonaDecision:
    allowed = [str(r).strip() for r in list(allowed_roles or []) if str(r).strip()]
    if not allowed:
        return PersonaDecision(
            persona=None,
            confidence=0.0,
            reason="no_allowed_roles",
            candidates=[],
        )
    by_lower = {str(r).strip().lower(): str(r).strip() for r in allowed}

    _ = domain
    threshold = float(min_confidence if min_confidence is not None else persona_confidence_threshold())
    flow_s = str(flow or "").strip()

    policy_owner = str(flow_policy_owner or "").strip()
    if policy_owner and policy_owner.lower() in by_lower:
        owner = by_lower[policy_owner.lower()]
        return PersonaDecision(
            persona=owner,
            confidence=1.0,
            reason="exact_flow_policy_owner",
            candidates=[owner],
        )

    explicit_preferred = [
        str(p).strip()
        for p in list(preferred_personas or [])
        if str(p).strip()
    ]
    explicit_hits = [by_lower[p.lower()] for p in explicit_preferred if p.lower() in by_lower]
    if explicit_hits:
        return PersonaDecision(
            persona=explicit_hits[0],
            confidence=0.95,
            reason="explicit_flow_preferred_persona",
            candidates=list(dict.fromkeys(explicit_hits)),
        )

    journey_allowed = [
        str(p).strip()
        for p in list(journey_personas or [])
        if str(p).strip()
    ]
    journey_hits = [by_lower[p.lower()] for p in journey_allowed if p.lower() in by_lower]
    if journey_hits:
        return PersonaDecision(
            persona=journey_hits[0],
            confidence=0.80,
            reason="journey_capability_owner",
            candidates=list(dict.fromkeys(journey_hits)),
        )

    blob = " ".join(
        [
            str(flow_s or ""),
            str(journey or "").replace("_", " "),
            str(capability_name or ""),
        ]
    )
    scored: list[tuple[float, int, str]] = []
    for idx, role in enumerate(allowed):
        score = _overlap_score(role, blob)
        if score <= 0:
            continue
        scored.append((score, idx, role))
    scored.sort(key=lambda row: (-row[0], row[1], row[2].lower()))
    if scored:
        best = scored[0][2]
        confidence = 0.65
        if confidence >= threshold:
            return PersonaDecision(
                persona=best,
                confidence=confidence,
                reason="strong_token_overlap",
                candidates=[row[2] for row in scored[:5]],
            )
        return PersonaDecision(
            persona=None,
            confidence=confidence,
            reason="no_confident_role_match",
            candidates=[row[2] for row in scored[:5]],
        )

    return PersonaDecision(
        persona=None,
        confidence=0.0,
        reason="no_confident_role_match",
        candidates=list(allowed),
    )


def persona_repair_payload(decision: PersonaDecision) -> dict[str, Any]:
    return {
        "needed": decision.persona is None,
        "reason": str(decision.reason or ""),
        "candidates": list(decision.candidates or []),
        "confidence": float(decision.confidence or 0.0),
    }
