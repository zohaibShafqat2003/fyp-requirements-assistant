# -*- coding: utf-8 -*-
"""
MAF State Contracts v1

Canonical schemas for MAF integration.
These are the "frozen truth" shapes used across the pipeline.

Rules:
- Stable key ordering for hashing
- No extra fields in v1
- All IDs must be deterministic
"""

from typing import Literal
from pydantic import BaseModel, Field
from pydantic.config import ConfigDict


# ============================================================================
# Brief & Inputs
# ============================================================================

class Brief(BaseModel):
    """Canonical brief input (normalized)"""
    title: str = Field(..., description="Project title")
    scope: str = Field(..., description="Project scope description")
    domain_hint: str | None = Field(None, description="Optional domain hint (hospital, school, ecommerce)")
    constraints: list[str] = Field(default_factory=list, description="Project constraints (sorted alphabetically)")
    target_tech: str | None = Field(None, description="Target technology stack")

    def normalize(self) -> "Brief":
        """Normalize brief for deterministic hashing"""
        return Brief(
            title=self.title.strip(),
            scope=self.scope.strip(),
            domain_hint=self.domain_hint.strip() if self.domain_hint else None,
            constraints=sorted([c.strip() for c in self.constraints]),  # Sort alphabetically
            target_tech=self.target_tech.strip() if self.target_tech else None,
        )


# ============================================================================
# Phase G — Run Config (single source of truth, stored in manifest.run_config)
# ============================================================================

# ============================================================================
# Domain Detection
# ============================================================================

class DomainPack(BaseModel):
    """Domain classification + knowledge pack metadata"""
    domain: str = Field(..., description="Detected domain (hospital, school, ecommerce)")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Detection confidence")
    journeys: list[str] = Field(..., description="Available user journeys (sorted)")
    personas: list[str] = Field(..., description="Available personas (sorted)")
    policies: list[str] = Field(..., description="Applicable policies (sorted)")


class AgentKit(BaseModel):
    """Agent configuration for domain"""
    agent_ids: list[str] = Field(..., description="Agent IDs for this domain (sorted)")
    agent_roles: dict[str, str] = Field(..., description="Agent ID -> role description")


# ============================================================================
# RAG Context
# ============================================================================

class RagHit(BaseModel):
    """Single RAG retrieval result"""
    chunk_id: str
    text: str
    score: float
    metadata: dict[str, str] = Field(default_factory=dict)


class ContextPack(BaseModel):
    """SystemAnalyst output: structured context from brief"""
    goals: list[str] = Field(..., description="System goals (sorted)")
    personas: list[str] = Field(..., description="User personas (sorted)")
    journeys: list[str] = Field(..., description="User journeys (sorted)")
    assumptions: list[str] = Field(..., description="Technical assumptions")
    risks: list[str] = Field(..., description="Identified risks")


# ============================================================================
# Stories
# ============================================================================

class StoryTraceHints(BaseModel):
    """Hints for downstream agents — populated by BA, consumed by UIUX and LeadDev."""
    model_config = {"extra": "forbid"}

    screen_hints:  list[str] = Field(default_factory=list,
        description="Suggested screen names this story implies")
    api_hints:     list[str] = Field(default_factory=list,
        description="Suggested API resources this story implies (e.g. /patients, /appointments)")
    entity_hints:  list[str] = Field(default_factory=list,
        description="Domain entities involved (e.g. Patient, Appointment, LabResult)")
    nfr_hint_ids:  list[str] = Field(default_factory=list,
        description="NFR IDs the story author believes apply (may duplicate linked_nfr_ids)")


