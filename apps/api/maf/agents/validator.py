# -*- coding: utf-8 -*-
from __future__ import annotations

import os
from time import perf_counter
from typing import Any

from orchestrator.trace import emit_trace

from maf.agents.normalize_guard import resolve_persona_to_canonical
from validate.ambiguity import detect_ambiguities
from validate.coverage import compute_coverage
from validate.cross_checks import (
    check_empty_story_mapping,
    check_over_broad_task_mapping,
    check_role_catalogue_consistency,
    run_cross_artifact_checks,
)
from validate.dedupe import dedupe_stories
from validate.grounding import evaluate_rag_grounding
from validate.models import (
    GapFixAdvice,
    GapReport,
    GlobalQualitySummary,
    QualityReport,
    RepairAdvice,
    StoryFixAdvice,
    StoryForValidation,
    StoryQuality,
    ValidationReason,
)
from validate.nfr_linker import check_nfr_over_linking
from validate.rules import (
    aggregate_scores,
    check_persona_story_alignment,
    check_weak_acs,
    score_invest,
    score_iso,
)


def _to_story_for_validation(story_dict: dict[str, Any]) -> StoryForValidation:
    """Normalize story dict before validation, adding fallbacks for missing fields."""
    d = dict(story_dict)
    if not d.get("story"):
        d["story"] = (
            d.get("description")
            or d.get("user_story")
            or d.get("narrative")
            or d.get("as_a")
            or f"As a user, I want {d.get('title', 'this feature')}."
        )
    return StoryForValidation(**d)


def _add_reason(
    reasons: list[ValidationReason],
    *,
    code: str,
    severity: str,
    message: str,
    evidence: list[str] | None = None,
    suggested_fix: str | None = None,
) -> None:
    reasons.append(
        ValidationReason(
            code=code,
            severity=severity,  # type: ignore[arg-type]
            message=message,
            evidence=list(evidence or []),
            suggested_fix=suggested_fix,
        )
    )


def _story_blob(story: dict[str, Any]) -> str:
    return " ".join(
        [
            str(story.get("title") or ""),
            str(story.get("story") or ""),
            str(story.get("objective") or ""),
            str(story.get("business_value") or ""),
            " ".join(str(x) for x in list(story.get("ac") or [])),
            " ".join(str(x) for x in list(story.get("tags") or [])),
        ]
    ).lower()


def _looks_like_nfr_only_story(story: dict[str, Any]) -> bool:
    title = str(story.get("title") or "").lower()
    story_text = str(story.get("story") or "").lower()
    objective = str(story.get("objective") or "").lower()

    flow = [
        str(x).strip()
        for x in list(story.get("flow") or [])
        if str(x).strip()
    ]
    selected_flows = [
        str(x).strip()
        for x in list(story.get("selected_flow_refs") or [])
        if str(x).strip()
    ]
    primary_action = str(story.get("primary_action") or "").strip()

    nfr_terms = {
        "performance",
        "reliability",
        "availability",
        "scalability",
        "latency",
        "uptime",
        "throughput",
        "response time",
        "peak load",
        "fault tolerance",
        "error rate",
    }

    has_nfr_text = any(
        term in title or term in story_text or term in objective
        for term in nfr_terms
    )
    has_functional_shape = (
        len(flow) >= 3
        or bool(selected_flows)
        or bool(primary_action)
    )

    return has_nfr_text and not has_functional_shape


def _detect_role_drift_in_story(story: dict[str, Any], allowed_roles: list[str]) -> list[ValidationReason]:
    persona = str(story.get("persona") or "").strip()
    if not persona:
        return []
    persona_low = persona.lower()
    role_map = {str(r).strip().lower(): str(r).strip() for r in list(allowed_roles or []) if str(r).strip()}
    if not role_map:
        return []
    blob = _story_blob(story)
    findings: list[ValidationReason] = []
    for role_low, role_orig in role_map.items():
        if role_low == persona_low:
            continue
        if role_low and role_low in blob:
            _add_reason(
                findings,
                code="role_drift_in_story_content",
                severity="warn",
                message=f"Story persona is '{persona}' but content references another canonical role '{role_orig}'.",
                evidence=[role_orig],
                suggested_fix=f"Rewrite ownership so only '{persona}' is responsible, or change persona if needed.",
            )
    return findings


