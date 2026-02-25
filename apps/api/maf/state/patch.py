"""
MAF State Patch Application

Deterministic patch application rules for RunState.

Phase 2: Implements merge semantics for workflow state updates.
"""

from __future__ import annotations

from maf.state.contracts import RunState, RunStatePatch, PinnedVersions


def apply_patch(state: RunState, patch: RunStatePatch) -> RunState:
    """
    Deterministic patch application.
    
    Rules:
    - Scalar/object fields: overwrite if patch has non-None value
    - Artifacts: REPLACE if patch.artifacts provided (not append)
    - Pins: merge (only non-null pins overwrite)
    - Notes: APPEND (preserve order)
    
    Args:
        state: Current RunState
        patch: Patch to apply
    
    Returns:
        Updated RunState (deep copy)
    """
    # Create deep copy to avoid mutations
    updated = state.model_copy(deep=True)
    
    # Overwrite fields if patch has value
    for field in [
        "brief", "domain_pack", "agent_kit", "rag_hits",
        "context_pack", "stories", "quality_report", "gap_report"
    ]:
        val = getattr(patch, field)
        if val is not None:
            setattr(updated, field, val)
    
    # Artifacts rule: REPLACE if patch.artifacts provided
    # (Replacement is simpler + more deterministic than append)
    if patch.artifacts is not None:
        updated.artifacts = list(patch.artifacts)
    
    # Pins: merge non-null values
    if patch.pins is not None:
        updated.pins = merge_pins(updated.pins, patch.pins)
    
    # Notes: APPEND (preserve chronological order)
    if patch.notes is not None:
        updated.notes.extend(list(patch.notes))
    
    return updated


def merge_pins(old: PinnedVersions, new: PinnedVersions) -> PinnedVersions:
    """
    Merge pinned versions (non-null values from new override old).
    
    Args:
        old: Existing pinned versions
        new: New pinned versions (partial)
    
    Returns:
        Merged PinnedVersions
    """
    merged = old.model_copy(deep=True)
    
    for field_name in ["rag_manifest_hash", "workflow_version", "prompts_version", "rules_version"]:
        new_value = getattr(new, field_name)
        if new_value is not None:
            setattr(merged, field_name, new_value)
    
    return merged


__all__ = ["apply_patch", "merge_pins"]
