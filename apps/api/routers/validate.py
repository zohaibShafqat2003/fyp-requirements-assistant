from __future__ import annotations

from fastapi import APIRouter

from validate.models import (
    RequirementsValidationRequest,
    RequirementsValidationResponse,
    QualityReport,
    GlobalQualitySummary,
    StoryQuality,
    DedupeRequest,
    DedupeResponse,
    CoverageRequest,
    CoverageResponse,
)
from validate.rules import score_invest, score_iso, aggregate_scores
from validate.ambiguity import detect_ambiguities
from validate.dedupe import dedupe_stories
from validate.coverage import compute_coverage


router = APIRouter(prefix="/validate", tags=["validate"])


@router.post("/requirements")
async def validate_requirements(payload: RequirementsValidationRequest):
    """
    L4 Phase 1: real implementation of requirements quality scoring.

    - Computes INVEST + ISO-like scores for each story
    - Detects ambiguous terms and suggests SLAs
    - Aggregates averages and derives global status
    """

    stories = payload.stories

    invest_scores = []
    iso_scores = []
    story_quality: list[StoryQuality] = []

    for story in stories:
        inv = score_invest(story)
        iso = score_iso(story)

        invest_scores.append(inv)
        iso_scores.append(iso)

        notes: list[str] = []
        if inv.total_invest < 4.3:
            notes.append("INVEST score below recommended threshold (4.3).")
        if iso.total_iso < 3.5:
            notes.append("ISO-29148 quality score is relatively low; review clarity and verifiability.")

        story_quality.append(
            StoryQuality(
                story_id=story.id,
                invest=inv,
                iso=iso,
                notes=notes,
            )
        )

    avg_invest, avg_iso, status, thresholds_met = aggregate_scores(invest_scores, iso_scores)

    global_summary = GlobalQualitySummary(
        avg_invest=avg_invest,
        avg_iso=avg_iso,
        status=status,
        thresholds_met=thresholds_met,
    )

    ambiguity_findings = detect_ambiguities(stories)

    # Simple global recommendations based on summary:
    recommendations: list[str] = []
    if not thresholds_met:
        recommendations.append(
            "Increase INVEST quality: split large stories, add clearer acceptance criteria, and remove cross-story dependencies."
        )
    if status != "pass":
        recommendations.append(
            "Improve ISO quality: remove ambiguous terms (fast, secure, user-friendly) and make ACs measurable."
        )
    if ambiguity_findings:
        recommendations.append(
            "Resolve ambiguous terms by adopting SLA-style metrics for performance, security, and reliability."
        )

    report = QualityReport(
        story_scores=story_quality,
        global_summary=global_summary,
        ambiguity_findings=ambiguity_findings,
        recommendations=recommendations,
    )

    data = RequirementsValidationResponse(quality=report)

    return {
        "ok": True,
        "data": data.model_dump(),
    }


@router.post("/dedupe")
async def validate_dedupe(payload: DedupeRequest):
    """
    L4 Phase 2: deduplicate stories using canonicalization + embeddings.

    Returns:
      - merges: list of (keep_id, drop_id, score, strength)
      - clusters: grouped similar stories
    """

    result = dedupe_stories(payload.stories)

    data = DedupeResponse(dedupe=result)

    return {
        "ok": True,
        "data": data.model_dump(),
    }


@router.post("/coverage")
async def validate_coverage(payload: CoverageRequest):
    """
    L4 Phase 3: coverage auditing against domain ontology + journey catalog + NFR categories.

    Uses:
      - domain (for journeys)
      - ontology_ref (for roles)
      - story tags (for NFR categories)
    """

    result = compute_coverage(
        stories=payload.stories,
        domain=payload.domain,
        ontology_ref=payload.ontology_ref,
    )

    data = CoverageResponse(coverage=result)

    return {
        "ok": True,
        "data": data.model_dump(),
    }
