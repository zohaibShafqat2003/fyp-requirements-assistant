"""
MAF State Module

Exports contracts and hashing utilities for MAF integration.
"""

from .contracts import (
    Brief,
    DomainPack,
    AgentKit,
    RagHit,
    ContextPack,
    Story,
    StorySet,
    InvestScores,
    IsoScores,
    StoryQuality,
    AmbiguityFinding,
    QualityReport,
    DuplicatePair,
    CoverageSummary,
    GapItem,
    GapReport,
    TraceEvent,
    RunConfig,
    PinnedVersions,
    PinnedVersionsFrozen,
    ArtifactChecksum,
    RunManifest,
)

from .checkpoints import (
    CheckpointRecord,
    compute_state_sha256,
    save_checkpoint,
    get_latest_checkpoint,
    load_state_from_checkpoint,
)

from .threads import (
    ThreadMessage,
    next_agent_idx,
    append_message,
    load_thread,
)

from .debug_models import (
    NodeValidationStatus,
    NodeDebugEnvelope,
    make_node_debug_envelope,
)

from .state_diff import (
    IMPORTANT_STATE_FIELDS,
    compute_state_diff_summary,
)

from .hashing import (
    canonical_json,
    sha256_hex,
    clean_for_hashing,
    compute_dict_hash,
    compute_prompts_version,
    compute_rules_version,
    compute_workflow_version,
    verify_determinism,
    EXCLUDED_FIELDS,
    EXCLUDED_TIMESTAMP_FIELDS,
    EXCLUDED_METRIC_FIELDS,
)

__all__ = [
    # Contracts
    "Brief",
    "DomainPack",
    "AgentKit",
    "RagHit",
    "ContextPack",
    "Story",
    "StorySet",
    "InvestScores",
    "IsoScores",
    "StoryQuality",
    "AmbiguityFinding",
    "QualityReport",
    "DuplicatePair",
    "CoverageSummary",
    "GapItem",
    "GapReport",
    "TraceEvent",
    "RunConfig",
    "PinnedVersions",
    "PinnedVersionsFrozen",
    "ArtifactChecksum",
    "RunManifest",
    # Checkpoints
    "CheckpointRecord",
    "compute_state_sha256",
    "save_checkpoint",
    "get_latest_checkpoint",
    "load_state_from_checkpoint",
    # Threads
    "ThreadMessage",
    "next_agent_idx",
    "append_message",
    "load_thread",
    # Debug envelope
    "NodeValidationStatus",
    "NodeDebugEnvelope",
    "make_node_debug_envelope",
    # State diff
    "IMPORTANT_STATE_FIELDS",
    "compute_state_diff_summary",
    # Hashing
    "canonical_json",
    "sha256_hex",
    "clean_for_hashing",
    "compute_dict_hash",
    "compute_prompts_version",
    "compute_rules_version",
    "compute_workflow_version",
    "verify_determinism",
    "EXCLUDED_FIELDS",
    "EXCLUDED_TIMESTAMP_FIELDS",
    "EXCLUDED_METRIC_FIELDS",
]
