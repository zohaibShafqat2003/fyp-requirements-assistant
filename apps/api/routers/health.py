# -*- coding: utf-8 -*-
"""
Health and Metrics Router for AIMARES API

Provides:
- GET /live — Process liveness check
- GET /ready — Dependency readiness check
- GET /metrics — Prometheus-style metrics (text) or JSON
"""

from __future__ import annotations

from fastapi import APIRouter, Query, Response

from observability.health import run_all_checks, check_postgres, check_rag
from observability.metrics import metrics

router = APIRouter()


@router.get("/live")
async def liveness():
    """
    Liveness check — is the process running?
    
    Always returns 200 if the server can respond.
    Used by k8s/load balancers to know if process is alive.
    """
    import os
    return {
        "live": True,
        "JIRA_ENABLE_EPIC_AUTOMATION": os.getenv("JIRA_ENABLE_EPIC_AUTOMATION"),
        "JIRA_ENABLE_SPRINT_AUTOMATION": os.getenv("JIRA_ENABLE_SPRINT_AUTOMATION")
    }


@router.get("/ready")
async def readiness():
    """
    Readiness check — can the service handle requests?
    
    Checks critical dependencies:
    - PostgreSQL database
    - RAG index loaded
    - Object storage (optional, degrades gracefully)
    - Prompt library
    
    Returns 200 if ready, 503 if not.
    """
    result = run_all_checks()
    
    # Get RAG identity for pinning info
    rag_identity = None
    rag_manifest_hash = None
    try:
        from rag.index import get_index_identity, get_manifest_hash
        rag_identity = get_index_identity()
        rag_manifest_hash = get_manifest_hash()
    except Exception:
        pass
    
    response_data = {
        "ready": result["ready"],
        "checks": result["checks"],
        "index_identity": {
            "domain": rag_identity.get("domain") if rag_identity else None,
            "glossary_version": rag_identity.get("glossary_version") if rag_identity else None,
            "index_version": rag_identity.get("index_version") if rag_identity else None,
            "rag_manifest_hash": rag_manifest_hash,
        } if rag_identity else None,
        "timestamp": result["timestamp"],
    }
    
    if result["ready"]:
        return response_data
    else:
        return Response(
            content=__import__("json").dumps(response_data),
            status_code=503,
            media_type="application/json",
        )


@router.get("/metrics")
async def metrics_endpoint(
    format: str = Query("prometheus", description="Output format: 'prometheus' or 'json'"),
):
    """
    Metrics endpoint for observability.
    
    Supports two formats:
    - prometheus: Prometheus text exposition format (default)
    - json: JSON format for dashboards
    
    Metrics include:
    - HTTP request counts and latencies
    - Pipeline run counts (started, completed, failed)
    - RAG search counts and latencies
    - Token usage estimates
    """
    if format == "json":
        return metrics.export_json()
    else:
        # Prometheus text format
        content = metrics.export_prometheus()
        return Response(
            content=content,
            media_type="text/plain; charset=utf-8",
        )


@router.get("/metrics/summary")
async def metrics_summary():
    """
    Quick summary of key metrics for ops dashboard.
    """
    # Get key counters
    runs_started = metrics.counter_get("runs_started_total")
    runs_completed = metrics.counter_get("runs_completed_total")
    runs_failed = metrics.counter_get("runs_failed_total")
    rag_searches = metrics.counter_get("rag_search_total")
    tokens_in = metrics.counter_get("tokens_in_total")
    tokens_out = metrics.counter_get("tokens_out_total")
    
    # Get current gauges
    runs_in_progress = metrics.gauge_get("runs_in_progress")
    quality_invest = metrics.gauge_get("quality_avg_invest")
    quality_iso = metrics.gauge_get("quality_avg_iso")
    
    return {
        "runs": {
            "started": runs_started,
            "completed": runs_completed,
            "failed": runs_failed,
            "in_progress": runs_in_progress,
            "success_rate": round(runs_completed / runs_started * 100, 1) if runs_started > 0 else 0,
        },
        "rag": {
            "searches": rag_searches,
        },
        "tokens": {
            "in": tokens_in,
            "out": tokens_out,
            "total": tokens_in + tokens_out,
        },
        "quality": {
            "avg_invest": round(quality_invest, 2) if quality_invest else None,
            "avg_iso": round(quality_iso, 2) if quality_iso else None,
        },
    }
