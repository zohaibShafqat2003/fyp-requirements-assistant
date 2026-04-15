# -*- coding: utf-8 -*-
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
from validate.rules import score_invest, score_iso, aggregate_scores, check_persona_story_alignment, check_weak_acs
from validate.nfr_linker import check_nfr_over_linking
from validate.cross_checks import (
    check_empty_story_mapping,
    check_over_broad_task_mapping,
    check_role_catalogue_consistency,
    run_cross_artifact_checks,
)
from validate.grounding import evaluate_rag_grounding
from maf.agents.normalize_guard import resolve_persona_to_canonical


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
    core_journeys: list[str] | None = None,
    dev_plan: dict[str, Any] | None = None,
    uiux_pack: dict[str, Any] | None = None,
    key_personas: list[str] | None = None,
    rag_hits: list[dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    _normalized_stories: list[dict[str, Any]] = []
    _allowed_roles = sorted({str(r).strip() for r in (key_personas or []) if str(r).strip()})
    for s in stories:
        s_norm = dict(s)
        persona = str(s_norm.get("persona") or "").strip()
        if persona and _allowed_roles:
            resolved, mapped, reason = resolve_persona_to_canonical(
                raw_role=persona,
                allowed_roles=_allowed_roles,
                domain_id=domain,
            )
            if mapped:
                s_norm["persona"] = resolved
            elif reason.startswith("unresolved"):
                s_norm["_persona_resolution_reason"] = reason
        _normalized_stories.append(s_norm)

    vstories = [_to_story_for_validation(s) for s in _normalized_stories]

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

        # ── Persona / story alignment check ──────────────────────────────────
        alignment_issue = check_persona_story_alignment(story)
        if alignment_issue:
            notes.append(alignment_issue)

        # ── Per-story derived fields ─────────────────────────────────────────
        _s_avg_invest, _s_avg_iso, _s_status, _s_thresh = aggregate_scores(inv, iso)
        _s_avg_score = round((_s_avg_invest / 6.0 + _s_avg_iso / 5.0) / 2.0, 4)

        story_scores.append(
            StoryQuality(
                story_id=story.id,
                invest=inv,
                iso=iso,
                notes=notes,
                avg_score=_s_avg_score,
                status=_s_status,
                thresholds_met=_s_thresh,
            )
        )

    avg_invest, avg_iso, status, thresholds_met = aggregate_scores(invest_scores, iso_scores)

    # ── Per-story status counts ──────────────────────────────────────────
    _passed = sum(1 for sq in story_scores if sq.status == "pass")
    _warned = sum(1 for sq in story_scores if sq.status == "warn")
    _failed = sum(1 for sq in story_scores if sq.status == "fail")

    global_summary = GlobalQualitySummary(
        avg_invest=avg_invest,
        avg_iso=avg_iso,
        status=status,
        thresholds_met=thresholds_met,
        total_stories=len(vstories),
        passed=_passed,
        warned=_warned,
        failed=_failed,
    )

    ambiguity_findings = detect_ambiguities(vstories)

    # ── NFR over-linking detection ───────────────────────────────────────────
    nfr_overlink_warning = check_nfr_over_linking(_normalized_stories)

    # ── Weak-AC detection ────────────────────────────────────────────────────
    weak_ac_findings = check_weak_acs(_normalized_stories)
    weak_ac_story_count = len(weak_ac_findings)
    total_weak_acs = sum(f["count"] for f in weak_ac_findings)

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
    if nfr_overlink_warning:
        recommendations.append(nfr_overlink_warning)
    if weak_ac_findings:
        recommendations.append(
            f"Weak acceptance criteria detected in {weak_ac_story_count} stories "
            f"({total_weak_acs} weak ACs total). Replace generic confirmations with "
            f"validation rules, RBAC constraints, state changes, or audit behaviours."
        )

    # ── Cross-artefact checks (dev plan + UIUX contracts) ────────────────
    for w in check_empty_story_mapping(dev_plan):
        recommendations.append(w)
    for w in check_over_broad_task_mapping(dev_plan, total_stories=len(vstories)):
        recommendations.append(w)
    story_persona_set = {(s.persona or "").strip().lower() for s in vstories if s.persona}
    for w in check_role_catalogue_consistency(uiux_pack, story_personas=story_persona_set, key_personas=key_personas):
        recommendations.append(w)

    report = QualityReport(
        story_scores=story_scores,
        global_summary=global_summary,
        ambiguity_findings=ambiguity_findings,
        recommendations=recommendations,
    )

    dedupe = dedupe_stories(vstories)
    coverage = compute_coverage(
        vstories,
        domain=domain,
        ontology_ref=ontology_ref,
        expected_journeys=core_journeys or None,
        expected_roles=key_personas or None,
    )

    # ── Downgrade global_summary.status if high-severity coverage gaps exist ──
    _coverage_gaps = coverage.gaps if hasattr(coverage, "gaps") else []
    _high_sev = sum(
        1 for g in _coverage_gaps
        if str(getattr(g, "severity", "") or "").lower() == "high"
    )
    if _high_sev > 0 and global_summary.status == "pass":
        global_summary = GlobalQualitySummary(
            avg_invest=global_summary.avg_invest,
            avg_iso=global_summary.avg_iso,
            status="warn",
            thresholds_met=global_summary.thresholds_met,
            total_stories=global_summary.total_stories,
            passed=global_summary.passed,
            warned=global_summary.warned,
            failed=global_summary.failed,
        )
        report = QualityReport(
            story_scores=story_scores,
            global_summary=global_summary,
            ambiguity_findings=ambiguity_findings,
            recommendations=recommendations,
        )

    gaps = GapReport(dedupe=dedupe, coverage=coverage)

    # ── Phase 4: Cross-artifact traceability check ───────────────────────────
    _uiux_dict = uiux_pack if isinstance(uiux_pack, dict) else (
        uiux_pack.model_dump() if hasattr(uiux_pack, "model_dump") else None
    )
    _devplan_dict = dev_plan if isinstance(dev_plan, dict) else (
        dev_plan.model_dump() if hasattr(dev_plan, "model_dump") else None
    )
    cross_report = run_cross_artifact_checks(
        stories=_normalized_stories,
        uiux_pack=_uiux_dict,
        dev_plan=_devplan_dict,
    )
    # Apply orphan routing policy: >10% orphan rate or any high-severity → warn
    _total_artifacts = max(
        len(((_uiux_dict or {}).get("screens") or []))
        + len(((_uiux_dict or {}).get("ui_contracts") or []))
        + len(((_devplan_dict or {}).get("api_endpoints") or ((_devplan_dict or {}).get("endpoints") or [])))
        + len(stories or []),
        1,
    )
    _orphan_rate = cross_report.orphan_count / _total_artifacts
    if (cross_report.high_severity_count > 0 or _orphan_rate > 0.10) and global_summary.status == "pass":
        global_summary = GlobalQualitySummary(
            avg_invest=global_summary.avg_invest,
            avg_iso=global_summary.avg_iso,
            status="warn",
            thresholds_met=global_summary.thresholds_met,
            total_stories=global_summary.total_stories,
            passed=global_summary.passed,
            warned=global_summary.warned,
            failed=global_summary.failed,
        )
    for issue in cross_report.issues:
        recommendations.append(
            f"TRACE {issue.severity.upper()}: {issue.message}"
        )
    report_dict = report.model_dump()
    report_dict["cross_artifact_report"] = cross_report.model_dump()

    # ── Phase 5: Grounding gates (coverage, unsupported critical, collapse, domain consistency)
    rag_grounding = evaluate_rag_grounding(
        domain=domain,
        stories=_normalized_stories,
        uiux_pack=_uiux_dict,
        dev_plan=_devplan_dict,
        rag_hits=rag_hits,
    )
    report_dict["rag_grounding"] = rag_grounding

    gates = rag_grounding.get("gates") or {}
    if not bool(gates.get("overall_pass", True)):
        gs = dict(report_dict.get("global_summary") or {})
        gs["status"] = "fail"
        gs["thresholds_met"] = False
        report_dict["global_summary"] = gs
        if not bool(gates.get("coverage_pass", True)):
            recommendations.append("GROUNDING FAIL: Evidence coverage thresholds not met for BA/UI/LeadDev outputs.")
        if not bool(gates.get("unsupported_critical_pass", True)):
            recommendations.append("GROUNDING FAIL: Unsupported critical items detected; block release until supported evidence is linked.")
        if not bool(gates.get("dominant_evidence_pass", True)):
            recommendations.append("GROUNDING FAIL: Dominant-evidence collapse detected; diversify evidence support across outputs.")
        if not bool(gates.get("domain_consistency_pass", True)):
            recommendations.append("GROUNDING FAIL: Domain mismatch detected between output evidence and active run domain.")

    return report_dict, gaps.model_dump()


async def run_validator_agent(
    *,
    db: Any,
    session_id: str,
    run_id: str,
    node_id: str,
    stories: list[dict[str, Any]],
    domain: str | None,
    ontology_ref: str | None,
    core_journeys: list[str] | None = None,
    rag_hits: list[dict[str, Any]] | None = None,
    rag_manifest_hash: str | None = None,
    dev_plan: dict[str, Any] | None = None,
    uiux_pack: dict[str, Any] | None = None,
    key_personas: list[str] | None = None,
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
        core_journeys=core_journeys,
        dev_plan=dev_plan,
        uiux_pack=uiux_pack,
        key_personas=key_personas,
        rag_hits=list(rag_hits or []),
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
