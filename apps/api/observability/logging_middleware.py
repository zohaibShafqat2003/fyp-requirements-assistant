"""
Structured Logging Middleware for AIMARES API

Logs one JSON line per request with:
- Core: ts_utc, method, path, status_code, latency_ms, client_ip, user_agent
- Correlation: session_id, run_id, agent, idx (from path/query/headers/state)
- Extras: request_id, error (if exception)

DOES NOT log: request bodies, signed URLs, secrets/tokens
"""

from __future__ import annotations

import json
import logging
import re
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp

# Logger specifically for HTTP request logs
http_logger = logging.getLogger("aimares.http")

# Paths to skip logging (health checks are noisy)
SKIP_PATHS = {"/health", "/live", "/ready", "/metrics", "/debug/routes"}

# Patterns to extract session_id/run_id from paths
SESSION_PATH_PATTERN = re.compile(r"/(?:sessions?|download)/([a-f0-9\-]{36})")
RUN_PATH_PATTERN = re.compile(r"/(?:runs?|crew/run)/([a-f0-9\-]{36})")
TRACE_PATH_PATTERN = re.compile(r"/trace/([a-f0-9\-]{36})")


def extract_correlation_ids(request: Request) -> Dict[str, Optional[str]]:
    """
    Extract session_id, run_id, agent, idx from request using layered extraction.
    
    Extraction order (first non-null wins):
    1. Headers (authoritative for internal calls) - X-Session-Id, X-Run-Id, X-Agent, X-Trace-Idx
    2. Path parameters (e.g., /download/{session_id}/info)
    3. Query parameters (e.g., ?session_id=...&run_id=...)
    4. Request state (set by routers - fallback)
    
    Headers are prioritized because internal calls should always set them,
    ensuring consistent correlation even if endpoint paths differ.
    """
    session_id: Optional[str] = None
    run_id: Optional[str] = None
    agent: Optional[str] = None
    idx: Optional[str] = None
    
    # 1. Extract from headers FIRST (authoritative for internal calls)
    headers = request.headers
    session_id = headers.get("x-session-id")
    run_id = headers.get("x-run-id")
    agent = headers.get("x-agent")
    idx = headers.get("x-trace-idx")
    
    path = request.url.path
    
    # 2. Extract from path (fallback if headers not set)
    if not session_id:
        session_match = SESSION_PATH_PATTERN.search(path)
        if session_match:
            session_id = session_match.group(1)
    
    if not run_id:
        run_match = RUN_PATH_PATTERN.search(path)
        if run_match:
            run_id = run_match.group(1)
    
    if not session_id:
        trace_match = TRACE_PATH_PATTERN.search(path)
        if trace_match:
            session_id = trace_match.group(1)
    
    # 3. Extract from query params (fallback)
    query_params = request.query_params
    session_id = session_id or query_params.get("session_id")
    run_id = run_id or query_params.get("run_id")
    
    # 4. Extract from request state (set by routers - last resort)
    state = getattr(request, "state", None)
    if state:
        session_id = session_id or getattr(state, "session_id", None)
        run_id = run_id or getattr(state, "run_id", None)
        agent = agent or getattr(state, "agent", None)
        idx = idx or getattr(state, "idx", None)
    
    return {
        "session_id": session_id,
        "run_id": run_id,
        "agent": agent,
        "idx": idx,
    }


def _sanitize_path(path: str) -> str:
    """
    Sanitize path for logging - remove signed URL tokens if present.
    """
    # Remove query strings that might contain tokens
    if "?" in path:
        path = path.split("?")[0]
    return path


class StructuredLoggingMiddleware(BaseHTTPMiddleware):
    """
    Middleware that logs each request as a single JSON line.
    
    Usage:
        app.add_middleware(StructuredLoggingMiddleware)
    """
    
    def __init__(self, app: ASGIApp, skip_paths: set = None):
        super().__init__(app)
        self.skip_paths = skip_paths or SKIP_PATHS
    
    async def dispatch(self, request: Request, call_next) -> Response:
        # Use existing X-Request-Id if provided, else generate one
        # This allows clients to correlate their requests with server logs
        incoming_request_id = request.headers.get("x-request-id")
        request_id = incoming_request_id or str(uuid.uuid4())
        
        # Store in state for downstream use
        request.state.request_id = request_id
        
        # Start timing
        start_time = time.perf_counter()
        
        # Extract correlation IDs early
        correlation = extract_correlation_ids(request)
        
        # Process request
        response: Optional[Response] = None
        error: Optional[str] = None
        status_code: int = 500
        
        try:
            response = await call_next(request)
            status_code = response.status_code
            
            # Echo X-Request-Id back in response headers
            # Clients can use this to report bugs or search logs
            response.headers["X-Request-Id"] = request_id
            
        except Exception as e:
            error = str(e)
            raise
        finally:
            # Calculate latency
            latency_ms = round((time.perf_counter() - start_time) * 1000, 2)
            
            # Skip logging for noisy paths
            path = request.url.path
            if path not in self.skip_paths:
                self._log_request(
                    request=request,
                    request_id=request_id,
                    status_code=status_code,
                    latency_ms=latency_ms,
                    correlation=correlation,
                    error=error,
                )
        
        return response
    
    def _log_request(
        self,
        request: Request,
        request_id: str,
        status_code: int,
        latency_ms: float,
        correlation: Dict[str, Optional[str]],
        error: Optional[str] = None,
    ) -> None:
        """Emit structured JSON log line."""
        # Get client info
        client_ip = request.client.host if request.client else None
        user_agent = request.headers.get("user-agent", "")[:200]  # Truncate
        
        log_entry: Dict[str, Any] = {
            "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            "level": "ERROR" if error else ("WARN" if status_code >= 400 else "INFO"),
            "event": "http_request",
            "request_id": request_id,
            "method": request.method,
            "path": _sanitize_path(request.url.path),
            "status": status_code,
            "latency_ms": latency_ms,
            "client_ip": client_ip,
            "user_agent": user_agent[:100] if user_agent else None,
            # Correlation IDs
            "session_id": correlation.get("session_id"),
            "run_id": correlation.get("run_id"),
            "agent": correlation.get("agent"),
            "idx": correlation.get("idx"),
        }
        
        # Add error if present
        if error:
            log_entry["error"] = error[:500]  # Truncate error message
        
        # Log as JSON line
        http_logger.info(json.dumps(log_entry, default=str))
