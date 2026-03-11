# -*- coding: utf-8 -*-
"""
Tests for the comprehensive composer integration fix:
- SRS field mismatches (personas, goals, purpose/scope)
- Story fields (objective, flow, linked_nfr_ids) in stories.md + SRS
- Quality detail (per-story scores, ambiguity, recommendations) in SRS
- Gap report Markdown composer
- Traceability CSV linked_nfr_ids column
- SRS risks, core journeys, run notes
"""

import csv
from io import StringIO

from orchestrator.state import ContextPack, StorySet
from schemas import Story
from validate.models import (
    QualityReport, GlobalQualitySummary, StoryQuality,
    InvestScores, IsoScores, AmbiguityFinding,
    GapReport, DedupeResult, CoverageResult, CoverageSummary, GapItem,
    DuplicatePair,
)
from composer.srs import compose_srs
from composer.stories import export_stories_md
from composer.traceability import export_traceability_csv
from composer.gap_report import compose_gap_report


# ── Fixtures ──────────────────────────────────────────────────────────

def _full_context_pack() -> ContextPack:
    return ContextPack(
        domain="hospital",
        main_goals=["Digitise patient records", "Automate appointment scheduling"],
        key_personas=["Doctor", "Nurse", "Patient", "Admin"],
        core_journeys=["patient_registration", "appointment_booking", "lab_results"],
        risks=["Data breach of PHI", "Downtime during peak hours"],
        assumptions=["Hospital has stable internet connectivity"],
    )


def _full_story() -> Story:
    return Story(
        id="story-001",
        journey="appointment_booking",
        persona="Patient",
        title="Book appointment with doctor",
        story="As a Patient, I want to book an appointment so that I can see a doctor.",
        objective="Enable patient self-service scheduling to reduce reception workload",
        flow=[
            "Patient opens appointment page",
            "Patient selects date and doctor",
            "System validates availability",
            "Patient confirms booking",
        ],
        ac=["Patient can view available slots", "Patient can confirm booking"],
        tags=["usability", "scheduling"],
        links={"rag_hit_ids": ["rag-1", "rag-2"]},
        linked_nfr_ids=["NFR-SEC-01", "NFR-PERF-02"],
    )


def _full_story_set() -> StorySet:
    return StorySet(stories=[_full_story()])


def _full_quality_report() -> QualityReport:
    return QualityReport(
        story_scores=[
            StoryQuality(
                story_id="story-001",
                invest=InvestScores(
                    independent=0.8, negotiable=0.7, valuable=0.9,
                    estimable=0.8, small=0.6, testable=0.9,
                    total_invest=4.7,
                ),
                iso=IsoScores(
                    necessary=0.9, unambiguous=0.7, verifiable=0.8,
                    achievable=0.9, traceable=0.8,
                    total_iso=4.1,
                ),
                avg_score=8.8,
                status="pass",
            ),
        ],
        global_summary=GlobalQualitySummary(
            avg_invest=4.7, avg_iso=4.1, status="pass",
            thresholds_met=True, total_stories=1, passed=1,
        ),
        ambiguity_findings=[
            AmbiguityFinding(
                story_id="story-001",
                term="quickly",
                suggestion="Within 2 seconds",
            ),
        ],
        recommendations=["Add explicit error handling for double-booking"],
    )


def _full_gap_report() -> GapReport:
    return GapReport(
        dedupe=DedupeResult(
            merges=[
                DuplicatePair(
                    keep_id="story-001", drop_id="story-009",
                    score=0.95, strength="strong",
                ),
            ],
            clusters=[],
        ),
        coverage=CoverageResult(
            summary=CoverageSummary(
                journeys_covered=["appointment_booking", "patient_registration"],
                journeys_missing=["lab_results"],
                roles_covered=["Patient", "Doctor"],
                roles_missing=["Nurse"],
                nfr_categories_covered=["security", "performance"],
                nfr_categories_missing=["accessibility"],
            ),
            gaps=[
                GapItem(
                    type="journey", id="lab_results",
                    message="No stories cover the lab_results journey",
                    severity="high",
                ),
                GapItem(
                    type="role", id="Nurse",
                    message="Nurse persona has no stories",
                    severity="medium",
                ),
            ],
        ),
    )


