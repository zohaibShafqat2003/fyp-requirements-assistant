from __future__ import annotations

from time import perf_counter
from typing import Any

from orchestrator.trace import emit_trace

from validate.ambiguity import detect_ambiguities
from validate.coverage import compute_coverage
from validate.dedupe import dedupe_stories
from validate.models import (
    StoryForValidation,
    QualityReport,
    GlobalQualitySummary,
    StoryQuality,
    GapReport,
)
from validate.rules import score_invest, score_iso, aggregate_scores


def _to_story_for_validation(story_dict: dict[str, Any]) -> StoryForValidation:
    """Normalize story dict before validation, adding fallbacks for missing fields."""
    d = dict(story_dict)
    # Gemini may use 'description', 'user_story', or 'narrative' instead of 'story'
    if not d.get("story"):
        d["story"] = (
            d.get("description")
            or d.get("user_story")
            or d.get("narrative")
            or d.get("as_a")
            or f"As a user, I want {d.get('title', 'this feature')}."
        )
    return StoryForValidation(**d)


def validate_outputs(
    *,
    stories: list[dict[str, Any]],
    domain: str | None,
    ontology_ref: str | None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    vstories = [_to_story_for_validation(s) for s in stories]

    invest_scores = []
    iso_scores = []
    story_scores: list[StoryQuality] = []

    for story in vstories:
        inv = score_invest(story)
        iso = score_iso(story)

        invest_scores.append(inv)
        iso_scores.append(iso)

        notes: list[str] = []
        if inv.total_invest < 4.3:
            notes.append("INVEST score below recommended threshold (4.3).")
        if iso.total_iso < 3.5:
            notes.append("ISO-29148 quality score is relatively low; review clarity and verifiability.")

        story_scores.append(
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
        total_stories=len(vstories),
    )

    ambiguity_findings = detect_ambiguities(vstories)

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
        story_scores=story_scores,
        global_summary=global_summary,
        ambiguity_findings=ambiguity_findings,
        recommendations=recommendations,
    )

    dedupe = dedupe_stories(vstories)
    coverage = compute_coverage(vstories, domain=domain, ontology_ref=ontology_ref)

    gaps = GapReport(dedupe=dedupe, coverage=coverage)

    return report.model_dump(), gaps.model_dump()


async def run_validator_agent(
    *,
    db: Any,
    session_id: str,
    run_id: str,
    node_id: str,
    stories: list[dict[str, Any]],
    domain: str | None,
    ontology_ref: str | None,
    rag_hits: list[dict[str, Any]] | None = None,
    rag_manifest_hash: str | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    t0 = perf_counter()

    await emit_trace(
        db=db,
        session_id=session_id,
        run_id=run_id,
        agent="validator",
        type="agent_started",
        data={
            "node_id": node_id,
            "stories_count": len(stories),
            "domain": domain,
            "rag_hits_count": len(list(rag_hits or [])),
            "rag_manifest_hash": rag_manifest_hash,
        },
        node_id=node_id,
    )

    quality_report, gap_report = validate_outputs(
        stories=stories,
        domain=domain,
        ontology_ref=ontology_ref,
    )

    score = ((quality_report.get("global_summary") or {}).get("avg_invest", 0.0) + (quality_report.get("global_summary") or {}).get("avg_iso", 0.0))
    score_raw = float(score)
    score_norm = score_raw / 11.0

    gaps_count = len(((gap_report.get("coverage") or {}).get("gaps") or []))

    latency_ms = int((perf_counter() - t0) * 1000)

    await emit_trace(
        db=db,
        session_id=session_id,
        run_id=run_id,
        agent="validator",
        type="agent_completed",
        data={
            "node_id": node_id,
            "score_proxy": round(score_raw, 3),
            "score_proxy_raw": round(score_raw, 3),
            "score_proxy_norm": round(score_norm, 6),
            "score_proxy_scale": "normalized_0_1",
            "gaps_count": gaps_count,
        },
        latency_ms=latency_ms,
        node_id=node_id,
    )

    return quality_report, gap_report