class Story(BaseModel):
    """User story (INVEST-compliant)"""
    # Accepts both legacy numeric IDs (story-001) AND stable-hash IDs (story_a1b2c3d4)
    id: str = Field(
        ...,
        pattern=r"^story[_-][a-zA-Z0-9]{3,16}$",
        description="Stable story ID: story_<8hex> or story-001",
    )
    # MUST be a canonical snake_case journey ID — enforces contract across the full pipeline.
    journey: str = Field(
        ...,
        min_length=1,
        pattern=r"^[a-z0-9_]+$",
        description="Canonical snake_case journey ID (e.g. lab_management)",
    )
    persona: str = Field(..., description="User persona")
    title: str = Field(..., description="Story title")
    story: str = Field(..., description="User story (As a... I want... So that...)")
    objective: str = Field(..., description="Business objective")
    flow: list[str] = Field(..., description="Step-by-step flow (ordered list of steps)")
    ac: list[str] = Field(..., max_length=6, description="Acceptance criteria (max 6)")
    tags: list[str] = Field(default_factory=list, max_length=5, description="Story tags (sorted)")

    # Phase 1 — traceability completeness additions (all optional, safe defaults)
    primary_action: str = Field("", description="Core verb the user performs (e.g. submit, review, configure)")
    business_value: str = Field("", description="Single-sentence business outcome")
    preconditions:  list[str] = Field(default_factory=list, description="System/data state required before this story can execute")
    postconditions: list[str] = Field(default_factory=list, description="Guaranteed state after successful execution")
    entities:       list[str] = Field(default_factory=list, description="Domain entities this story reads or writes")
    trace_hints:    StoryTraceHints = Field(default_factory=StoryTraceHints)
    evidence_ids: list[str] = Field(default_factory=list, description="Evidence IDs supporting this story")
    grounding_status: str = Field(
        "unverified",
        description="Grounding status for this story: supported | unverified | unsupported",
    )

    # Sprint 5F — flow anchoring and specificity scoring
    selected_flow_refs: list[str] = Field(
        default_factory=list,
        description="Selected flows from the rich brief that this story addresses",
    )
    capability_name: str = Field(
        "",
        description="Capability cluster this story belongs to (from rich brief capabilities)",
    )
    specificity_score: float = Field(
        0.0,
        description="Story specificity score (0-1); scores below 0.75 indicate generic stories",
    )
    genericity_flags: list[str] = Field(
        default_factory=list,
        description="Detected genericity flags: generic_title, generic_value, missing_flow_refs",
    )

    def normalize(self) -> "Story":
        """Normalize story for deterministic hashing"""
        return Story(
            id=self.id,
            journey=self.journey,
            persona=self.persona,
            title=self.title.strip(),
            story=self.story.strip(),
            objective=self.objective.strip(),
            flow=[step.strip() for step in self.flow],  # Preserve order, strip whitespace
            ac=[ac.strip() for ac in self.ac],
            tags=sorted(self.tags),  # Sort tags alphabetically
            primary_action=self.primary_action.strip(),
            business_value=self.business_value.strip(),
            preconditions=[p.strip() for p in self.preconditions],
            postconditions=[p.strip() for p in self.postconditions],
            entities=sorted(self.entities),
            trace_hints=self.trace_hints,
            evidence_ids=sorted([str(e).strip() for e in self.evidence_ids if str(e).strip()]),
            grounding_status=str(self.grounding_status or "unverified").strip().lower(),
            selected_flow_refs=sorted(self.selected_flow_refs),
            capability_name=self.capability_name.strip(),
            specificity_score=round(float(self.specificity_score or 0.0), 4),
            genericity_flags=sorted(self.genericity_flags),
        )


class StorySet(BaseModel):
    """Collection of stories"""
    stories: list[Story] = Field(..., description="User stories (sorted by journey, title, id)")

    def normalize(self) -> "StorySet":
        """Normalize stories for deterministic hashing"""
        normalized = [s.normalize() for s in self.stories]
        # Sort by (journey, title, id)
        sorted_stories = sorted(normalized, key=lambda s: (s.journey, s.title, s.id))
        return StorySet(stories=sorted_stories)


# ============================================================================
# Quality & Validation
# ============================================================================

class InvestScores(BaseModel):
    """INVEST scores (0-1 scale per dimension)"""
    independent: float = Field(..., ge=0.0, le=1.0)
    negotiable: float = Field(..., ge=0.0, le=1.0)
    valuable: float = Field(..., ge=0.0, le=1.0)
    estimable: float = Field(..., ge=0.0, le=1.0)
    small: float = Field(..., ge=0.0, le=1.0)
    testable: float = Field(..., ge=0.0, le=1.0)
    total: float = Field(..., ge=0.0, le=6.0, description="Sum of all dimensions")


class IsoScores(BaseModel):
    """ISO-29148 scores (0-1 scale per dimension)"""
    complete: float = Field(..., ge=0.0, le=1.0)
    correct: float = Field(..., ge=0.0, le=1.0)
    feasible: float = Field(..., ge=0.0, le=1.0)
    necessary: float = Field(..., ge=0.0, le=1.0)
    unambiguous: float = Field(..., ge=0.0, le=1.0)
    total: float = Field(..., ge=0.0, le=5.0, description="Sum of all dimensions")


class StoryQuality(BaseModel):
    """Quality scores for a single story"""
    story_id: str
    invest: InvestScores
    iso: IsoScores
    avg_score: float = Field(..., ge=0.0, le=11.0, description="Average of INVEST + ISO totals")
    status: Literal["pass", "warn", "fail"]


class AmbiguityFinding(BaseModel):
    """Detected ambiguous term"""
    story_id: str
    term: str
    suggestion: str


class QualityReport(BaseModel):
    """L4 Quality validation results"""
    story_qualities: list[StoryQuality]
    ambiguities: list[AmbiguityFinding]
    global_summary: dict[str, int | float]  # passed, warned, failed counts


# ============================================================================
# Gap Analysis
# ============================================================================

class DuplicatePair(BaseModel):
    """Two similar stories"""
    keep_id: str
    drop_id: str
    similarity: float = Field(..., ge=0.0, le=1.0)
    strength: Literal["candidate", "strong"]


class CoverageSummary(BaseModel):
    """Coverage statistics"""
    journeys_covered: list[str]
    journeys_missing: list[str]
    personas_covered: list[str]
    personas_missing: list[str]
    nfr_categories_covered: list[str]
    nfr_categories_missing: list[str]


