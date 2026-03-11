# -*- coding: utf-8 -*-
from __future__ import annotations

from typing import List, Dict

from validate.models import StoryForValidation, AmbiguityFinding


# Simple, deterministic mapping from ambiguous terms to SLA-style clarifications.
AMBIGUITY_MAP: Dict[str, str] = {
    "fast": "Clarify 'fast' as a measurable target, e.g., p95 response time ≤ 200 ms.",
    "quick": "Clarify 'quick' with a time bound, e.g., action completes within 3 seconds.",
    "user-friendly": "Clarify 'user-friendly' using UX metrics, e.g., task completion rate ≥ 90%.",
    "secure": "Clarify 'secure' with standards, e.g., OWASP ASVS L2, TLS 1.3, password policy.",
    "reliable": "Clarify 'reliable' as uptime, e.g., monthly uptime ≥ 99.5%.",
    "robust": "Clarify 'robust' with failure handling criteria, e.g., no data loss on crash.",
}


def detect_ambiguities(stories: List[StoryForValidation]) -> List[AmbiguityFinding]:
    findings: List[AmbiguityFinding] = []

    for story in stories:
        text = f"{story.title}\n{story.story}\n" + "\n".join(story.ac)
        lowered = text.lower()

        for term, suggestion in AMBIGUITY_MAP.items():
            if term in lowered:
                findings.append(
                    AmbiguityFinding(
                        story_id=story.id,
                        term=term,
                        suggestion=suggestion,
                    )
                )

    return findings