def _brief() -> dict:
    return {
        "title": "Hospital Management System",
        "scope": "End-to-end hospital management covering OPD, IPD, labs, and pharmacy.",
        "domain_hint": "hospital",
    }


# ══════════════════════════════════════════════════════════════════════
# SRS – Field Mismatch Tests (GAP 1-3)
# ══════════════════════════════════════════════════════════════════════

def test_srs_renders_personas_from_key_personas():
    """SRS §2.1 should render personas from context_pack.key_personas, not .personas."""
    ctx = _full_context_pack()
    srs = compose_srs(
        context_pack=ctx, story_set=_full_story_set(),
        quality_report=_full_quality_report(),
    ).decode("utf-8")
    assert "**Doctor**" in srs
    assert "**Nurse**" in srs
    assert "**Patient**" in srs
    assert "No personas detected" not in srs


def test_srs_renders_main_goals():
    """SRS §2.2 should render context_pack.main_goals, not .goals."""
    ctx = _full_context_pack()
    srs = compose_srs(
        context_pack=ctx, story_set=_full_story_set(),
        quality_report=_full_quality_report(),
    ).decode("utf-8")
    assert "Digitise patient records" in srs
    assert "Automate appointment scheduling" in srs
    assert "No system goals" not in srs


def test_srs_purpose_uses_brief():
    """SRS §1.1 should use brief.title when available."""
    srs = compose_srs(
        context_pack=_full_context_pack(),
        story_set=_full_story_set(),
        quality_report=_full_quality_report(),
        brief=_brief(),
    ).decode("utf-8")
    assert "Hospital Management System" in srs


def test_srs_scope_uses_brief():
    """SRS §1.2 should use brief.scope when available."""
    srs = compose_srs(
        context_pack=_full_context_pack(),
        story_set=_full_story_set(),
        quality_report=_full_quality_report(),
        brief=_brief(),
    ).decode("utf-8")
    assert "End-to-end hospital management" in srs
    assert "Scope not provided" not in srs


def test_srs_scope_fallback_without_brief():
    """SRS §1.2 should show domain-based scope when no brief."""
    srs = compose_srs(
        context_pack=_full_context_pack(),
        story_set=_full_story_set(),
        quality_report=_full_quality_report(),
    ).decode("utf-8")
    assert "hospital" in srs.lower()


# ══════════════════════════════════════════════════════════════════════
# SRS – Risks & Journeys (GAP 11-12)
# ══════════════════════════════════════════════════════════════════════

def test_srs_renders_risks():
    """SRS §2.4 should render context_pack.risks."""
    srs = compose_srs(
        context_pack=_full_context_pack(),
        story_set=_full_story_set(),
        quality_report=_full_quality_report(),
    ).decode("utf-8")
    assert "Data breach of PHI" in srs
    assert "Downtime during peak hours" in srs


def test_srs_renders_core_journeys():
    """SRS §2.3 should render context_pack.core_journeys."""
    srs = compose_srs(
        context_pack=_full_context_pack(),
        story_set=_full_story_set(),
        quality_report=_full_quality_report(),
    ).decode("utf-8")
    assert "Patient Registration" in srs
    assert "Appointment Booking" in srs
    assert "Lab Results" in srs


# ══════════════════════════════════════════════════════════════════════
# SRS – Story Fields (GAP 4-6, 13)
# ══════════════════════════════════════════════════════════════════════

def test_srs_renders_story_objective():
    """SRS §3 should include story objective."""
    srs = compose_srs(
        context_pack=_full_context_pack(),
        story_set=_full_story_set(),
        quality_report=_full_quality_report(),
    ).decode("utf-8")
    assert "Enable patient self-service scheduling" in srs


