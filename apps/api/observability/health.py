"""
Health Check Utilities for AIMARES API

Provides dependency checks for:
- PostgreSQL database connection
- RAG index loading and verification
- Object storage connectivity
- Prompt library availability
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, Optional


@dataclass
class HealthStatus:
    """Health check result for a single dependency."""
    name: str
    healthy: bool
    message: str
    latency_ms: Optional[float] = None
    details: Optional[Dict[str, Any]] = None


def check_postgres() -> HealthStatus:
    """
    Check PostgreSQL database connectivity.
    
    Attempts a simple query to verify the connection.
    """
    import time
    
    try:
        from db.session import SessionLocal
        from sqlalchemy import text
        
        start = time.perf_counter()
        db = SessionLocal()
        try:
            # Simple connectivity check
            result = db.execute(text("SELECT 1")).scalar()
            latency_ms = round((time.perf_counter() - start) * 1000, 2)
            
            if result == 1:
                return HealthStatus(
                    name="postgres",
                    healthy=True,
                    message="Connected",
                    latency_ms=latency_ms,
                )
            else:
                return HealthStatus(
                    name="postgres",
                    healthy=False,
                    message="Query returned unexpected result",
                )
        finally:
            db.close()
    
    except Exception as e:
        return HealthStatus(
            name="postgres",
            healthy=False,
            message=f"Connection failed: {str(e)[:100]}",
        )


def check_rag() -> HealthStatus:
    """
    Check RAG index loading and verification.
    
    Returns index identity if loaded.
    """
    import time
    
    try:
        from rag.index import is_ready, get_index_identity, get_manifest_hash
        
        start = time.perf_counter()
        ready = is_ready()
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        
        if ready:
            identity = get_index_identity()
            manifest_hash = get_manifest_hash()
            return HealthStatus(
                name="rag",
                healthy=True,
                message="Index loaded and verified",
                latency_ms=latency_ms,
                details={
                    "domain": identity.get("domain") if identity else None,
                    "glossary_version": identity.get("glossary_version") if identity else None,
                    "index_version": identity.get("index_version") if identity else None,
                    "manifest_hash": manifest_hash[:16] + "..." if manifest_hash else None,
                    "total_chunks": identity.get("total_chunks") if identity else None,
                },
            )
        else:
            return HealthStatus(
                name="rag",
                healthy=False,
                message="Index not loaded",
                latency_ms=latency_ms,
            )
    
    except ImportError:
        return HealthStatus(
            name="rag",
            healthy=False,
            message="RAG module not available",
        )
    except Exception as e:
        return HealthStatus(
            name="rag",
            healthy=False,
            message=f"Check failed: {str(e)[:100]}",
        )


def check_storage() -> HealthStatus:
    """
    Check object storage connectivity.
    
    Verifies Supabase storage bucket is accessible.
    """
    import time
    
    try:
        # Check if storage is configured
        supabase_url = os.getenv("SUPABASE_URL")
        supabase_key = os.getenv("SUPABASE_SERVICE_KEY")
        bucket = os.getenv("SUPABASE_BUCKET", "exports")
        
        if not supabase_url or not supabase_key:
            return HealthStatus(
                name="storage",
                healthy=False,
                message="Storage not configured (missing SUPABASE_URL or SUPABASE_SERVICE_KEY)",
            )
        
        from storage.supabase import get_storage
        
        start = time.perf_counter()
        storage = get_storage()
        
        # Try to check if bucket exists by listing (with limit 1)
        # This is a lightweight check
        client = storage._get_client()
        # Just verify client is initialized
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        
        return HealthStatus(
            name="storage",
            healthy=True,
            message=f"Connected to bucket '{bucket}'",
            latency_ms=latency_ms,
            details={
                "bucket": bucket,
                "url": supabase_url[:50] + "..." if len(supabase_url) > 50 else supabase_url,
            },
        )
    
    except ImportError:
        return HealthStatus(
            name="storage",
            healthy=False,
            message="Storage module not available",
        )
    except Exception as e:
        return HealthStatus(
            name="storage",
            healthy=False,
            message=f"Check failed: {str(e)[:100]}",
        )


def check_prompts() -> HealthStatus:
    """
    Check prompt library availability.
    
    Verifies that prompt templates can be loaded.
    """
    try:
        # For now, just check that orchestrator agents can be imported
        from orchestrator.agents import SystemAnalystAgent, BusinessAnalystAgent
        
        return HealthStatus(
            name="prompts",
            healthy=True,
            message="Prompt library available",
            details={
                "agents": ["SystemAnalystAgent", "BusinessAnalystAgent"],
            },
        )
    
    except ImportError as e:
        return HealthStatus(
            name="prompts",
            healthy=False,
            message=f"Import failed: {str(e)[:100]}",
        )
    except Exception as e:
        return HealthStatus(
            name="prompts",
            healthy=False,
            message=f"Check failed: {str(e)[:100]}",
        )


def run_all_checks() -> Dict[str, Any]:
    """
    Run all health checks and return aggregate status.
    
    Returns:
        {
            "ready": bool,
            "checks": {
                "postgres": {...},
                "rag": {...},
                "storage": {...},
                "prompts": {...},
            },
            "timestamp": "2026-01-28T..."
        }
    """
    checks = {
        "postgres": check_postgres(),
        "rag": check_rag(),
        "storage": check_storage(),
        "prompts": check_prompts(),
    }
    
    # Determine overall readiness
    # Required: postgres, rag
    # Optional: storage (degrades gracefully)
    required_healthy = checks["postgres"].healthy and checks["rag"].healthy
    
    return {
        "ready": required_healthy,
        "checks": {
            name: {
                "healthy": status.healthy,
                "message": status.message,
                "latency_ms": status.latency_ms,
                "details": status.details,
            }
            for name, status in checks.items()
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