class GapItem(BaseModel):
    """Individual gap"""
    gap_type: Literal["journey", "persona", "nfr_category"]
    severity: Literal["high", "medium", "low"]
    message: str


class GapReport(BaseModel):
    """L4 Gap analysis results"""
    coverage: CoverageSummary
    gaps: list[GapItem]
    duplicates: list[DuplicatePair]


# ============================================================================
# Trace Events
# ============================================================================

class TraceEvent(BaseModel):
    """Single trace event"""
    idx: int = Field(..., description="Monotonic index")
    agent: str = Field(..., description="Agent name")
    type: str = Field(..., description="Event type (started, completed, error)")
    data: dict = Field(default_factory=dict, description="Event payload")
    ts: str | None = Field(None, description="ISO 8601 timestamp (excluded from hashing)")
    # NOTE: ts/timestamp excluded from hashing (see PHASE0_HASHING_RULES.md)


# ============================================================================
# Run Metadata
# ============================================================================

class RunConfig(BaseModel):
    """Deterministic LLM configuration.

    Phase G additions: agent_framework_version and middleware_version are
    optional for backwards compatibility but populated by build_run_config().
    """
    model_config = ConfigDict(protected_namespaces=())

    provider: Literal["gemini", "openai", "deepseek"] = Field(..., description="LLM provider")
    model_id: str = Field(..., description="Model identifier")
    temperature: float = Field(..., ge=0.0, le=0.2, description="Temperature (deterministic range)")
    seed: int = Field(..., description="Random seed")
    top_p: float = Field(..., ge=0.0, le=1.0, description="Nucleus sampling")
    max_tokens: int = Field(..., gt=0, description="Max output tokens")
    # Phase G provenance fields (optional for legacy compatibility)
    agent_framework_version: str | None = Field(
        None,
        description="agent-framework package version (e.g. 1.0.0b260212)",
    )
    middleware_version: str | None = Field(
        None,
        description="16-char SHA-256 prefix of AF middleware source files",
    )


class PinnedVersions(BaseModel):
    """Version fingerprints for reproducibility.

    In Phase 2 (stateflow), pins may be gradually populated as the workflow runs.
    The final bundle/manifest should use a fully populated pinned-version contract.
    """

    rag_manifest_hash: str | None = Field(None, pattern=r"^[a-f0-9]{64}$", description="SHA-256 of RAG manifest")
    workflow_version: str | None = Field(None, pattern=r"^[a-f0-9]{64}$", description="SHA-256 of workflow graph")
    prompts_version: str | None = Field(None, pattern=r"^[a-f0-9]{64}$", description="SHA-256 of prompts")
    rules_version: str | None = Field(None, pattern=r"^[a-f0-9]{64}$", description="SHA-256 of rules")


class PinnedVersionsFrozen(BaseModel):
    """Fully populated pins for reproducibility (required for exported manifests)."""

    rag_manifest_hash: str = Field(..., pattern=r"^[a-f0-9]{64}$", description="SHA-256 of RAG manifest")
    workflow_version: str = Field(..., pattern=r"^[a-f0-9]{64}$", description="SHA-256 of workflow graph")
    prompts_version: str = Field(..., pattern=r"^[a-f0-9]{64}$", description="SHA-256 of prompts")
    rules_version: str = Field(..., pattern=r"^[a-f0-9]{64}$", description="SHA-256 of rules")


class ArtifactChecksum(BaseModel):
    """Artifact with SHA-256 checksum"""
    kind: str
    filename: str
    sha256: str = Field(..., pattern=r"^[a-f0-9]{64}$")
    size_bytes: int


class RunManifest(BaseModel):
    """Complete run manifest (for bundle.zip)"""
    run_id: str
    session_id: str
    domain: str
    config: RunConfig
    pins: PinnedVersionsFrozen
    artifacts: list[ArtifactChecksum]
    # NOTE: created_at excluded from hashing


# ============================================================================
# MAF Workflow State Contracts (Phase 2)
# ============================================================================

from typing import Any

# Type alias for JSON-serializable objects
JsonObj = dict[str, Any]


class ArtifactRef(BaseModel):
    """Minimal artifact reference for MAF state tracking"""
    model_config = {"extra": "forbid"}
    
    kind: str
    filename: str
    storage_key: str | None = None
    sha256: str | None = None
    content_type: str | None = None
    size_bytes: int | None = None


class RagHitMaf(BaseModel):
    """Single RAG retrieval result (MAF variant)"""
    model_config = {"extra": "forbid"}
    
    id: str
    score: float
    title: str | None = None
    domain: str | None = None
    journey: str | None = None
    persona: str | None = None
    tags: list[str] = Field(default_factory=list)
    source: str | None = None
    snippet: str | None = None
    normalized_terms_used: list[str] = Field(default_factory=list)
    glossary_version: str | None = None
    embedding_model: str | None = None
    content_hash: str | None = None
    evidence_id: str | None = None
    grounding_status: str = Field(
        "supported",
        description="Grounding status for this evidence hit: supported | unverified | unsupported",
    )


