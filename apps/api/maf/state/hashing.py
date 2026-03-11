# -*- coding: utf-8 -*-
"""
Canonical JSON Hashing Utilities

Implements deterministic hashing rules from PHASE0_HASHING_RULES.md
"""

import json
import hashlib
from typing import Any
from pathlib import Path


# Excluded fields (non-deterministic)
EXCLUDED_TIMESTAMP_FIELDS = {
    "ts", "timestamp", "ts_utc",
    "created_at", "updated_at", "deleted_at",
    "started_at", "completed_at", "finished_at",
    "last_modified", "expires_at",
}

EXCLUDED_METRIC_FIELDS = {
    "latency_ms", "duration_ms", "duration_seconds",
    "tokens_in_est", "tokens_out_est",
    "memory_usage_mb", "cpu_percent",
    "wall_time", "execution_time",
}

EXCLUDED_FIELDS = EXCLUDED_TIMESTAMP_FIELDS | EXCLUDED_METRIC_FIELDS


def canonical_json(obj: Any) -> bytes:
    """
    Convert Python object to canonical JSON bytes.
    
    Rules:
    1. Sort all dict keys alphabetically
    2. Use UTF-8 encoding
    3. No whitespace (compact representation)
    4. Stable float precision (no trailing zeros)
    5. Null handling: None → "null"
    6. Array ordering: preserve order (caller must pre-sort)
    
    Args:
        obj: Python object (dict, list, str, int, float, bool, None)
    
    Returns:
        Canonical JSON as UTF-8 bytes
    
    Example:
        >>> canonical_json({"b": 2, "a": 1})
        b'{"a":1,"b":2}'
    """
    return json.dumps(
        obj,
        ensure_ascii=False,
        sort_keys=True,
        separators=(',', ':'),  # No whitespace
    ).encode('utf-8')


def sha256_hex(data: bytes) -> str:
    """
    Compute SHA-256 hash and return as lowercase hex string.
    
    Args:
        data: Bytes to hash
    
    Returns:
        64-character hex digest
    
    Example:
        >>> sha256_hex(b"hello")
        '2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824'
    """
    return hashlib.sha256(data).hexdigest()


def clean_for_hashing(obj: dict) -> dict:
    """
    Remove non-deterministic fields before hashing.
    
    Removes:
    - Timestamps (created_at, timestamp, etc.)
    - Performance metrics (latency_ms, duration_ms, etc.)
    
    Args:
        obj: Dictionary to clean
    
    Returns:
        New dict with excluded fields removed
    
    Example:
        >>> clean_for_hashing({"idx": 0, "timestamp": "2026-01-01T00:00:00Z", "data": {}})
        {"idx": 0, "data": {}}
    """
    return {k: v for k, v in obj.items() if k not in EXCLUDED_FIELDS}


def compute_dict_hash(obj: dict, exclude_fields: bool = True) -> str:
    """
    Compute SHA-256 hash of a dictionary.
    
    Args:
        obj: Dictionary to hash
        exclude_fields: If True, remove non-deterministic fields first
    
    Returns:
        SHA-256 hex digest
    
    Example:
        >>> compute_dict_hash({"story_id": "story-001", "title": "Book appointment"})
        'a1b2c3d4e5f6...'
    """
    if exclude_fields:
        obj = clean_for_hashing(obj)
    
    canonical = canonical_json(obj)
    return sha256_hex(canonical)


# ============================================================================
# Version Hash Computation
# ============================================================================

def compute_prompts_version(prompts_dir: Path) -> str:
    """
    Compute SHA-256 hash of all prompt files in deterministic order.
    
    Args:
        prompts_dir: Path to prompts version directory (e.g., apps/api/prompts/v1)
    
    Returns:
        SHA-256 hex digest
    
    Algorithm:
    1. Recursively collect all .md and .json files
    2. Sort paths alphabetically (by relative path from prompts_dir)
    3. Concatenate file contents
    4. Hash concatenation
    """
    if not prompts_dir.exists():
        raise FileNotFoundError(f"Prompts directory not found: {prompts_dir}")
    
    # Collect files recursively in deterministic order
    files = sorted(prompts_dir.rglob("*.md"))  # Recursive glob
    files += sorted(prompts_dir.rglob("*.json"))
    
    if not files:
        raise ValueError(f"No prompt files found in {prompts_dir}")
    
    # Concatenate all file contents
    combined = b""
    for file in files:
        with open(file, 'rb') as f:
            combined += f.read()
    
    return sha256_hex(combined)


