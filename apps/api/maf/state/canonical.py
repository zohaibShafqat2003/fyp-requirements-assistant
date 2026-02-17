"""
Canonical JSON Serialization

Deterministic JSON serialization for checkpoint hashing.

Phase 2: Ensures RunState hashes are stable across runs.
"""

from __future__ import annotations

import json
from typing import Any


# Exclude non-deterministic fields from checkpoint hashing
EXCLUDED_FIELDS = {
    "ts", "timestamp", "created_at", "updated_at", "completed_at",
    "latency_ms", "duration_ms", "tokens_in_est", "tokens_out_est"
}


def _strip_excluded(obj: Any) -> Any:
    """
    Recursively remove excluded fields from objects.
    
    Args:
        obj: Object to clean (dict, list, or primitive)
    
    Returns:
        Cleaned object
    """
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if k in EXCLUDED_FIELDS:
                continue
            out[k] = _strip_excluded(v)
        return out
    
    if isinstance(obj, list):
        return [_strip_excluded(x) for x in obj]
    
    return obj


def canonical_json_bytes(obj: Any) -> bytes:
    """
    Deterministic JSON bytes.
    
    Rules:
    - Remove excluded fields (timestamps, metrics)
    - Sort keys alphabetically
    - Stable separators (no whitespace)
    - UTF-8 encoding
    
    Args:
        obj: Object to serialize (dict, list, or primitive)
    
    Returns:
        Canonical JSON bytes
    """
    cleaned = _strip_excluded(obj)
    s = json.dumps(
        cleaned,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":")
    )
    return s.encode("utf-8")


__all__ = ["canonical_json_bytes", "EXCLUDED_FIELDS"]
