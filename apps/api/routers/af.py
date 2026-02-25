from __future__ import annotations

from fastapi import APIRouter

from af.config import get_af_settings
from af.runtime import extract_usage, get_agent, run_agent


router = APIRouter()


@router.get("/smoke")
async def af_smoke(
    session_id: str | None = None,
    run_id: str | None = None,
):
    """Phase A smoke test for AF boundary.

    This endpoint must remain isolated from /maf/* pipeline behavior.
    """

    settings = get_af_settings()

    # Read version from manifest helper location (no import cycles):
    # `orchestrator.bundle_manifest` uses importlib.metadata and falls back to
    # core dist. We repeat the same logic here to keep response simple.
    import importlib.metadata as md

    def _dist_info(dist: str) -> dict:
        info: dict = {"dist": dist, "version": "unknown", "build": {}}
        try:
            info["version"] = str(md.version(dist))
        except Exception:
            return info

        # Best-effort extra build/provenance fields.
        try:
            meta = md.metadata(dist)
            for k in ("Name", "Version", "Summary", "Author", "Author-email", "Home-page"):
                v = meta.get(k)
                if v:
                    info["build"][k] = v
        except Exception:
            pass
        return info

    dist_agent = _dist_info("agent-framework")
    dist_core = _dist_info("agent-framework-core")

    module_build: dict = {}
    try:
        import agent_framework as af_mod

        for attr in ("__version__", "__commit__", "__build__", "__git_sha__"):
            v = getattr(af_mod, attr, None)
            if v:
                module_build[attr] = str(v)
    except Exception:
        module_build = {}

    # Phase A: allow disabling AF at deployment time.
    # If disabled, we still return versions to reduce confusion.
    if not settings.AF_ENABLED:
        response = {
            "ok": True,
            "enabled": False,
            "agent_framework_version": dist_agent.get("version")
            if dist_agent.get("version") not in (None, "", "unknown")
            else dist_core.get("version"),
            "agent_framework_build": {
                "agent-framework": dist_agent,
                "agent-framework-core": dist_core,
                "module": module_build,
            },
            "agent_response": "disabled",
            "tools_registered": [],
            "middleware_registered": [],
            "usage": {},
        }
        return response

    agent = get_agent("hello", tools=[], middleware=[], model_config={})
    result = await run_agent(
        agent,
        messages=[
            {"role": "system", "content": "Reply with 'agent ok'."},
            {"role": "user", "content": "ping"},
        ],
        context_items=[],
    )

    response = {
        "ok": True,
        "enabled": True,
        "agent_framework_version": dist_agent.get("version")
        if dist_agent.get("version") not in (None, "", "unknown")
        else dist_core.get("version"),
        "agent_framework_build": {
            "agent-framework": dist_agent,
            "agent-framework-core": dist_core,
            "module": module_build,
        },
        "agent_response": result.text,
        "tools_registered": [],
        "middleware_registered": [],
        "usage": extract_usage(result),
    }

    # Optional: emit a TraceEvent (DB + JSONL + SSE) only if the caller
    # provides identifiers. This keeps smoke isolated by default.
    if session_id and run_id:
        try:
            from db.session import SessionLocal
            from orchestrator.trace import emit_trace

            db = SessionLocal()
            try:
                await emit_trace(
                    db=db,
                    session_id=session_id,
                    run_id=run_id,
                    agent="af",
                    type="af_smoke",
                    data={
                        "enabled": True,
                        "agent_framework_version": response.get("agent_framework_version"),
                    },
                )
            finally:
                db.close()
        except Exception:
            # Never fail the smoke endpoint due to tracing.
            pass

    return response
