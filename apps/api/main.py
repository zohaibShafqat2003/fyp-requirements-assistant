# -*- coding: utf-8 -*-
from fastapi import FastAPI, Request

from fastapi.middleware.cors import CORSMiddleware

from fastapi.responses import JSONResponse

from fastapi.exceptions import RequestValidationError

import os

import sys

import logging

from pathlib import Path



from dotenv import load_dotenv



# Load .env from apps/api directory (not workspace root)

API_ROOT = Path(__file__).resolve().parent



# Allow running both:

# - `uvicorn main:app` from `apps/api`

# - `uvicorn apps.api.main:app` from repo root

# by ensuring `apps/api` is on sys.path so imports like `routers` and `schemas` work.

api_root_s = str(API_ROOT)

if api_root_s not in sys.path:

    sys.path.insert(0, api_root_s)

load_dotenv(API_ROOT / ".env")



# Configure structured logging

logging.basicConfig(

    level=logging.INFO,

    format="%(message)s",  # JSON logs from middleware

    handlers=[logging.StreamHandler()],

)



# Startup env sanity check

print("\n=== Environment Variables ===")

print(f"SUPABASE_URL set: {bool(os.getenv('SUPABASE_URL'))}")

print(f"SUPABASE_SERVICE_KEY set: {bool(os.getenv('SUPABASE_SERVICE_KEY'))}")

print(f"DATABASE_URL set: {bool(os.getenv('DATABASE_URL'))}")

if not os.getenv('STITCH_API_KEY', '').strip():
    print("[WARN] STITCH_API_KEY is not set. POST /api/stitch/generate-screen will return 503.")
else:
    print("[OK] STITCH_API_KEY set (Stitch MCP integration active)")

print("============================\n")



# Preload torch to stabilize DLL init on Windows (prevents mid-run failures)

if os.getenv("RAG_ENABLED", "true").lower() == "true":

    try:

        import torch

        print(f"[OK] torch preloaded: {torch.__version__}")

    except Exception as e:

        print(f"[WARN] torch preload failed: {repr(e)}")



# Import strategy:

# -*- coding: utf-8 -*-
from fastapi import FastAPI, Request

from fastapi.middleware.cors import CORSMiddleware

from fastapi.responses import JSONResponse

from fastapi.exceptions import RequestValidationError

import os

import sys

import logging

from pathlib import Path



from dotenv import load_dotenv



# Load .env from apps/api directory (not workspace root)

API_ROOT = Path(__file__).resolve().parent



# Allow running both:

# - `uvicorn main:app` from `apps/api`

# - `uvicorn apps.api.main:app` from repo root

# by ensuring `apps/api` is on sys.path so imports like `routers` and `schemas` work.

api_root_s = str(API_ROOT)

if api_root_s not in sys.path:

    sys.path.insert(0, api_root_s)

load_dotenv(API_ROOT / ".env")



# Configure structured logging

logging.basicConfig(

    level=logging.INFO,

    format="%(message)s",  # JSON logs from middleware

    handlers=[logging.StreamHandler()],

)



# Startup env sanity check

print("\n=== Environment Variables ===")

print(f"SUPABASE_URL set: {bool(os.getenv('SUPABASE_URL'))}")

print(f"SUPABASE_SERVICE_KEY set: {bool(os.getenv('SUPABASE_SERVICE_KEY'))}")

print(f"DATABASE_URL set: {bool(os.getenv('DATABASE_URL'))}")

if not os.getenv('STITCH_API_KEY', '').strip():
    print("[WARN] STITCH_API_KEY is not set. POST /api/stitch/generate-screen will return 503.")
else:
    print("[OK] STITCH_API_KEY set (Stitch MCP integration active)")

print("============================\n")



# Preload torch to stabilize DLL init on Windows (prevents mid-run failures)

if os.getenv("RAG_ENABLED", "true").lower() == "true":

    try:

        import torch

        print(f"[OK] torch preloaded: {torch.__version__}")

    except Exception as e:

        print(f"[WARN] torch preload failed: {repr(e)}")



# Import strategy:

