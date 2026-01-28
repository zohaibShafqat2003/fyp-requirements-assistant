"""
Correlation Context for AIMARES API

Provides:
- Standard header constants (single source of truth)
- CorrelationContext dataclass
- Helper functions to build/extract headers

Every internal call (agents/tools/orchestrator) should carry these headers
for consistent logging and tracing.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Dict, Optional


# ============================================================
# Header Constants (Canonical Names)
# ============================================================

HDR_SESSION = "X-Session-Id"
HDR_RUN = "X-Run-Id"
HDR_AGENT = "X-Agent"
HDR_IDX = "X-Trace-Idx"
HDR_REQUEST_ID = "X-Request-Id"

# Lowercase versions for header lookup (HTTP headers are case-insensitive)
HDR_SESSION_LOWER = HDR_SESSION.lower()
HDR_RUN_LOWER = HDR_RUN.lower()
HDR_AGENT_LOWER = HDR_AGENT.lower()
HDR_IDX_LOWER = HDR_IDX.lower()
HDR_REQUEST_ID_LOWER = HDR_REQUEST_ID.lower()


# ============================================================
# Correlation Context
# ============================================================

@dataclass
class CorrelationContext:
    """
    Correlation context for tracing requests through the system.
    
    This context should be passed to all internal calls to ensure
    consistent logging and metrics correlation.
    
    Usage:
        ctx = CorrelationContext(
            session_id="sess-123",
            run_id="run-456",
            agent="BusinessAnalystAgent",
        )
        headers = ctx.to_headers()
        # Use headers in internal HTTP calls
    """
    
    session_id: Optional[str] = None
    run_id: Optional[str] = None
    agent: Optional[str] = None
    idx: Optional[int] = None
    request_id: Optional[str] = None
    
    def to_headers(self) -> Dict[str, str]:
        """
        Convert context to HTTP headers dict.
        
        Only includes non-null values.
        """
        headers: Dict[str, str] = {}
        
        if self.session_id:
            headers[HDR_SESSION] = self.session_id
        if self.run_id:
            headers[HDR_RUN] = self.run_id
        if self.agent:
            headers[HDR_AGENT] = self.agent
        if self.idx is not None:
            headers[HDR_IDX] = str(self.idx)
        if self.request_id:
            headers[HDR_REQUEST_ID] = self.request_id
        
        return headers
    
    def with_agent(self, agent: str) -> "CorrelationContext":
        """Return a new context with updated agent."""
        return CorrelationContext(
            session_id=self.session_id,
            run_id=self.run_id,
            agent=agent,
            idx=self.idx,
            request_id=self.request_id,
        )
    
    def with_idx(self, idx: int) -> "CorrelationContext":
        """Return a new context with updated idx."""
        return CorrelationContext(
            session_id=self.session_id,
            run_id=self.run_id,
            agent=self.agent,
            idx=idx,
            request_id=self.request_id,
        )
    
    def is_complete(self) -> bool:
        """Check if required fields (session_id, run_id, agent) are set."""
        return bool(self.session_id and self.run_id and self.agent)
    
    def __repr__(self) -> str:
        return (
            f"CorrelationContext("
            f"session={self.session_id[:8] if self.session_id else None}..., "
            f"run={self.run_id[:8] if self.run_id else None}..., "
            f"agent={self.agent}, idx={self.idx})"
        )


# ============================================================
# Helper Functions
# ============================================================

def make_headers(ctx: Optional[CorrelationContext]) -> Dict[str, str]:
    """
    Build correlation headers from context.
    
    Args:
        ctx: Correlation context (may be None)
    
    Returns:
        Dict of headers with only non-null values
    """
    if ctx is None:
        return {}
    return ctx.to_headers()


def extract_from_headers(headers: Dict[str, str]) -> CorrelationContext:
    """
    Extract correlation context from HTTP headers.
    
    Headers are case-insensitive, so we check lowercase versions.
    
    Args:
        headers: HTTP headers dict
    
    Returns:
        CorrelationContext populated from headers
    """
    # Normalize header keys to lowercase for lookup
    lower_headers = {k.lower(): v for k, v in headers.items()}
    
    idx_str = lower_headers.get(HDR_IDX_LOWER)
    idx = int(idx_str) if idx_str and idx_str.isdigit() else None
    
    return CorrelationContext(
        session_id=lower_headers.get(HDR_SESSION_LOWER),
        run_id=lower_headers.get(HDR_RUN_LOWER),
        agent=lower_headers.get(HDR_AGENT_LOWER),
        idx=idx,
        request_id=lower_headers.get(HDR_REQUEST_ID_LOWER),
    )


def create_context(
    session_id: str,
    run_id: str,
    agent: str = "orchestrator",
    idx: Optional[int] = None,
    request_id: Optional[str] = None,
) -> CorrelationContext:
    """
    Create a new correlation context.
    
    Args:
        session_id: Session identifier
        run_id: Run identifier
        agent: Current agent name (default: "orchestrator")
        idx: Trace event index (optional)
        request_id: Request identifier (optional)
    
    Returns:
        CorrelationContext instance
    """
    return CorrelationContext(
        session_id=session_id,
        run_id=run_id,
        agent=agent,
        idx=idx,
        request_id=request_id,
    )


# ============================================================
# Thread-Local Current Context
# ============================================================

import threading
_context_storage = threading.local()


def get_current_context() -> Optional[CorrelationContext]:
    """Get the current correlation context (if set)."""
    return getattr(_context_storage, "current", None)


def set_current_context(ctx: Optional[CorrelationContext]) -> None:
    """Set the current correlation context."""
    _context_storage.current = ctx


def clear_current_context() -> None:
    """Clear the current correlation context."""
    _context_storage.current = None


class correlation_scope:
    """
    Context manager for setting correlation context within a scope.
    
    Usage:
        with correlation_scope(ctx):
            # ctx is now the current context
            do_work()
        # ctx is cleared after the block
    """
    
    def __init__(self, ctx: CorrelationContext):
        self.ctx = ctx
        self.previous: Optional[CorrelationContext] = None
    
    def __enter__(self) -> CorrelationContext:
        self.previous = get_current_context()
        set_current_context(self.ctx)
        return self.ctx
    
    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        set_current_context(self.previous)


# ============================================================
# Enforcement Configuration
# ============================================================

def is_enforcement_enabled() -> bool:
    """
    Check if correlation header enforcement is enabled.
    
    Controlled by REQUIRE_CORRELATION_HEADERS env var.
    Default: True in production, can be disabled for dev.
    """
    return os.getenv("REQUIRE_CORRELATION_HEADERS", "true").lower() in ("true", "1", "yes")


# Endpoints that require correlation headers (internal/orchestrator endpoints)
ENFORCED_PATH_PREFIXES = (
    "/crew/run",
    "/rag/search",
    "/trace/emit",
    "/compose",
)

# Endpoints that additionally require X-Trace-Idx
TRACE_ENDPOINTS = (
    "/trace/emit",
)


def requires_correlation(path: str) -> bool:
    """Check if a path requires correlation headers."""
    return any(path.startswith(prefix) for prefix in ENFORCED_PATH_PREFIXES)


def requires_trace_idx(path: str) -> bool:
    """Check if a path requires X-Trace-Idx header."""
    return any(path.startswith(prefix) for prefix in TRACE_ENDPOINTS)


# ============================================================
# FastAPI Dependencies for Header Enforcement
# ============================================================

from fastapi import Request, HTTPException


def require_correlation_headers(request: Request) -> CorrelationContext:
    """
    FastAPI dependency that requires correlation headers.
    
    Enforces:
    - X-Session-Id (required)
    - X-Run-Id (required)
    - X-Agent (required)
    
    Returns CorrelationContext if valid, raises 400 if missing.
    
    Usage:
        @router.post("/internal/endpoint")
        async def endpoint(ctx: CorrelationContext = Depends(require_correlation_headers)):
            ...
    """
    if not is_enforcement_enabled():
        # Return context from headers if available, or empty context
        return extract_from_headers(dict(request.headers))
    
    headers = dict(request.headers)
    ctx = extract_from_headers(headers)
    
    missing = []
    if not ctx.session_id:
        missing.append(HDR_SESSION)
    if not ctx.run_id:
        missing.append(HDR_RUN)
    if not ctx.agent:
        missing.append(HDR_AGENT)
    
    if missing:
        raise HTTPException(
            status_code=400,
            detail=f"Missing required correlation header(s): {', '.join(missing)}"
        )
    
    # Store in request state for downstream use
    request.state.correlation_context = ctx
    
    return ctx


def require_trace_headers(request: Request) -> CorrelationContext:
    """
    FastAPI dependency that requires trace-level correlation headers.
    
    Enforces all of require_correlation_headers plus:
    - X-Trace-Idx (required for trace endpoints)
    
    Returns CorrelationContext if valid, raises 400 if missing.
    
    Usage:
        @router.post("/trace/emit")
        async def emit(ctx: CorrelationContext = Depends(require_trace_headers)):
            ...
    """
    ctx = require_correlation_headers(request)
    
    if not is_enforcement_enabled():
        return ctx
    
    if ctx.idx is None:
        raise HTTPException(
            status_code=400,
            detail=f"Missing required header: {HDR_IDX}"
        )
    
    return ctx


async def correlation_header_guard(request: Request, call_next):
    """
    Middleware that enforces correlation headers on specific endpoints.
    
    This is an alternative to using dependencies - useful when you want
    to apply enforcement globally without modifying each endpoint.
    
    Add to app:
        app.middleware("http")(correlation_header_guard)
    """
    path = request.url.path
    
    if not is_enforcement_enabled():
        return await call_next(request)
    
    # Check if this path requires correlation headers
    if requires_correlation(path):
        headers = dict(request.headers)
        ctx = extract_from_headers(headers)
        
        missing = []
        if not ctx.session_id:
            missing.append(HDR_SESSION)
        if not ctx.run_id:
            missing.append(HDR_RUN)
        if not ctx.agent:
            missing.append(HDR_AGENT)
        
        # Check for trace idx if needed
        if requires_trace_idx(path) and ctx.idx is None:
            missing.append(HDR_IDX)
        
        if missing:
            from fastapi.responses import JSONResponse
            return JSONResponse(
                status_code=400,
                content={
                    "ok": False,
                    "error": {
                        "code": "MISSING_CORRELATION_HEADERS",
                        "message": f"Missing required correlation header(s): {', '.join(missing)}",
                        "details": {"missing_headers": missing},
                    }
                }
            )
        
        # Store context in request state
        request.state.correlation_context = ctx
    
    return await call_next(request)