def _traceability_reasons(story: dict[str, Any]) -> list[ValidationReason]:
    findings: list[ValidationReason] = []
    sid = str(story.get("id") or "").strip()
    links = story.get("links") if isinstance(story.get("links"), dict) else {}
    trace_hints = story.get("trace_hints") if isinstance(story.get("trace_hints"), dict) else {}
    rag_link_ids = list(links.get("rag_hit_ids") or [])
    evidence_ids = list(story.get("evidence_ids") or rag_link_ids)
    api_hints = list(trace_hints.get("api_hints") or [])
    screen_hints = list(trace_hints.get("screen_hints") or [])
    entities = list(story.get("entities") or [])

    if not evidence_ids:
        _add_reason(
            findings,
            code="missing_evidence",
            severity="warn",
            message="Story has no evidence_ids or RAG link IDs.",
            evidence=[sid],
            suggested_fix="Attach at least one evidence_id/rag_hit_id, or explicitly mark grounding as unverified.",
        )
    if not api_hints or not screen_hints or not entities:
        _add_reason(
            findings,
            code="missing_trace_hints",
            severity="warn",
            message="Story traceability hints are incomplete (api_hints/screen_hints/entities).",
            evidence=[sid],
            suggested_fix="Add api_hints, screen_hints, and entities for downstream UIUX/LeadDev mapping.",
        )
    return findings


def _persona_unresolved_strict_mode() -> bool:
    return str(os.getenv("BA_PERSONA_UNRESOLVED_STRICT", "1")).strip().lower() not in {"0", "false", "no"}


def _semantic_drift_reasons(story: dict[str, Any], allowed_roles: list[str]) -> list[ValidationReason]:
    persona = str(story.get("persona") or "").strip()
    if not persona:
        return []

    persona_low = persona.lower()
    role_map = {
        str(r).strip().lower(): str(r).strip()
        for r in list(allowed_roles or [])
        if str(r).strip()
    }
    findings: list[ValidationReason] = []

    objective_blob = " ".join(
        [
            str(story.get("objective") or ""),
            str(story.get("business_value") or ""),
        ]
    ).lower()
    flow_blob = " ".join(str(x) for x in list(story.get("flow") or [])).lower()
    ac_blob = " ".join(str(x) for x in list(story.get("ac") or [])).lower()
    flow_ac_blob = " ".join([flow_blob, ac_blob]).strip()

    drift_roles_in_objective: list[str] = []
    drift_roles_in_flow: list[str] = []
    for role_low, role_orig in role_map.items():
        if not role_low or role_low == persona_low:
            continue
        if role_low in objective_blob:
            drift_roles_in_objective.append(role_orig)
        if role_low in flow_ac_blob:
            drift_roles_in_flow.append(role_orig)

    if drift_roles_in_objective:
        _add_reason(
            findings,
            code="persona_objective_role_drift",
            severity="warn",
            message=(
                f"Story persona is '{persona}' but objective/business value appears to assign ownership to "
                f"{', '.join(sorted(set(drift_roles_in_objective)))}."
            ),
            evidence=sorted(set(drift_roles_in_objective))[:3],
            suggested_fix="Rewrite objective/business value so ownership matches persona, or split into persona-specific stories.",
        )

    if drift_roles_in_flow:
        _add_reason(
            findings,
            code="persona_flow_role_drift",
            severity="warn",
            message=(
                f"Story persona is '{persona}' but flow/acceptance criteria include actions for "
                f"{', '.join(sorted(set(drift_roles_in_flow)))}."
            ),
            evidence=sorted(set(drift_roles_in_flow))[:3],
            suggested_fix="Move other-role actions into separate stories or rewrite flow/AC so the story persona performs the actions.",
        )

    staff_personas = {
        "doctor",
        "nurse",
        "receptionist",
        "hospital admin",
        "pharmacist",
        "lab technician",
    }
    profile_self_terms = {
        "update my personal",
        "update personal and medical information",
        "update my medical information",
        "edit my profile",
        "my personal profile",
        "my medical profile",
    }
    subject_blob = " ".join(
        [
            str(story.get("title") or ""),
            str(story.get("story") or ""),
            str(story.get("objective") or ""),
            flow_blob,
            ac_blob,
        ]
    ).lower()
    if persona_low in staff_personas and any(term in subject_blob for term in profile_self_terms):
        _add_reason(
            findings,
            code="persona_subject_domain_drift",
            severity="warn",
            message=(
                f"Story persona '{persona}' appears to describe patient self-profile maintenance behavior."
            ),
            evidence=[persona],
            suggested_fix="Either change persona to Patient for self-profile behavior, or rewrite to a staff-owned workflow.",
        )

    return findings


