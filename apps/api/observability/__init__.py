# -*- coding: utf-8 -*-
"""
L6 Step 6 — Observability Module

Provides:
- Structured JSON logging middleware
- In-memory metrics counters
- Prometheus-style /metrics endpoint
- Health check utilities
- Per-run statistics tracking
- Correlation context for request tracing
"""

from .logging_middleware import StructuredLoggingMiddleware, extract_correlation_ids
from .metrics import (
    metrics,
    MetricsCollector,
    MetricNames,
    increment_counter,
    observe_histogram,
    set_gauge,
)
from .health import check_postgres, check_rag, check_storage, HealthStatus
from .run_stats import (
    RunStats,
    create_run_stats,
    finalize_run_stats,
    get_current_run_stats,
    set_current_run_stats,
)
from .correlation import (
    # Header constants
    HDR_SESSION,
    HDR_RUN,
    HDR_AGENT,
    HDR_IDX,
    HDR_REQUEST_ID,
    # Context
    CorrelationContext,
    create_context,
    make_headers,
    extract_from_headers,
    # Thread-local context
    get_current_context,
    set_current_context,
    clear_current_context,
    correlation_scope,
    # Enforcement
    is_enforcement_enabled,
    requires_correlation,
    requires_trace_idx,
    # FastAPI dependencies
    require_correlation_headers,
    require_trace_headers,
    correlation_header_guard,
)

__all__ = [
    # Logging
    "StructuredLoggingMiddleware",
    "extract_correlation_ids",
    # Metrics
    "metrics",
    "MetricsCollector",
    "MetricNames",
    "increment_counter",
    "observe_histogram",
    "set_gauge",
    # Health
    "check_postgres",
    "check_rag",
    "check_storage",
    "HealthStatus",
    # Run Stats
    "RunStats",
    "create_run_stats",
    "finalize_run_stats",
    "get_current_run_stats",
    "set_current_run_stats",
    # Correlation
    "HDR_SESSION",
    "HDR_RUN",
    "HDR_AGENT",
    "HDR_IDX",
    "HDR_REQUEST_ID",
    "CorrelationContext",
    "create_context",
    "make_headers",
    "extract_from_headers",
    "get_current_context",
    "set_current_context",
    "clear_current_context",
    "correlation_scope",
    "is_enforcement_enabled",
    "requires_correlation",
    "requires_trace_idx",
    # FastAPI dependencies
    "require_correlation_headers",
    "require_trace_headers",
    "correlation_header_guard",
]
