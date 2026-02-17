from __future__ import annotations

from typing import List, Tuple

from validate.models import (
    StoryForValidation,
    InvestScores,
    IsoScores,
)


# -----------------------------
# Helper utilities
# -----------------------------


def _contains_any(text: str, needles: List[str]) -> bool:
    lowered = text.lower()
    return any(n in lowered for n in needles)


def _length_penalty(text: str, min_len: int, max_len: int) -> float:
    """
    Simple heuristic: 1.0 if inside range, lower if too short/long.
    """
    length = len(text.strip())
    if length <= 0:
        return 0.0
    if min_len <= length <= max_len:
        return 1.0
    # Mild penalty outside range
    return max(0.3, 1.0 - abs(length - max_len) / max_len)


# -----------------------------
# INVEST scoring
# -----------------------------


def score_invest(story: StoryForValidation) -> InvestScores:
    """
    Score a single story on INVEST, using simple rule-based heuristics.
    All sub-scores are between 0.0–1.0; total = sum.
    """

    # Combine text
    text = f"{story.title}\n{story.story}\n" + "\n".join(story.ac)
    lowered = text.lower()

    # I — Independent:
    # penalty if it references "above story", "previous story" etc.
    independent_penalty_terms = ["above story", "previous story", "as mentioned above"]
    independent = 1.0
    if _contains_any(text, independent_penalty_terms):
        independent = 0.4

    # N — Negotiable:
    # bonus if language is not too rigid ("must always", "never change" → bad).
    non_negotiable_terms = ["must always", "never change", "cannot ever"]
    negotiable = 1.0
    if _contains_any(text, non_negotiable_terms):
        negotiable = 0.5

    # V — Valuable:
    # require some "so that" or explicit benefit, or presence of objective.
    if story.objective:
        valuable = 1.0
    elif "so that" in lowered or "in order to" in lowered:
        valuable = 0.9
    else:
        valuable = 0.5

    # E — Estimable:
    # easier to estimate if story is not huge + ACs exist.
    estimable = _length_penalty(story.story, min_len=40, max_len=280)
    if story.ac:
        estimable = min(1.0, estimable + 0.1)

    # S — Small:
    # penalty if story is extremely long or ACs > 6.
    small = 1.0
    if len(story.ac) > 6:
        small = 0.5
    if len(story.story) > 600:
        small = min(small, 0.5)

    # T — Testable:
    # require at least 1–2 ACs + presence of measurable terms.
    testable_keywords = ["within", "at least", "at most", "no more than", "%", "ms", "seconds"]
    if len(story.ac) >= 2 and _contains_any("\n".join(story.ac), testable_keywords):
        testable = 1.0
    elif len(story.ac) >= 1:
        testable = 0.7
    else:
        testable = 0.3

    total = independent + negotiable + valuable + estimable + small + testable

    return InvestScores(
        independent=round(independent, 2),
        negotiable=round(negotiable, 2),
        valuable=round(valuable, 2),
        estimable=round(estimable, 2),
        small=round(small, 2),
        testable=round(testable, 2),
        total_invest=round(total, 2),
    )


# -----------------------------
# ISO-29148-like scoring
# -----------------------------


def score_iso(story: StoryForValidation) -> IsoScores:
    """
    Score a story against simplified ISO-29148 criteria.
    Scores 0.0–1.0 per dimension; total 0–5.
    """

    text = f"{story.title}\n{story.story}\n" + "\n".join(story.ac)
    lowered = text.lower()

    # Necessary:
    # penalize if story contains "nice-to-have" language.
    nice_to_have_terms = ["nice to have", "maybe", "if possible"]
    necessary = 1.0
    if _contains_any(lowered, nice_to_have_terms):
        necessary = 0.6

    # Unambiguous:
    # penalize if ambiguous terms present.
    ambiguous_terms = ["fast", "quick", "user-friendly", "robust", "reliable", "secure"]
    unambiguous = 1.0
    if _contains_any(lowered, ambiguous_terms):
        unambiguous = 0.5

    # Verifiable:
    # tied to testability: presence of ACs and measurable language.
    verifiable_keywords = ["shall", "must", "within", "at least", "no more than", "ms", "seconds", "%"]
    if story.ac and _contains_any("\n".join(story.ac), verifiable_keywords):
        verifiable = 1.0
    elif story.ac:
        verifiable = 0.7
    else:
        verifiable = 0.3

    # Achievable:
    # rough heuristic: avoid impossible phrases ("always 100%", "never fail")
    impossible_terms = ["never fail", "100% uptime", "zero downtime forever"]
    achievable = 1.0
    if _contains_any(lowered, impossible_terms):
        achievable = 0.5

    # Traceable:
    # better if journey/persona present or tags include requirement ids.
    if story.persona or story.journey or story.tags:
        traceable = 1.0
    else:
        traceable = 0.6

    total = necessary + unambiguous + verifiable + achievable + traceable

    return IsoScores(
        necessary=round(necessary, 2),
        unambiguous=round(unambiguous, 2),
        verifiable=round(verifiable, 2),
        achievable=round(achievable, 2),
        traceable=round(traceable, 2),
        total_iso=round(total, 2),
    )


# -----------------------------
# Aggregation helpers
# -----------------------------


def aggregate_scores(
    invest_scores,
    iso_scores,
    invest_threshold: float = 4.3,
    iso_threshold: float = 3.5,
) -> Tuple[float, float, str, bool]:
    """Aggregate INVEST/ISO totals and derive a global status.

    Supports either single InvestScores/IsoScores objects (per-story)
    or lists of them (batch).

    Returns: (avg_invest, avg_iso, status, thresholds_met)
    """

    if isinstance(invest_scores, InvestScores):
        avg_invest = float(invest_scores.total_invest)
        avg_iso = float(iso_scores.total_iso)
    else:
        if not invest_scores or not iso_scores:
            avg_invest = 0.0
            avg_iso = 0.0
        else:
            n = len(invest_scores)
            avg_invest = sum(s.total_invest for s in invest_scores) / n
            avg_iso = sum(s.total_iso for s in iso_scores) / n

    thresholds_met = (avg_invest >= invest_threshold) and (avg_iso >= iso_threshold)

    if thresholds_met:
        status = "pass"
    elif avg_invest >= invest_threshold - 0.5:
        status = "warn"
    else:
        status = "fail"

    return round(avg_invest, 2), round(avg_iso, 2), status, thresholds_met
