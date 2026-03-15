# -*- coding: utf-8 -*-
"""
L5 – Trace Log Composer (Step 3)
Produces trace.jsonl from the in-memory trace records for a run.
"""

from __future__ import annotations

import json
from typing import Iterable, Mapping, Any, List


def build_trace_jsonl(records: Iterable[Mapping[str, Any]]) -> bytes:
    """
    Serialize trace records as JSON Lines (JSONL format).
    
    Each element in 'records' should already be JSON-serializable
    (e.g. dict with idx, ts, agent, type, data).
    
    Returns:
        UTF-8 encoded bytes with one JSON object per line.
    """
    lines: List[str] = []

    for rec in records:
        # Ensure it's a plain dict for json.dumps
        if not isinstance(rec, dict):
            rec = dict(rec)  # type: ignore[arg-type]
        lines.append(json.dumps(rec, ensure_ascii=False))

    # Join with newlines to create JSON Lines format
    text = "\n".join(lines)
    return text.encode("utf-8")
