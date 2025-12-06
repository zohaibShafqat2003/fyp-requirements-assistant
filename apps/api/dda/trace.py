# apps/api/dda/trace.py
"""
Lightweight trace event emitter for L1 DDA.

This module provides a simple trace emission mechanism that satisfies
the "trace mindset" spec. Events are logged for now but can be wired
into a central trace pipeline or message bus later.
"""

from __future__ import annotations

from typing import Any, Dict
import logging

logger = logging.getLogger("dda.trace")


def emit_trace(event: Dict[str, Any]) -> None:
    """
    Emit a trace event for L1 DDA operations.

    For now, this logs a JSON-like dict. Later, it can be wired into
    your central /trace pipeline or message bus.

    Args:
        event: Dictionary containing trace event data.
    """
    try:
        logger.info("dda_trace_event: %s", event)
    except Exception:
        # Never let trace failures break main flow
        pass