class RagHits(BaseModel):
    """Collection of RAG hits"""
    model_config = {"extra": "forbid"}
    
    query: str
    k: int
    hits: list[RagHitMaf] = Field(default_factory=list)


# ============================================================================
# Phase 6 — Core routing + loop state
# ============================================================================


class IASection(BaseModel):
    model_config = {"extra": "forbid"}

    name: str
    purpose: str | None = None


class InformationArchitecture(BaseModel):
    model_config = {"extra": "forbid"}

    sections: list[IASection] = Field(default_factory=list)
    navigation: list[str] = Field(default_factory=list)


class ScreenSpec(BaseModel):
    model_config = {"extra": "forbid"}

    name: str
    purpose: str
    journey: str | None = None  # canonical snake_case journey this screen belongs to
    components: list[str] = Field(default_factory=list)
    derived_from_story_ids: list[str] = Field(
        default_factory=list,
        description="Story IDs this screen was derived from (traceability)",
    )
    ui_acceptance_criteria: list[str] = Field(
        default_factory=list,
        description="Per-screen UI acceptance criteria (testable, RBAC-aware)",
    )
    states: dict[str, str] = Field(
        default_factory=dict,
        description="UI states: loading, empty, error, success descriptions",
    )
    permissions_required: list[str] = Field(
        default_factory=list,
        description="Roles / permissions required to access this screen",
    )
    # Phase 2 — stable ID + traceability dimensions
    screen_id:             str = Field("",             description="Stable hash-based screen ID: scr_<10hex>")
    derived_from_journeys: list[str] = Field(default_factory=list)
    derived_from_personas: list[str] = Field(default_factory=list)
    linked_entity_hints:   list[str] = Field(default_factory=list)
    priority:              str = Field("medium",        description="high | medium | low")
    evidence_ids:          list[str] = Field(default_factory=list)
    grounding_status:      str = Field(
        "unverified",
        description="Grounding status for this screen: supported | unverified | unsupported",
    )


class DesignTokens(BaseModel):
    model_config = {"extra": "forbid"}

    colors: list[str] = Field(default_factory=list)
    typography: list[str] = Field(default_factory=list)
    spacing: list[str] = Field(default_factory=list)


class UIUXPack(BaseModel):
    """UI/UX design pack produced deterministically after BA."""

    model_config = {"extra": "forbid"}

    information_architecture: InformationArchitecture = Field(default_factory=InformationArchitecture)
    screens: list[ScreenSpec] = Field(default_factory=list)
    design_tokens: DesignTokens = Field(default_factory=DesignTokens)
    ui_acceptance_criteria: dict[str, list[str]] = Field(default_factory=dict)
    ui_contracts: list["UIContract"] = Field(default_factory=list)
    generation: dict[str, Any] = Field(default_factory=dict, description="UIUX generation/debug metadata")
    risks: list[str] = Field(default_factory=list)


class ApiEndpoint(BaseModel):
    model_config = {"extra": "forbid"}

    resource: str
    method: str
    path: str
    purpose: str = Field("", description="Human-readable purpose of this endpoint")
    authz: list[str] = Field(
        default_factory=list,
        description="Roles allowed to call this endpoint",
    )
    request_schema: dict[str, Any] = Field(
        default_factory=dict,
        description="Field→type map for request body / query params",
    )
    response_schema: dict[str, Any] = Field(
        default_factory=dict,
        description="Field→type map for the response payload",
    )
    # Phase 3 — traceability back-links
    endpoint_id:               str = Field("",             description="Stable hash ID: ep_<10hex>")
    derived_from_story_ids:    list[str] = Field(default_factory=list)
    derived_from_screen_ids:   list[str] = Field(default_factory=list)
    derived_from_contract_ids: list[str] = Field(default_factory=list)
    evidence_ids:              list[str] = Field(default_factory=list)
    grounding_status:          str = Field(
        "unverified",
        description="Grounding status for this endpoint: supported | unverified | unsupported",
    )
    generated_by: str = Field(
        "",
        description="Provenance marker for endpoint generation source (e.g. leaddev_readiness_repair)",
    )
    repair_reason: str = Field(
        "",
        description="Deterministic reason code when endpoint is repaired/added",
    )
    query_only: bool = Field(
        False,
        description="True when endpoint is derived/query-only and not backed by persistent storage",
    )
    internal_only: bool = Field(
        False,
        description="True when endpoint is internal-only and not publicly callable",
    )


class DataModelField(BaseModel):
    """Single field in a data model (column-level spec)."""
    model_config = {"extra": "forbid"}

    name: str
    type: str = "string"
    constraints: list[str] = Field(default_factory=list, description="e.g. NOT NULL, UNIQUE, FK→Patient")