# - Support running from `apps/api` (e.g. `uvicorn main:app`)

# - Support running from repo root (e.g. `uvicorn apps.api.main:app`)

try:

    from routers import sessions, crew, trace, download, dda, rag, validate, runs, health, maf, af, jira_integration, stitch, v0, proxy

    from schemas import ErrorEnvelope, ErrorObj



    from observability.logging_middleware import StructuredLoggingMiddleware

    from observability.metrics import metrics, MetricNames

except ModuleNotFoundError:

    from apps.api.routers import sessions, crew, trace, download, dda, rag, validate, runs, health, maf, af, jira_integration, stitch, v0, proxy

    from apps.api.schemas import ErrorEnvelope, ErrorObj



    from apps.api.observability.logging_middleware import StructuredLoggingMiddleware

    from apps.api.observability.metrics import metrics, MetricNames



app = FastAPI(title="AIMARES API L0", version="0.1.0")


def _validate_jira_startup_config() -> None:
    """Phase 3 hardening: validate Jira env wiring at startup when enabled."""
    if os.getenv("INTEGRATIONS_JIRA_ENABLED", "1") != "1":
        return

    missing = []
    for key in ["JIRA_BASE_URL", "JIRA_EMAIL", "JIRA_API_TOKEN", "JIRA_PROJECT_KEY"]:
        if not os.getenv(key, "").strip():
            missing.append(key)

    if missing:
        strict = os.getenv("JIRA_STRICT_STARTUP_VALIDATION", "0") == "1"
        message = (
            "Jira integration enabled but required env vars are missing: "
            + ", ".join(missing)
            + ". Set INTEGRATIONS_JIRA_ENABLED=0 to disable immediately."
        )
        if strict:
            raise RuntimeError(message)
        print(f"[WARN] {message}")


@app.on_event("startup")
async def validate_startup_integrations() -> None:
    _validate_jira_startup_config()



# Add structured logging middleware (before CORS for accurate timing)

app.add_middleware(StructuredLoggingMiddleware)



frontend_origin = os.getenv("FRONTEND_ORIGIN", "").strip()

allowed_origins = ["http://localhost:3000"]

if frontend_origin:
    allowed_origins.append(frontend_origin)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)





# Middleware to record HTTP metrics

@app.middleware("http")

async def record_http_metrics(request: Request, call_next):

    """

    Record HTTP request metrics for /metrics endpoint.

    

    IMPORTANT: Metrics labels must be LOW CARDINALITY to avoid memory explosion.

    

    Safe labels (bounded set of values):

    - method: GET, POST, PUT, DELETE, etc.

    - path: Normalized path template (UUIDs replaced with {id})

    - status: HTTP status codes (200, 400, 500, etc.)

    - agent: Agent name (bounded set of agents)

    

    NEVER add these as labels (HIGH CARDINALITY):

    - session_id, run_id (unique per request)

    - request_id (unique per request)

    - timestamps, user IDs, etc.

    

    High cardinality data goes in LOGS, not metrics.

    """

    import time

    import re

    

    start = time.perf_counter()

    response = await call_next(request)

    latency_ms = (time.perf_counter() - start) * 1000

    

    # Record metrics (skip health check paths to reduce noise)

    path = request.url.path

    if path not in {"/health", "/live", "/ready", "/metrics"}:

        # Normalize path for metrics (remove UUIDs to prevent cardinality explosion)

        normalized_path = re.sub(r"[a-f0-9\-]{36}", "{id}", path)

        

        # LOW CARDINALITY labels only!

        labels = {

            "method": request.method,

            "path": normalized_path[:50],  # Truncate long paths

            "status": str(response.status_code),

        }

        

        metrics.counter_inc(MetricNames.HTTP_REQUESTS_TOTAL, labels=labels)

        metrics.histogram_observe(MetricNames.HTTP_REQUEST_DURATION_MS, latency_ms, labels={"path": normalized_path[:50]})

    

    return response





@app.exception_handler(RequestValidationError)