def _recommended_action_for_reason_codes(issue_codes: list[str]) -> str:
    codes = {str(c).strip() for c in list(issue_codes or []) if str(c).strip()}
    if "nfr_story_empty_flow" in codes or "nfr_story_should_be_derived_nfr" in codes:
        return "convert_to_derived_nfr_or_patch_existing_story"
    if "weak_acceptance_criteria" in codes or "ambiguous_term" in codes:
        return "add_acceptance_criterion"
    if "role_drift_in_story_content" in codes or "persona_story_mismatch" in codes:
        return "update_story"
    if "unresolved_persona_role_match" in codes:
        return "update_story"
    if "missing_evidence" in codes or "missing_trace_hints" in codes:
        return "add_traceability"
    if "duplicate_story" in codes:
        return "dedupe_merge"
    return "update_story"


def _nfr_repair_changes(category: str) -> list[str]:
    category = str(category or "").strip().lower()
    templates = {
        "performance": [
            "Add tag 'performance' to a relevant functional story.",
            "Add AC: System response time must be under 2 seconds at P95 under normal load.",
            "Add linked_nfr_id: NFR-PERF-PATCH.",
        ],
        "reliability": [
            "Add tag 'reliability' to a critical clinical/lab/prescription story.",
            "Add AC: Operation must be idempotent and prevent duplicate records during retry.",
            "Add linked_nfr_id: NFR-REL-PATCH.",
        ],
        "scalability": [
            "Add tag 'scalability' to billing, queue, prescription, or dashboard story.",
            "Add AC: Workflow must support expected peak load without exceeding defined P95 latency.",
            "Add linked_nfr_id: NFR-SCALE-PATCH.",
        ],
        "availability": [
            "Add tag 'availability' to emergency, portal, or critical workflow story.",
            "Add AC: Critical workflow remains available with 99.9 percent uptime over a rolling 30-day window.",
            "Add linked_nfr_id: NFR-AVAIL-PATCH.",
        ],
    }
    return templates.get(
        category,
        [
            f"Add tag '{category}' to an existing relevant functional story.",
            f"Add measurable acceptance criterion for {category}.",
            f"Add linked_nfr_id for {category}.",
        ],
    )