class DataModelRelation(BaseModel):
    """Relationship between two data models."""
    model_config = {"extra": "forbid"}

    target: str = Field(..., description="Target model name")
    type: str = Field("many-to-one", description="many-to-one | one-to-many | many-to-many")
    foreign_key: str | None = None


class DataModelEntity(BaseModel):
    model_config = {"extra": "forbid"}

    name: str
    query_only: bool = Field(
        False,
        description="True when model is query/config-only and intentionally relationless",
    )
    key_fields: list[str] = Field(default_factory=list)
    fields: list[DataModelField] = Field(
        default_factory=list,
        description="Column-level field definitions",
    )
    relations: list[DataModelRelation] = Field(
        default_factory=list,
        description="Relationships to other models",
    )


class DevTask(BaseModel):
    model_config = {"extra": "forbid"}

    id: str
    title: str
    category: str
    depends_on: list[str] = Field(
        default_factory=list,
        description="Task IDs this task depends on",
    )
    story_ids: list[str] = Field(
        default_factory=list,
        description="Story IDs this task implements",
    )
    # Phase 3 — traceability links
    linked_screen_ids:   list[str] = Field(default_factory=list)
    linked_endpoint_ids: list[str] = Field(default_factory=list)
    linked_contract_ids: list[str] = Field(default_factory=list)
    evidence_ids:        list[str] = Field(default_factory=list)
    grounding_status:    str = Field(
        "unverified",
        description="Grounding status for this task: supported | unverified | unsupported",
    )


class UIContract(BaseModel):
    """Maps a UIUX screen to its backing API calls and permissions."""
    model_config = {"extra": "forbid"}

    screen_name: str
    # Phase 2 — stable IDs
    contract_id: str = Field("", description="Stable hash-based contract ID: ctr_<10hex>")
    screen_id:   str = Field("", description="Matching screen_id from ScreenSpec")
    derived_from_story_ids: list[str] = Field(default_factory=list)
    api_calls: list[dict[str, str]] = Field(
        default_factory=list,
        description="Each entry: {method, path, purpose}",
    )
    permissions_required: list[str] = Field(default_factory=list)
    audit_events_emitted: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    grounding_status: str = Field(
        "unverified",
        description="Grounding status for this contract: supported | unverified | unsupported",
    )


# UIUXPack references UIContract via a forward ref — rebuild now that UIContract is defined
UIUXPack.model_rebuild()


class NfrControl(BaseModel):
    """Non-functional requirement with specific controls."""
    model_config = {"extra": "forbid"}

    category: str = Field(..., description="e.g. security, performance, audit, error_handling")
    requirement: str = Field(..., description="Human-readable NFR statement")
    controls: list[str] = Field(
        default_factory=list,
        description="Specific implementation controls (audit, encryption, retention, perf)",
    )


class DevPlan(BaseModel):
    """Lead developer plan produced deterministically after UIUX."""

    model_config = {"extra": "forbid"}

    architecture_notes: list[str] = Field(default_factory=list)
    api_endpoints: list[ApiEndpoint] = Field(default_factory=list)
    data_models: list[DataModelEntity] = Field(default_factory=list)
    tasks: list[DevTask] = Field(default_factory=list)
    non_functional_plan: list[str] = Field(default_factory=list)
    nfr_controls: list[NfrControl] = Field(
        default_factory=list,
        description="Structured NFR controls (security, performance, audit, error handling)",
    )
    ui_contracts: list[UIContract] = Field(
        default_factory=list,
        description="Screen → API call mapping derived from UIUX pack",
    )
    error_envelope: dict[str, Any] = Field(
        default_factory=dict,
        description="Standard API error response envelope template",
    )
    deployment_notes: list[str] = Field(
        default_factory=list,
        description="Deployment architecture, infra components, service boundaries",
    )


class GapPatchAction(BaseModel):
    """Single deterministic gap remediation action."""

    model_config = {"extra": "forbid"}

    action: Literal[
        "add_story",
        "edit_story",
        "add_nfr_tag",
        "split_story",
        "dedupe_merge",
        "add_journey_story",
    ]
    target_story_id: str | None = None
    story: dict[str, Any] | None = None
    tag: str | None = None


class GapPatch(BaseModel):
    model_config = {"extra": "forbid"}

    patches: list[GapPatchAction] = Field(default_factory=list)
    rationale: list[str] = Field(default_factory=list)
    expected_impact: dict[str, Any] = Field(default_factory=dict)


class GapPatchEvaluation(BaseModel):
    """Deterministic post-gap patch evaluation summary."""

    model_config = {"extra": "forbid"}

    patch_accepted: bool
    previous_quality_score: float
    new_quality_score: float
    quality_delta: float
    previous_gaps_count: int
    new_gaps_count: int
    remaining_high_gaps: int
    pre_metadata_score: float | None = None
    post_metadata_score: float | None = None
    metadata_delta: float | None = None
    closed_all_gaps: bool | None = None
    quality_dip_tolerance_applied: bool | None = None
    quality_dip_within_tolerance: bool | None = None
    metadata_safe_for_tolerance: bool | None = None
    rejected_reasons: list[str] = Field(default_factory=list)