async def validation_exception_handler(request: Request, exc: RequestValidationError):

    envelope = ErrorEnvelope(

        error=ErrorObj(

            code="VALIDATION_ERROR",

            message="Request body failed validation.",

            details={"errors": exc.errors()},

        )

    )

    return JSONResponse(status_code=422, content=envelope.model_dump())





@app.exception_handler(Exception)

async def global_exception_handler(request: Request, exc: Exception):

    # TODO: log exception - https://github.com/your-repo/issues/XXX

    envelope = ErrorEnvelope(

        error=ErrorObj(

            code="INTERNAL_ERROR",

            message="Unexpected server error.",

            details={},

        )

    )

    return JSONResponse(status_code=500, content=envelope.model_dump())





@app.get("/health")

async def health_check():

    return {"ok": True, "status": "healthy", "version": "0.1.0"}





@app.get("/version")

async def version():

    """

    Get comprehensive version info for ops and examiner demo.

    

    Returns all component versions including:

    - API version

    - Git SHA

    - Rules version (L4)

    - Glossary version (RAG)

    - Index version (RAG)

    - RAG manifest hash (for pinning)

    """

    import subprocess

    

    # Git SHA

    git_sha = "unknown"

    try:

        result = subprocess.run(

            ["git", "rev-parse", "HEAD"],

            capture_output=True,

            text=True,

            timeout=5,

        )

        if result.returncode == 0:

            git_sha = result.stdout.strip()[:12]

    except Exception:

        pass

    

    # RAG identity (if loaded)

    rag_identity = None

    rag_manifest_hash = None

    try:

        from rag.index import get_index_identity, get_manifest_hash

        rag_identity = get_index_identity()

        rag_manifest_hash = get_manifest_hash()

    except Exception:

        pass

    

    # Rules version (placeholder - could be loaded from validate module)

    rules_version = "v1.0"

    

    return {

        "ok": True,

        "data": {

            "api_version": "0.1.0",

            "git_sha": git_sha,

            "rules_version": rules_version,

            "glossary_version": rag_identity.get("glossary_version") if rag_identity else None,

            "index_version": rag_identity.get("index_version") if rag_identity else None,

            "rag_manifest_hash": rag_manifest_hash,

            "rag_identity": rag_identity,

        },

    }





@app.get("/debug/routes")

async def debug_routes():

    return {

        "routes": [

            {"path": route.path, "name": route.name, "methods": list(route.methods)}

            for route in app.routes

            if hasattr(route, "methods")

        ]

    }





# ---------- Routers ----------

app.include_router(sessions.router, prefix="/sessions", tags=["sessions"])

app.include_router(crew.router, prefix="/crew", tags=["crew"])

app.include_router(trace.router, prefix="/trace", tags=["trace"])

app.include_router(download.router, prefix="/download", tags=["download"])

app.include_router(dda.router, prefix="/dda", tags=["dda"])



# ⭐ RAG router

app.include_router(rag.router, prefix="/rag", tags=["rag"])



# ⭐ L4 Validate router

app.include_router(validate.router, prefix="/validate", tags=["validate"])



# ⭐ L6 Runs router (persistence)

app.include_router(runs.router, prefix="/runs", tags=["runs"])



# ⭐ L6 Step 6: Health & Metrics router

app.include_router(health.router, tags=["health"])



# ⭐ Phase 3 MAF Test Router

app.include_router(maf.router, prefix="/maf", tags=["maf"])



# ⭐ AF Smoke Router (isolated; does not affect /maf pipeline)

app.include_router(af.router, prefix="/af", tags=["af"])


# ⭐ Jira Integration Router (Phase 1 foundations)

app.include_router(jira_integration.router, prefix="/integrations/jira", tags=["jira"])



# ⭐ Stitch MCP Router (Phase 1: Backend Foundation)

app.include_router(stitch.router, prefix="/api/stitch", tags=["stitch"])

# ⭐ Vercel v0 Prototype Router (Phase 21)
app.include_router(v0.router, prefix="/api/v0", tags=["v0"])

# ⭐ Native Sandbox Prototype Router (Phase 28)
app.include_router(proxy.router)
