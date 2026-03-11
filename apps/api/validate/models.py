# -*- coding: utf-8 -*-
from __future__ import annotations

from typing import List, Optional, Dict, Any

from pydantic import ConfigDict
from pydantic.aliases import AliasChoices

from pydantic import BaseModel, Field


# -----------------------------
# Input models
# -----------------------------


class StoryForValidation(BaseModel):
    """
    Minimal story shape needed for quality checks.
    You can later align this exactly with your Story contract.
    """

    id: str = Field(..., description="Stable story ID (e.g., story-001)")
    title: str = Field(..., min_length=3)
    story: str = Field(..., min_length=10, description="As a <persona> I want <goal> so that <value>.")
    persona: Optional[str] = Field(None, description="Persona / role for this story")
    journey: Optional[str] = Field(None, description="Journey / flow identifier")
    objective: Optional[str] = Field(None, description="Business objective / goal")
    model_config = ConfigDict(populate_by_name=True)

    ac: List[str] = Field(
        default_factory=list,
        description="Acceptance criteria lines",
        validation_alias=AliasChoices("ac", "acceptance_criteria"),
    )
    tags: List[str] = Field(default_factory=list, description="Additional tags (e.g., performance, security)")

    @property
    def acceptance_criteria(self) -> List[str]:
        return self.ac


class RequirementsValidationRequest(BaseModel):
    """
    Payload for /validate/requirements.
    """

    stories: List[StoryForValidation] = Field(..., min_length=1)
    domain: Optional[str] = Field(None, description="Optional domain id (hospital, school, etc.)")
    ontology_ref: Optional[str] = Field(None, description="Optional ontology reference id")
    # You can extend later with flags like: strict_mode, language, etc.


# -----------------------------
# Output models – scoring
# -----------------------------


class InvestScores(BaseModel):
    """
    INVEST dimensions: each dimension scored 0–1,
    with total_invest between 0–6.
    """

    independent: float
    negotiable: float
    valuable: float
    estimable: float
    small: float
    testable: float
    total_invest: float


class IsoScores(BaseModel):
    """
    ISO-29148-inspired quality dimensions.
    Each 0–1, total_iso between 0–5.
    """

    necessary: float
    unambiguous: float
    verifiable: float
    achievable: float
    traceable: float
    total_iso: float


class AmbiguityFinding(BaseModel):
    """
    Detected ambiguous term with suggested SLA-style clarification.
    """

    story_id: str
    term: str
    suggestion: str


class StoryQuality(BaseModel):
    """Per-story quality record for /validate/requirements."""

    story_id: str
    invest: InvestScores
    iso: IsoScores
    notes: List[str] = Field(default_factory=list)
    # Optional fields used by internal orchestrator flows
    avg_score: Optional[float] = Field(None, description="Normalised combined score 0–1: (invest/6 + iso/5) / 2")
    status: Optional[str] = Field(None, description="pass | warn | fail")
    thresholds_met: Optional[bool] = Field(None, description="Whether quality thresholds are met")


class GlobalQualitySummary(BaseModel):
    """Global summary returned by /validate/requirements."""

    avg_invest: float
    avg_iso: float
    status: str
    thresholds_met: bool
    # Optional stats (not required by the API tests, but useful for UI)
    total_stories: Optional[int] = None
    passed: Optional[int] = None
    warned: Optional[int] = None
    failed: Optional[int] = None


class QualityReport(BaseModel):
    """Top-level report returned by /validate/requirements."""

    story_scores: List[StoryQuality]
    global_summary: GlobalQualitySummary
    ambiguity_findings: List[AmbiguityFinding] = Field(default_factory=list)
    recommendations: List[str] = Field(default_factory=list)


class RequirementsValidationResponse(BaseModel):
    """
    Envelope data payload for /validate/requirements.
    We still wrap this inside { ok: true/false, ... } at router level.
    """

    quality: QualityReport


# -----------------------------
# Dedupe models (Phase 2)
# -----------------------------


class DedupeRequest(BaseModel):
    """
    Payload for /validate/dedupe.
    We reuse StoryForValidation so the same shape can be passed
    to /validate/requirements and /validate/dedupe.
    """

    stories: List[StoryForValidation] = Field(..., min_length=2)
    domain: Optional[str] = Field(
        None, description="Optional domain id to help future domain-specific heuristics."
    )


class DuplicatePair(BaseModel):
    """
    Represents a pair of stories considered duplicates or near-duplicates.
    """

    keep_id: str = Field(..., description="Story id to keep as the representative.")
    drop_id: str = Field(..., description="Story id that is considered duplicate of keep_id.")
    score: float = Field(..., ge=0.0, le=1.0, description="Cosine similarity between canonical texts.")
    strength: str = Field(..., description="'candidate' (>=0.90) or 'strong' (>=0.93)")


class DuplicateCluster(BaseModel):
    """
    Cluster of similar stories with a single representative.
    """

    representative_id: str
    member_ids: List[str]
    avg_score: float


class DedupeResult(BaseModel):
    """
    Result of deduplication.

    This is not yet the full GapReport; it can be plugged into it later.
    """

    merges: List[DuplicatePair]
    clusters: List[DuplicateCluster]


class DedupeResponse(BaseModel):
    """
    Envelope payload for /validate/dedupe.
    """

    dedupe: DedupeResult


# -----------------------------
# Coverage models (Phase 3)
# -----------------------------


class GapItem(BaseModel):
    """
    Single gap detected in coverage auditing.
    """

    type: str = Field(..., description="journey | role | nfr_category | duplicate")
    id: str = Field(..., description="Identifier of the missing/weak item.")
    message: str = Field(..., description="Human-readable description of the gap.")
    severity: str = Field(..., description="high | medium | low")


class CoverageSummary(BaseModel):
    """
    High-level coverage status for journeys, roles, and NFR categories.
    """

    journeys_covered: List[str] = Field(default_factory=list)
    journeys_missing: List[str] = Field(default_factory=list)
    roles_covered: List[str] = Field(default_factory=list)
    roles_missing: List[str] = Field(default_factory=list)
    nfr_categories_covered: List[str] = Field(default_factory=list)
    nfr_categories_missing: List[str] = Field(default_factory=list)


class CoverageResult(BaseModel):
    """
    Full coverage result:
    - summary lists for journeys/roles/NFRs
    - detailed gaps to guide next iterations
    """

    summary: CoverageSummary
    gaps: List[GapItem] = Field(default_factory=list)


class CoverageRequest(BaseModel):
    """
    Payload for /validate/coverage.

    Optionally takes domain + ontology_ref if the caller knows them.
    """

    stories: List[StoryForValidation] = Field(..., min_length=1)
    domain: Optional[str] = Field(None, description="Domain id (hospital, school, ecommerce, etc.)")
    ontology_ref: Optional[str] = Field(None, description="Ontology reference id, e.g. 'hospital-v1'")


class CoverageResponse(BaseModel):
    """
    Envelope payload for /validate/coverage.
    """

    coverage: CoverageResult


# -----------------------------
# Combined Gap Report (Phase 4)
# -----------------------------


class GapReport(BaseModel):
    """
    Combined gap report used by the orchestrator and UI.

    - dedupe: which stories can be merged or are near-duplicates
    - coverage: which journeys/roles/NFR categories are missing or weak
    """

    dedupe: DedupeResult
    coverage: CoverageResult