class LoopRecord(BaseModel):
    model_config = {"extra": "forbid"}

    iter_no: int
    decision: str
    guard: str | None = None
    reason: str | None = None
    quality_score: float | None = None
    coverage_adjusted_score: float | None = None
    quality_score_prev: float | None = None
    delta: float | None = None


class RoutingState(BaseModel):
    """Debuggable routing snapshot (optional, but useful)."""

    model_config = {"extra": "forbid"}

    max_iters: int = 2
    min_quality_delta: float = 0.05
    last_decision: str | None = None
    last_guard: str | None = None
    stop_reason: str | None = None


class CanonicalRoleState(BaseModel):
    """Audit record of how the canonical actor set was resolved from the brief."""

    model_config = {"extra": "forbid"}

    requested_roles: list[str] = Field(default_factory=list, description="Raw roles from the brief payload")
    canonical_roles: list[str] = Field(default_factory=list, description="Final resolved + de-duplicated role list")
    alias_map_used:  dict[str, str] = Field(default_factory=dict, description="Alias substitutions applied (input → canonical)")
    source: str = Field(
        "ontology_fallback",
        description="Role resolution source: 'brief' | 'brief+alias' | 'ontology_fallback'",
    )


class RunState(BaseModel):
    """
    Shared workflow state (MAF-style).
    Every node reads a RunState and returns a RunState (or a patch applied to it).
    
    Phase 2: State accumulates all pipeline outputs deterministically.
    """
    model_config = {"extra": "forbid"}
    
    # Identity
    run_id: str
    session_id: str
    domain_id: str | None = None  # canonical slug, set at DDA_PREPARE
    
    # Core inputs / outputs (stored as dicts for flexibility)
    brief: JsonObj | None = None
    
    domain_pack: JsonObj | None = None
    agent_kit: JsonObj | None = None
    
    rag_hits: RagHits | None = None
    rag_by_step: dict[str, RagHits] = Field(default_factory=dict)
    
    context_pack: JsonObj | None = None
    stories: list[JsonObj] | None = None
    derived_nfrs: list[JsonObj] | None = None
    ba_mode: str | None = None
    ba_source: str | None = None
    ba_fallback_reason: str | None = None
    ba_selection_reason: str | None = None
    ba_af_status: JsonObj | None = None
    ba_af_raw_output_summary: JsonObj | None = None
    ba_native_output_summary: JsonObj | None = None
    ba_af_raw_preview: JsonObj | None = None
    ba_native_preview: JsonObj | None = None
    ba_af_journey_repairs: list[str] | None = None
    ba_af_normalization_errors: list[str] | None = None
    ba_af_journey_resolution_debug: list[JsonObj] | None = None
    ba_candidate_compare: JsonObj | None = None
    ba_quality_compare: JsonObj | None = None
    ba_quality_breakdown: JsonObj | None = None
    ba_af_quality_errors: list[str] | None = None
    ba_story_quality_samples: list[JsonObj] | None = None
    ba_af_grounding_summary: JsonObj | None = None
    ba_af_trace_summary: JsonObj | None = None
    ba_af_genericity_summary: JsonObj | None = None
    ba_af_flow_coverage_summary: JsonObj | None = None
    ba_af_story_grammar_summary: JsonObj | None = None
    ba_af_story_semantic_repair_summary: JsonObj | None = None
    ba_af_story_polish_summary: JsonObj | None = None
    ba_af_duplicate_summary: JsonObj | None = None
    ba_af_flow_stability_summary: JsonObj | None = None
    ba_af_semantic_repair_summary: JsonObj | None = None
    ba_domain_alignment_decision: JsonObj | None = None
    ba_native_domain_contamination_report: JsonObj | None = None
    ba_af_domain_contamination_report: JsonObj | None = None
    ba_native_role_audit: JsonObj | None = None
    ba_af_role_audit: JsonObj | None = None
    ba_selected_role_audit: JsonObj | None = None
    ba_role_governance_decision: JsonObj | None = None
    ba_role_flow_policy_report: JsonObj | None = None
    ba_finance_journey_remap_summary: JsonObj | None = None
    ba_ecommerce_role_repair_summary: JsonObj | None = None
    ba_ecommerce_journey_remap_summary: JsonObj | None = None
    ba_persona_coverage_report: JsonObj | None = None
    ba_legacy_persona_coverage_report: JsonObj | None = None
    ba_selected_persona_coverage_report: JsonObj | None = None
    ba_native_persona_coverage_report: JsonObj | None = None
    ba_af_persona_coverage_report: JsonObj | None = None
    ba_selected_flow_coverage_report: JsonObj | None = None
    ba_native_flow_coverage_summary: JsonObj | None = None
    ba_generic_role_repair_summary: JsonObj | None = None
    ba_unexpected_persona_repair_summary: JsonObj | None = None
    ba_selected_flow_ref_repair_summary: JsonObj | None = None
    ba_final_multipurpose_pairing_summary: JsonObj | None = None
    ba_final_governance_pre_repair: JsonObj | None = None
    ba_final_governance_post_repair: JsonObj | None = None
    ba_final_repair_budget: JsonObj | None = None
    ba_final_governance_blockers: JsonObj | None = None
    ba_final_governance_blocking: bool | None = None
    ba_actor_mismatch_report: JsonObj | None = None
    story_role_consistency_report: JsonObj | None = None
    selected_story_count: int | None = None
    selected_derived_nfrs_count: int | None = None
    gap_nfr_stories_quarantined: int | None = None
    gap_nfr_quarantined_ids: list[str] | None = None
    gap_nfrs_added_from_quarantine: int | None = None
    derived_nfrs_added_from_gap: int | None = None
    compose_nfr_stories_quarantined: int | None = None
    compose_nfr_quarantined_ids: list[str] | None = None
    resume_nfr_stories_quarantined: int | None = None
    resume_nfr_quarantined_ids: list[str] | None = None

    quality_report: JsonObj | None = None
    gap_report: JsonObj | None = None
    gap_patch_evaluation: GapPatchEvaluation | None = None
    gap_patch_summary: JsonObj | None = None
    validate_reason_summary: JsonObj | None = None
    governance_summary: JsonObj | None = None
    perf_summary: JsonObj | None = None
    validate_iterations: int = 0
    gap_apply_iterations: int = 0
    no_op_gap_apply_count: int = 0

    # Phase 6: additional deterministic packs + routing
    uiux_pack: UIUXPack | None = None
    dev_plan: DevPlan | None = None
    leaddev_readiness_summary: JsonObj | None = None
    leaddev_mode: str | None = None
    leaddev_source: str | None = None
    leaddev_fallback_reason: str | None = None
    leaddev_selection_reason: str | None = None
    leaddev_af_status: JsonObj | None = None
    leaddev_native_output_summary: JsonObj | None = None
    leaddev_af_output_summary: JsonObj | None = None
    leaddev_candidate_compare: JsonObj | None = None
    leaddev_story_snapshot: list[JsonObj] | None = None
    leaddev_story_ids: list[str] | None = None

    quality_score: float | None = None
    coverage_adjusted_score: float | None = None
    score_semantics: JsonObj | None = None
    quality_score_prev: float | None = None
    iter_no: int = 0
    loop_history: list[LoopRecord] = Field(default_factory=list)
    run_warnings: list[str] = Field(default_factory=list)
    best_effort: bool = False
    routing: RoutingState | None = None

    # ── Role governance (set at router, before DDA) ───────────────────────────
    role_state:    CanonicalRoleState | None = None   # full audit record
    allowed_roles: list[str] = Field(default_factory=list, description="Canonical actor set from brief")
    
    artifacts: list[ArtifactRef] = Field(default_factory=list)
    
    pins: PinnedVersions = Field(default_factory=PinnedVersions)
    
    # ── V2 RichBrief structured fields ───────────────────────────────────────
    # Injected from RichBrief when schema_version == "v2".
    # Agents should prefer these over parsing brief.scope for structured info.
    rich_roles:            list[str]  | None = None    # sorted role list from intake
    rich_capabilities:     list[dict] | None = None    # capabilities with module_id, flows, entities
    rich_quality_flags:    dict       | None = None    # security/performance/reliability toggles
    output_pack:           str        | None = None    # "stories" | "spec" | "build"
    depth:                 str        | None = None    # "quick" | "standard" | "detailed"
    max_stories:           int        | None = None    # 10 | 20 | 30
    primary_objective:     str        | None = None    # raw primary objective text
    rich_brief_schema_version: str    | None = None    # "v2" when V2 path used
    baseline_story_count:  int        | None = None    # story count after BUSINESS_ANALYZE; used for AF floor

    # Bookkeeping
    notes: list[str] = Field(default_factory=list)