def test_srs_renders_story_flow():
    """SRS §3 should include numbered story flow steps."""
    srs = compose_srs(
        context_pack=_full_context_pack(),
        story_set=_full_story_set(),
        quality_report=_full_quality_report(),
    ).decode("utf-8")
    assert "1. Patient opens appointment page" in srs
    assert "2. Patient selects date and doctor" in srs
    assert "3. System validates availability" in srs
    assert "4. Patient confirms booking" in srs


def test_srs_renders_linked_nfr_ids():
    """SRS §3 should include linked NFR IDs."""
    srs = compose_srs(
        context_pack=_full_context_pack(),
        story_set=_full_story_set(),
        quality_report=_full_quality_report(),
    ).decode("utf-8")
    assert "NFR-SEC-01" in srs
    assert "NFR-PERF-02" in srs


def test_srs_renders_story_tags():
    """SRS §3 should include story tags."""
    srs = compose_srs(
        context_pack=_full_context_pack(),
        story_set=_full_story_set(),
        quality_report=_full_quality_report(),
    ).decode("utf-8")
    assert "usability" in srs
    assert "scheduling" in srs


# ══════════════════════════════════════════════════════════════════════
# SRS – Quality Detail (GAP 7-9)
# ══════════════════════════════════════════════════════════════════════

def test_srs_per_story_scores():
    """SRS §4.2 should have per-story INVEST/ISO score table."""
    srs = compose_srs(
        context_pack=_full_context_pack(),
        story_set=_full_story_set(),
        quality_report=_full_quality_report(),
    ).decode("utf-8")
    assert "### 4.2 Per-Story Scores" in srs
    assert "story-001" in srs
    assert "4.7/6" in srs  # INVEST
    assert "4.1/5" in srs  # ISO
    assert "pass" in srs


def test_srs_ambiguity_findings():
    """SRS §4.3 should show ambiguity findings."""
    srs = compose_srs(
        context_pack=_full_context_pack(),
        story_set=_full_story_set(),
        quality_report=_full_quality_report(),
    ).decode("utf-8")
    assert "### 4.3 Ambiguity Findings" in srs
    assert "quickly" in srs
    assert "Within 2 seconds" in srs


def test_srs_recommendations():
    """SRS §4.4 should show quality recommendations."""
    srs = compose_srs(
        context_pack=_full_context_pack(),
        story_set=_full_story_set(),
        quality_report=_full_quality_report(),
    ).decode("utf-8")
    assert "### 4.4 Recommendations" in srs
    assert "double-booking" in srs


# ══════════════════════════════════════════════════════════════════════
# SRS – Gap Report Integration (GAP 10 inline)
# ══════════════════════════════════════════════════════════════════════

def test_srs_inline_gap_report():
    """SRS §7 should render gap report coverage when provided."""
    srs = compose_srs(
        context_pack=_full_context_pack(),
        story_set=_full_story_set(),
        quality_report=_full_quality_report(),
        gap_report=_full_gap_report(),
    ).decode("utf-8")
    assert "### 7.1 Journey Coverage" in srs
    assert "lab_results" in srs  # missing journey
    assert "### 7.2 Role Coverage" in srs
    assert "Nurse" in srs  # missing role
    assert "### 7.4 Gap Details" in srs
    assert "### 7.5 Duplicate Pairs" in srs
    assert "story-009" in srs  # drop_id


def test_srs_gap_report_fallback():
    """SRS §7 should show placeholder when no gap report."""
    srs = compose_srs(
        context_pack=_full_context_pack(),
        story_set=_full_story_set(),
        quality_report=_full_quality_report(),
    ).decode("utf-8")
    assert "gap_report.json" in srs


# ══════════════════════════════════════════════════════════════════════
# SRS – Notes (GAP 15)
# ══════════════════════════════════════════════════════════════════════