def _select_target_stories_for_nfr(
    *,
    nfr_category: str,
    stories: list[dict[str, Any]],
    limit: int = 2,
) -> list[str]:
    category = str(nfr_category or "").strip().lower()
    keyword_map = {
        "performance": ["appointment", "queue", "lookup", "billing", "invoice", "search", "portal"],
        "reliability": ["lab", "result", "critical", "clinical", "prescription", "handoff"],
        "scalability": ["dispense", "billing", "queue", "appointment", "invoice", "dashboard"],
        "availability": ["emergency", "admission", "critical", "portal", "lab", "patient"],
        "security": ["access", "rbac", "audit", "consent", "record"],
        "usability": ["portal", "booking", "registration", "dashboard", "form"],
    }
    keywords = keyword_map.get(category, [])
    scored: list[tuple[int, str]] = []
    for story in list(stories or []):
        story_id = str(story.get("id") or "").strip()
        if not story_id:
            continue
        blob = " ".join(
            [
                str(story.get("title") or ""),
                str(story.get("story") or ""),
                str(story.get("objective") or ""),
                str(story.get("journey") or ""),
                str(story.get("capability_name") or ""),
                " ".join(str(t) for t in list(story.get("tags") or [])),
                " ".join(str(f) for f in list(story.get("selected_flow_refs") or [])),
            ]
        ).lower()
        score = sum(1 for kw in keywords if kw in blob)
        if len(list(story.get("flow") or [])) >= 3:
            score += 2
        if len(list(story.get("ac") or [])) >= 3:
            score += 2
        if list(story.get("evidence_ids") or []) or list(((story.get("links") or {}).get("rag_hit_ids") or [])):
            score += 1
        if score > 0:
            scored.append((score, story_id))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [story_id for _, story_id in scored[:limit]]