class RunStatePatch(BaseModel):
    """
    Patch object returned by nodes to update the RunState.
    All fields are optional (partial update).
    
    Phase 2: Nodes return patches instead of full state.
    """
    model_config = {"extra": "forbid"}
    
    brief: JsonObj | None = None
    domain_id: str | None = None
    domain_pack: JsonObj | None = None
    agent_kit: JsonObj | None = None
    rag_hits: RagHits | None = None
    rag_by_step: dict[str, RagHits] | None = None
    context_pack: JsonObj | None = None
    stories: list[JsonObj] | None = None
    derived_nfrs: list[JsonObj] | None = None
    ba_mode: str | None = None
    ba_source: str | None = None
    ba_fallback_reason: str | None = None
    ba_selection_reason: str | None = None
    ba_af_status: JsonObj | None = None
    ba_af_raw_output_summary: JsonObj | None = None
    ba_native_output_summary: JsonObj | None = None
    ba_af_raw_preview: JsonObj | None = None
    ba_native_preview: JsonObj | None = None
    ba_af_journey_repairs: list[str] | None = None
    ba_af_normalization_errors: list[str] | None = None
    ba_af_journey_resolution_debug: list[JsonObj] | None = None
    ba_candidate_compare: JsonObj | None = None
    ba_quality_compare: JsonObj | None = None
    ba_quality_breakdown: JsonObj | None = None
    ba_af_quality_errors: list[str] | None = None
    ba_story_quality_samples: list[JsonObj] | None = None
    ba_af_grounding_summary: JsonObj | None = None
    ba_af_trace_summary: JsonObj | None = None
    ba_af_genericity_summary: JsonObj | None = None
    ba_af_flow_coverage_summary: JsonObj | None = None
    ba_af_story_grammar_summary: JsonObj | None = None
    ba_af_story_semantic_repair_summary: JsonObj | None = None
    ba_af_story_polish_summary: JsonObj | None = None
    ba_af_duplicate_summary: JsonObj | None = None
    ba_af_flow_stability_summary: JsonObj | None = None
    ba_af_semantic_repair_summary: JsonObj | None = None
    ba_domain_alignment_decision: JsonObj | None = None
    ba_native_domain_contamination_report: JsonObj | None = None
    ba_af_domain_contamination_report: JsonObj | None = None
    ba_native_role_audit: JsonObj | None = None
    ba_af_role_audit: JsonObj | None = None
    ba_selected_role_audit: JsonObj | None = None
    ba_role_governance_decision: JsonObj | None = None
    ba_role_flow_policy_report: JsonObj | None = None
    ba_finance_journey_remap_summary: JsonObj | None = None
    ba_ecommerce_role_repair_summary: JsonObj | None = None
    ba_ecommerce_journey_remap_summary: JsonObj | None = None
    ba_persona_coverage_report: JsonObj | None = None
    ba_legacy_persona_coverage_report: JsonObj | None = None
    ba_selected_persona_coverage_report: JsonObj | None = None
    ba_native_persona_coverage_report: JsonObj | None = None
    ba_af_persona_coverage_report: JsonObj | None = None
    ba_selected_flow_coverage_report: JsonObj | None = None
    ba_native_flow_coverage_summary: JsonObj | None = None
    ba_generic_role_repair_summary: JsonObj | None = None
    ba_unexpected_persona_repair_summary: JsonObj | None = None
    ba_selected_flow_ref_repair_summary: JsonObj | None = None
    ba_final_multipurpose_pairing_summary: JsonObj | None = None
    ba_final_governance_pre_repair: JsonObj | None = None
    ba_final_governance_post_repair: JsonObj | None = None
    ba_final_repair_budget: JsonObj | None = None
    ba_final_governance_blockers: JsonObj | None = None
    ba_final_governance_blocking: bool | None = None
    ba_actor_mismatch_report: JsonObj | None = None
    story_role_consistency_report: JsonObj | None = None
    selected_story_count: int | None = None
    selected_derived_nfrs_count: int | None = None
    gap_nfr_stories_quarantined: int | None = None
    gap_nfr_quarantined_ids: list[str] | None = None
    gap_nfrs_added_from_quarantine: int | None = None
    derived_nfrs_added_from_gap: int | None = None
    compose_nfr_stories_quarantined: int | None = None
    compose_nfr_quarantined_ids: list[str] | None = None
    resume_nfr_stories_quarantined: int | None = None
    resume_nfr_quarantined_ids: list[str] | None = None
    quality_report: JsonObj | None = None
    gap_report: JsonObj | None = None
    gap_patch_evaluation: GapPatchEvaluation | None = None
    gap_patch_summary: JsonObj | None = None
    validate_reason_summary: JsonObj | None = None
    governance_summary: JsonObj | None = None
    perf_summary: JsonObj | None = None
    validate_iterations: int | None = None
    gap_apply_iterations: int | None = None
    no_op_gap_apply_count: int | None = None
    uiux_pack: UIUXPack | None = None
    dev_plan: DevPlan | None = None
    leaddev_readiness_summary: JsonObj | None = None
    leaddev_mode: str | None = None
    leaddev_source: str | None = None
    leaddev_fallback_reason: str | None = None
    leaddev_selection_reason: str | None = None
    leaddev_af_status: JsonObj | None = None
    leaddev_native_output_summary: JsonObj | None = None
    leaddev_af_output_summary: JsonObj | None = None
    leaddev_candidate_compare: JsonObj | None = None
    leaddev_story_snapshot: list[JsonObj] | None = None
    leaddev_story_ids: list[str] | None = None
    quality_score: float | None = None
    coverage_adjusted_score: float | None = None
    score_semantics: JsonObj | None = None
    quality_score_prev: float | None = None
    iter_no: int | None = None
    loop_history: list[LoopRecord] | None = None
    run_warnings: list[str] | None = None
    best_effort: bool | None = None
    routing: RoutingState | None = None
    artifacts: list[ArtifactRef] | None = None
    pins: PinnedVersions | None = None
    notes: list[str] | None = None
    role_state:    CanonicalRoleState | None = None
    allowed_roles: list[str] | None = None