def test_srs_includes_run_notes():
    """SRS appendix should include run notes when provided."""
    srs = compose_srs(
        context_pack=_full_context_pack(),
        story_set=_full_story_set(),
        quality_report=_full_quality_report(),
        notes=["Pipeline ran in best-effort mode", "RAG cache was cold"],
    ).decode("utf-8")
    assert "### 8.1 Run Notes" in srs
    assert "best-effort mode" in srs
    assert "RAG cache was cold" in srs


# ══════════════════════════════════════════════════════════════════════
# Stories.md – objective, flow, linked_nfr_ids (GAP 4-6)
# ══════════════════════════════════════════════════════════════════════

def test_stories_md_includes_objective():
    """stories.md should render the objective field."""
    md = export_stories_md(_full_story_set()).decode("utf-8")
    assert "**Objective:** Enable patient self-service scheduling" in md


def test_stories_md_includes_flow():
    """stories.md should render numbered flow steps."""
    md = export_stories_md(_full_story_set()).decode("utf-8")
    assert "**Flow:**" in md
    assert "1. Patient opens appointment page" in md
    assert "4. Patient confirms booking" in md


def test_stories_md_includes_linked_nfr_ids():
    """stories.md should render linked NFR IDs."""
    md = export_stories_md(_full_story_set()).decode("utf-8")
    assert "**Linked NFRs:** NFR-SEC-01, NFR-PERF-02" in md


# ══════════════════════════════════════════════════════════════════════
# Traceability CSV – linked_nfr_ids column (GAP 6)
# ══════════════════════════════════════════════════════════════════════

def test_traceability_csv_has_linked_nfr_ids_column():
    """traceability.csv should have a linked_nfr_ids column."""
    csv_bytes = export_traceability_csv(_full_story_set())
    reader = csv.reader(StringIO(csv_bytes.decode("utf-8")))
    header = next(reader)
    assert "linked_nfr_ids" in header


def test_traceability_csv_linked_nfr_ids_populated():
    """traceability.csv linked_nfr_ids column should contain the IDs."""
    csv_bytes = export_traceability_csv(_full_story_set())
    reader = csv.reader(StringIO(csv_bytes.decode("utf-8")))
    header = next(reader)
    nfr_col = header.index("linked_nfr_ids")
    row = next(reader)
    assert "NFR-SEC-01" in row[nfr_col]
    assert "NFR-PERF-02" in row[nfr_col]


# ══════════════════════════════════════════════════════════════════════
# Gap Report Markdown Composer (GAP 10)
# ══════════════════════════════════════════════════════════════════════

def test_gap_report_md_has_header():
    md = compose_gap_report(_full_gap_report()).decode("utf-8")
    assert "# Gap Report" in md


def test_gap_report_md_coverage_summary():
    md = compose_gap_report(_full_gap_report()).decode("utf-8")
    assert "### 1.1 Journey Coverage" in md
    assert "appointment_booking" in md
    assert "lab_results" in md
    assert "### 1.2 Role Coverage" in md
    assert "Nurse" in md
    assert "### 1.3 NFR Category Coverage" in md
    assert "accessibility" in md


def test_gap_report_md_gap_details():
    md = compose_gap_report(_full_gap_report()).decode("utf-8")
    assert "## 2. Gap Details" in md
    assert "lab_results" in md
    assert "high" in md


def test_gap_report_md_dedupe():
    md = compose_gap_report(_full_gap_report()).decode("utf-8")
    assert "## 3. Deduplication" in md
    assert "story-001" in md
    assert "story-009" in md
    assert "0.95" in md


def test_gap_report_md_empty():
    md = compose_gap_report(None).decode("utf-8")
    assert "No gap report was generated" in md


def test_gap_report_md_deterministic():
    a = compose_gap_report(_full_gap_report())
    b = compose_gap_report(_full_gap_report())
    assert a == b