def _build_deterministic_repair_advice(
    *,
    quality_report: dict[str, Any],
    gap_report: dict[str, Any],
    stories: list[dict[str, Any]],
    key_personas: list[str] | None = None,
    core_journeys: list[str] | None = None,
) -> RepairAdvice:
    del key_personas, core_journeys
    story_fix_plan: list[StoryFixAdvice] = []
    gap_fix_plan: list[GapFixAdvice] = []
    priority_fixes: list[str] = []

    story_scores = list(quality_report.get("story_scores") or [])
    coverage = dict(gap_report.get("coverage") or {})
    gaps = list(coverage.get("gaps") or [])

    for score in story_scores:
        if isinstance(score, StoryQuality):
            story_id = score.story_id
            reasons = list(score.reasons or [])
            status = str(score.status or "")
            blocker = bool(score.blocker)
        else:
            score_d = dict(score or {})
            story_id = str(score_d.get("story_id") or "").strip()
            reasons = list(score_d.get("reasons") or [])
            status = str(score_d.get("status") or "")
            blocker = any(str((r or {}).get("severity") or "") == "fail" for r in reasons if isinstance(r, dict))

        if not story_id or not reasons:
            continue
        issue_codes = []
        recommended_changes: list[str] = []
        has_fail = False
        for r in reasons:
            if isinstance(r, ValidationReason):
                if r.code:
                    issue_codes.append(str(r.code))
                if r.suggested_fix:
                    recommended_changes.append(str(r.suggested_fix))
                if str(r.severity or "") == "fail":
                    has_fail = True
            elif isinstance(r, dict):
                code = str(r.get("code") or "").strip()
                if code:
                    issue_codes.append(code)
                fix = str(r.get("suggested_fix") or "").strip()
                if fix:
                    recommended_changes.append(fix)
                if str(r.get("severity") or "").strip().lower() == "fail":
                    has_fail = True
        if not issue_codes:
            continue
        priority = "high" if (blocker or has_fail) else ("medium" if status == "warn" else "low")
        story_fix_plan.append(
            StoryFixAdvice(
                story_id=story_id,
                priority=priority,  # type: ignore[arg-type]
                issue_codes=sorted(set(issue_codes))[:8],
                root_cause="; ".join(sorted(set(issue_codes))[:4]),
                recommended_action=_recommended_action_for_reason_codes(issue_codes),  # type: ignore[arg-type]
                recommended_changes=list(dict.fromkeys(recommended_changes))[:5],
            )
        )

    nfr_gap_ids = {"performance", "reliability", "scalability", "availability", "security", "usability"}
    for gap in gaps:
        if not isinstance(gap, dict):
            continue
        gap_type = str(gap.get("type") or gap.get("gap_type") or "").strip()
        gap_id = str(gap.get("id") or gap.get("name") or gap.get("category") or "").strip()
        severity = str(gap.get("severity") or "medium").strip().lower()
        if not gap_id:
            continue
        priority = "high" if severity == "high" else ("medium" if severity == "medium" else "low")
        if gap_type in {"nfr_category", "nfr", "missing_nfr"} or gap_id.lower() in nfr_gap_ids:
            target_story_ids = _select_target_stories_for_nfr(
                nfr_category=gap_id,
                stories=stories,
                limit=2,
            )
            gap_fix_plan.append(
                GapFixAdvice(
                    gap_type="nfr_category",
                    gap_id=gap_id.lower(),
                    priority=priority,  # type: ignore[arg-type]
                    recommended_action="patch_existing_story",  # type: ignore[arg-type]
                    target_story_ids=target_story_ids,
                    preferred_ops=["add_tag", "add_acceptance_criterion", "add_derived_nfr"],
                    rationale=(
                        f"Missing NFR category '{gap_id}' should be repaired by adding measurable acceptance criteria "
                        "and tags to existing functional stories, not by creating standalone NFR-only stories."
                    ),
                    recommended_changes=_nfr_repair_changes(gap_id.lower()),
                )
            )
            continue

        gap_fix_plan.append(
            GapFixAdvice(
                gap_type=(gap_type or "coverage_gap"),
                gap_id=gap_id,
                priority=priority,  # type: ignore[arg-type]
                recommended_action="add_or_update_story",  # type: ignore[arg-type]
                target_story_ids=[],
                preferred_ops=["update_story", "add_story"],
                rationale=f"Coverage gap detected for {gap_id}.",
                recommended_changes=[],
            )
        )

    if gap_fix_plan:
        priority_fixes.append(f"Resolve {len(gap_fix_plan)} coverage gaps before final compose.")
    nfr_gaps = [g for g in gap_fix_plan if str(g.gap_type) == "nfr_category"]
    if nfr_gaps:
        priority_fixes.append(
            "Patch missing NFR categories using existing functional stories; avoid standalone NFR-only stories."
        )
    if story_fix_plan:
        priority_fixes.append(f"Repair {len(story_fix_plan)} warned/failed stories using reason-code guidance.")

    return RepairAdvice(
        summary=(
            f"Generated deterministic repair advice for {len(story_fix_plan)} story issues and "
            f"{len(gap_fix_plan)} coverage gaps."
        ),
        priority_fixes=priority_fixes,
        story_fix_plan=story_fix_plan[:100],
        gap_fix_plan=gap_fix_plan[:100],
    )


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
    _persona_unresolved_by_story: dict[str, dict[str, Any]] = {}
    _persona_unresolved_items: list[dict[str, Any]] = []
    _allowed_roles = sorted({str(r).strip() for r in (key_personas or []) if str(r).strip()})
    for story in stories:
        s_norm = dict(story)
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
        links = dict(s_norm.get("links") or {})
        persona_repair = dict(links.get("persona_repair") or {})
        if bool(persona_repair.get("needed")):
            sid = str(s_norm.get("id") or "")
            marker = {
                "story_id": sid,
                "reason": str(persona_repair.get("reason") or "no_confident_role_match"),
                "confidence": float(persona_repair.get("confidence") or 0.0),
                "candidates": list(persona_repair.get("candidates") or []),
            }
            _persona_unresolved_by_story[sid] = marker
            _persona_unresolved_items.append(marker)
        _normalized_stories.append(s_norm)

    vstories = [_to_story_for_validation(s) for s in _normalized_stories]
    story_raw_by_id = {str(s.get("id") or ""): s for s in _normalized_stories if str(s.get("id") or "")}

    ambiguity_findings = detect_ambiguities(vstories)
    ambiguity_by_story: dict[str, list[str]] = {}
    for finding in ambiguity_findings:
        ambiguity_by_story.setdefault(str(finding.story_id), []).append(str(finding.term))

    weak_ac_findings = check_weak_acs(_normalized_stories)
    weak_ac_by_story = {str(f.get("story_id") or ""): f for f in weak_ac_findings}
    weak_ac_story_count = len(weak_ac_findings)
    total_weak_acs = sum(int(f.get("count") or 0) for f in weak_ac_findings)

    invest_scores = []
    iso_scores = []
    story_scores: list[StoryQuality] = []

    for story in vstories:
        inv = score_invest(story)
        iso = score_iso(story)
        invest_scores.append(inv)
        iso_scores.append(iso)

        raw_story = story_raw_by_id.get(story.id, {})
        notes: list[str] = []
        reasons: list[ValidationReason] = []
        unresolved_marker = _persona_unresolved_by_story.get(story.id)
        unresolved_alias = str(raw_story.get("_persona_resolution_reason") or "").strip().startswith("unresolved")
        if unresolved_marker or unresolved_alias:
            strict_persona_gate = _persona_unresolved_strict_mode()
            _add_reason(
                reasons,
                code="unresolved_persona_role_match",
                severity="fail" if strict_persona_gate else "warn",
                message="Persona ownership is unresolved and requires confidence-gated repair.",
                evidence=[story.id],
                suggested_fix="Run gap repair with persona confidence gating; assign only when confidence meets threshold.",
            )

        if inv.total_invest < 4.3:
            notes.append("INVEST score below recommended threshold (4.3).")
            _add_reason(
                reasons,
                code="low_invest_score",
                severity="warn",
                message="INVEST score below recommended threshold (4.3).",
                evidence=[f"{inv.total_invest:.2f}"],
                suggested_fix="Split broad stories and strengthen acceptance criteria.",
            )
        if iso.total_iso < 3.5:
            notes.append("ISO-29148 quality score is relatively low; review clarity and verifiability.")
            _add_reason(
                reasons,
                code="low_iso_score",
                severity="warn",
                message="ISO-29148 score below recommended threshold (3.5).",
                evidence=[f"{iso.total_iso:.2f}"],
                suggested_fix="Reduce ambiguity and add measurable verifiable assertions.",
            )

        alignment_issue = check_persona_story_alignment(story)
        if alignment_issue:
            notes.append(alignment_issue)
            _add_reason(
                reasons,
                code="persona_story_mismatch",
                severity="warn",
                message=alignment_issue,
                evidence=[story.id],
                suggested_fix="Align persona field with the 'As a ...' clause.",
            )

        weak_ac = weak_ac_by_story.get(story.id)
        if weak_ac:
            _add_reason(
                reasons,
                code="weak_acceptance_criteria",
                severity="warn",
                message=f"{weak_ac.get('count')} weak acceptance criteria detected.",
                evidence=[str(x) for x in list(weak_ac.get("weak_acs") or [])[:3]],
                suggested_fix="Replace generic confirmations with measurable RBAC/state/audit checks.",
            )

        for term in list(ambiguity_by_story.get(story.id) or []):
            _add_reason(
                reasons,
                code="ambiguous_term",
                severity="warn",
                message=f"Ambiguous term detected: '{term}'.",
                evidence=[term],
                suggested_fix="Use measurable targets instead of ambiguous wording.",
            )

        if not list(raw_story.get("flow") or []):
            _add_reason(
                reasons,
                code="empty_flow",
                severity="warn",
                message="Story has empty flow steps.",
                evidence=[story.id],
                suggested_fix="Add at least 3 ordered flow steps.",
            )

        is_nfr_like = _looks_like_nfr_only_story(raw_story)
        if is_nfr_like and not list(raw_story.get("flow") or []):
            _add_reason(
                reasons,
                code="nfr_story_empty_flow",
                severity="fail",
                message="NFR-like story has empty flow and should be derived NFR/control.",
                evidence=[story.id],
                suggested_fix="Convert to derived_nfr/nfr_control or add full functional flow and measurable AC.",
            )
        elif is_nfr_like:
            _add_reason(
                reasons,
                code="nfr_story_should_be_derived_nfr",
                severity="warn",
                message="Story appears NFR-only and may be better as derived NFR/control.",
                evidence=[story.id],
                suggested_fix="Attach NFR criteria to a functional story or record as derived NFR.",
            )

        reasons.extend(_detect_role_drift_in_story(raw_story, _allowed_roles))
        reasons.extend(_semantic_drift_reasons(raw_story, _allowed_roles))
        reasons.extend(_traceability_reasons(raw_story))

        _s_avg_invest, _s_avg_iso, _s_status, _s_thresh = aggregate_scores(inv, iso)
        _s_avg_score = round((_s_avg_invest / 6.0 + _s_avg_iso / 5.0) / 2.0, 4)

        _has_fail = any(r.severity == "fail" for r in reasons)
        _has_warn = any(r.severity == "warn" for r in reasons)
        if _has_fail:
            _s_status = "fail"
            _s_thresh = False
        elif _has_warn and _s_status == "pass":
            _s_status = "warn"

        story_scores.append(
            StoryQuality(
                story_id=story.id,
                invest=inv,
                iso=iso,
                notes=notes,
                avg_score=_s_avg_score,
                status=_s_status,
                thresholds_met=_s_thresh,
                reasons=reasons,
                blocker=_has_fail,
            )
        )

    avg_invest, avg_iso, status, thresholds_met = aggregate_scores(invest_scores, iso_scores)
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
    nfr_overlink_warning = check_nfr_over_linking(_normalized_stories)
    if nfr_overlink_warning:
        recommendations.append(nfr_overlink_warning)
    if weak_ac_findings:
        recommendations.append(
            f"Weak acceptance criteria detected in {weak_ac_story_count} stories "
            f"({total_weak_acs} weak ACs total). Replace generic confirmations with "
            f"validation rules, RBAC constraints, state changes, or audit behaviours."
        )

    for warning in check_empty_story_mapping(dev_plan):
        recommendations.append(warning)
    for warning in check_over_broad_task_mapping(dev_plan, total_stories=len(vstories)):
        recommendations.append(warning)
    story_persona_set = {(s.persona or "").strip().lower() for s in vstories if s.persona}
    for warning in check_role_catalogue_consistency(uiux_pack, story_personas=story_persona_set, key_personas=key_personas):
        recommendations.append(warning)

    dedupe = dedupe_stories(vstories)
    coverage = compute_coverage(
        vstories,
        domain=domain,
        ontology_ref=ontology_ref,
        expected_journeys=core_journeys or None,
        expected_roles=key_personas or None,
    )
    gaps = GapReport(dedupe=dedupe, coverage=coverage)
    repair_advice = _build_deterministic_repair_advice(
        quality_report={"story_scores": [sq.model_dump() for sq in story_scores]},
        gap_report=gaps.model_dump(),
        stories=_normalized_stories,
        key_personas=key_personas,
        core_journeys=core_journeys,
    )

    report = QualityReport(
        story_scores=story_scores,
        global_summary=global_summary,
        ambiguity_findings=ambiguity_findings,
        recommendations=recommendations,
        repair_advice=repair_advice,
    )

    _coverage_gaps = coverage.gaps if hasattr(coverage, "gaps") else []
    _high_sev = sum(1 for g in _coverage_gaps if str(getattr(g, "severity", "") or "").lower() == "high")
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
            repair_advice=repair_advice,
        )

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
        recommendations.append(f"TRACE {issue.severity.upper()}: {issue.message}")

    report_dict = report.model_dump()
    report_dict["cross_artifact_report"] = cross_report.model_dump()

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
        gs_fail = dict(report_dict.get("global_summary") or {})
        gs_fail["status"] = "fail"
        gs_fail["thresholds_met"] = False
        report_dict["global_summary"] = gs_fail
        if not bool(gates.get("coverage_pass", True)):
            recommendations.append("GROUNDING FAIL: Evidence coverage thresholds not met for BA/UI/LeadDev outputs.")
        if not bool(gates.get("unsupported_critical_pass", True)):
            recommendations.append("GROUNDING FAIL: Unsupported critical items detected; block release until supported evidence is linked.")
        if not bool(gates.get("dominant_evidence_pass", True)):
            recommendations.append("GROUNDING FAIL: Dominant-evidence collapse detected; diversify evidence support across outputs.")
        if not bool(gates.get("domain_consistency_pass", True)):
            recommendations.append("GROUNDING FAIL: Domain mismatch detected between output evidence and active run domain.")

    traceability_issue_count = 0
    role_issue_count = 0
    for sq in story_scores:
        for reason in list(sq.reasons or []):
            if reason.code in {"missing_evidence", "missing_trace_hints"}:
                traceability_issue_count += 1
            if reason.code in {"persona_story_mismatch", "role_drift_in_story_content"}:
                role_issue_count += 1

    total_stories = max(1, len(story_scores))
    gaps_list = list(((gaps.model_dump().get("coverage") or {}).get("gaps") or []))
    high_gap_count = sum(1 for g in gaps_list if str(g.get("severity") or "").lower() == "high")
    medium_gap_count = sum(1 for g in gaps_list if str(g.get("severity") or "").lower() == "medium")
    low_gap_count = sum(1 for g in gaps_list if str(g.get("severity") or "").lower() == "low")

    story_quality_score = round((float(avg_invest) + float(avg_iso)) / 11.0, 6)
    coverage_score = max(0.0, round(1.0 - min(1.0, high_gap_count * 0.25 + medium_gap_count * 0.12 + low_gap_count * 0.05), 6))
    role_governance_score = max(0.0, round(1.0 - min(1.0, role_issue_count / total_stories), 6))
    traceability_score = max(0.0, round(1.0 - min(1.0, traceability_issue_count / max(1, total_stories * 3)), 6))
    grounding_score = float((((rag_grounding.get("coverage") or {}).get("overall") or {}).get("ratio") or 0.0))
    grounding_score = max(0.0, min(1.0, round(grounding_score, 6)))

    score_breakdown = {
        "story_quality_score": story_quality_score,
        "coverage_score": coverage_score,
        "role_governance_score": role_governance_score,
        "traceability_score": traceability_score,
        "grounding_score": grounding_score,
    }
    official_quality_score = round(
        0.45 * story_quality_score
        + 0.20 * coverage_score
        + 0.15 * role_governance_score
        + 0.10 * traceability_score
        + 0.10 * grounding_score,
        6,
    )

    gs = dict(report_dict.get("global_summary") or {})
    gs["score_breakdown"] = score_breakdown
    gs["official_quality_score"] = official_quality_score
    report_dict["global_summary"] = gs
    report_dict["recommendations"] = recommendations
    report_dict["repair_advice"] = repair_advice.model_dump()
    report_dict["validator_governance"] = {
        "scoring_source": "deterministic_l4",
        "repair_advice_source": "deterministic",
        "af_advice_used": False,
        "official_score_authoritative": True,
        "score_mutation_allowed": False,
        "strict_persona_ownership": _persona_unresolved_strict_mode(),
        "unresolved_persona_role_match_count": len(_persona_unresolved_items),
        "unresolved_persona_story_ids": [str(x.get("story_id") or "") for x in _persona_unresolved_items if str(x.get("story_id") or "")][:100],
    }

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