def compute_rules_version(
    rules_md_path: Path,
    thresholds: dict,
    domain_catalogs: dict[str, Path]
) -> str:
    """
    Compute SHA-256 hash of validation rules.
    
    Args:
        rules_md_path: Path to RULES.md
        thresholds: Dict of validation thresholds (invest_min, iso_min, etc.)
        domain_catalogs: Dict of domain -> catalog file path
    
    Returns:
        SHA-256 hex digest
    
    Example rules_descriptor:
        {
            "rules_md_hash": "abc123...",
            "thresholds": {"invest_min": 4.3, "iso_min": 3.5},
            "domain_catalogs": {"hospital": "def456...", "school": "ghi789..."}
        }
    """
    # Hash RULES.md
    rules_md_hash = sha256_hex(rules_md_path.read_bytes())
    
    # Hash domain catalogs
    catalog_hashes = {}
    for domain, catalog_path in sorted(domain_catalogs.items()):
        if catalog_path.exists():
            catalog_hashes[domain] = sha256_hex(catalog_path.read_bytes())
        else:
            catalog_hashes[domain] = "missing"
    
    # Build rules descriptor
    rules_descriptor = {
        "rules_md_hash": rules_md_hash,
        "thresholds": dict(sorted(thresholds.items())),  # Sort keys
        "domain_catalogs": catalog_hashes,
        "version": 1
    }
    
    return sha256_hex(canonical_json(rules_descriptor))


def compute_workflow_version(workflow_descriptor: dict) -> str:
    """
    Compute SHA-256 hash of workflow graph definition.
    
    Args:
        workflow_descriptor: Dict with nodes, edges, guards
    
    Returns:
        SHA-256 hex digest
    
    Supports both descriptor shapes used in this repo:
    - nodes as list[str] (e.g., ["NodeA", "NodeB", ...])
    - nodes as list[dict] with at least an "id" field
    """
    def _canon_json_for_sort(obj: Any) -> str:
        # canonical_json already sorts keys, but returns bytes-like; json string is fine for sorting.
        # Use a stable representation even when values are not JSON-native.
        try:
            raw = canonical_json(obj)
            if isinstance(raw, (bytes, bytearray)):
                return raw.decode("utf-8", errors="replace")
            return str(raw)
        except Exception:
            return str(obj)

    # Normalize nodes into dicts with an id.
    nodes_raw = list(workflow_descriptor.get("nodes", []) or [])
    nodes_norm: list[dict[str, Any]] = []
    for n in nodes_raw:
        if isinstance(n, str):
            nodes_norm.append({"id": n})
        elif isinstance(n, dict):
            if "id" in n:
                nodes_norm.append(dict(n))
            else:
                # Best-effort: preserve original shape but provide a sortable id.
                nodes_norm.append({"id": _canon_json_for_sort(n), **dict(n)})
        else:
            nodes_norm.append({"id": str(n)})

    # Normalize edges.
    edges_raw = list(workflow_descriptor.get("edges", []) or [])
    edges_norm: list[dict[str, Any]] = []
    for e in edges_raw:
        if isinstance(e, dict):
            edges_norm.append(dict(e))
        else:
            edges_norm.append({"from": None, "to": None, "raw": str(e)})

    # Normalize guards.
    guards_raw = list(workflow_descriptor.get("guards", []) or [])
    guards_norm: list[dict[str, Any]] = []
    for g in guards_raw:
        if isinstance(g, dict):
            guards_norm.append(dict(g))
        else:
            guards_norm.append({"raw": str(g)})

    # Ensure stable ordering
    descriptor = {
        "nodes": sorted(nodes_norm, key=lambda n: str(n.get("id") or "")),
        "edges": sorted(
            edges_norm,
            key=lambda e: (
                str(e.get("from") or ""),
                str(e.get("to") or ""),
                _canon_json_for_sort(e),
            ),
        ),
        "guards": sorted(guards_norm, key=_canon_json_for_sort),
        "version": workflow_descriptor.get("version", 1),
    }
    
    return sha256_hex(canonical_json(descriptor))


# ============================================================================
# Testing Helpers
# ============================================================================

def verify_determinism(obj1: Any, obj2: Any) -> bool:
    """
    Verify two objects hash to the same value (after normalization).
    
    Used for testing determinism.
    
    Args:
        obj1, obj2: Objects to compare
    
    Returns:
        True if hashes match
    """
    hash1 = sha256_hex(canonical_json(obj1))
    hash2 = sha256_hex(canonical_json(obj2))
    return hash1 == hash2


# ============================================================================
# Phase 2: RunState Checkpoint Hashing
# ============================================================================

def state_sha256(state_obj: Any) -> str:
    """
    Hash a state-like object deterministically (for checkpoints).
    
    Uses canonical JSON serialization from canonical.py module.
    This ensures timestamps/metrics are excluded automatically.
    
    Args:
        state_obj: State object (typically RunState.model_dump())
    
    Returns:
        SHA-256 hex digest
    
    Example:
        >>> state = RunState(run_id="run-123", session_id="sess-456")
        >>> state_sha256(state.model_dump())
        'abc123def456...'
    """
    from maf.state.canonical import canonical_json_bytes
    
    payload = canonical_json_bytes(state_obj)
    return sha256_hex(payload)
