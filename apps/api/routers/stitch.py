# apps/api/routers/stitch.py
"""
Stitch MCP Client Router — Phase 1 Backend Foundation
Routes:
  POST /api/stitch/generate-screen  → triggers generation, returns screen resource name
  GET  /api/stitch/screen-status    → polls Stitch for status + screenshot URL
"""

import os
import logging
import httpx
from typing import Any
import asyncio

from fastapi import APIRouter, HTTPException, Query, BackgroundTasks, Depends, Header
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

logger = logging.getLogger(__name__)

router = APIRouter()

# ── Config ─────────────────────────────────────────────────────────────────────

STITCH_MCP_URL = "https://stitch.googleapis.com/mcp"
STITCH_PROJECT_TITLE = "FYP-Blueprint"
STITCH_MAX_CONCURRENT = int(os.getenv("STITCH_MAX_CONCURRENT", "12"))
_STITCH_SEMAPHORE = asyncio.Semaphore(STITCH_MAX_CONCURRENT)


def _get_api_key() -> str:
    key = os.getenv("STITCH_API_KEY", "")
    if not key:
        raise HTTPException(
            status_code=503,
            detail="STITCH_API_KEY is not configured. Add it to apps/api/.env."
        )
    return key


def _headers(api_key: str) -> dict:
    return {
        "X-Goog-Api-Key": api_key,
        "Content-Type": "application/json",
    }


# ── Pydantic Models ─────────────────────────────────────────────────────────────

class DesignTokensInput(BaseModel):
    colors: list[str] = []
    typography: list[str] = []
    spacing: list[str] = []


class GlobalContext(BaseModel):
    model_config = {"extra": "ignore"}
    app_name: str = ""
    domain: str = ""
    layout: str = "left-sidebar"
    nav_items: list[str] = []
    active_nav: str = ""
    header_left: str = "App Logo + Project Name"
    header_right: str = "Search + Notification Bell + User Avatar"
    primary_color: str = "#0ea5e9"
    surface_color: str = "#1e293b"
    font_family: str = "Inter"


class LinkedStory(BaseModel):
    """
    Represents a User Story linked to the screen via derived_from_story_ids.
    Maps directly to the Story type in blueprint.ts.
    """
    id: str
    persona: str = ""
    title: str | None = None
    story: str = ""          # full "As a... I want... So that..." text
    objective: str = ""
    flow: list[str] = []     # step-by-step user flow
    ac: list[str] = []       # acceptance criteria
    preconditions: list[str] = []
    postconditions: list[str] = []


class GenerateScreenRequest(BaseModel):
    model_config = {"extra": "ignore"}  # silently drop unknown fields
    run_id: str | None = None
    # ── Core screen spec fields (from ScreenSpec in blueprint.ts) ──
    screen_name: str
    purpose: str
    components: list[str] = []
    domain: str = "general"
    permissions_required: list[str] = []
    ui_acceptance_criteria: list[str] = []
    states: dict[str, Any] = {}          # relaxed: values may be str, list, or object
    journey: str | None = None
    
    # ── Consistency & Context ──
    project_name: str | None = None
    reference_image_url: str | None = None
    theme: str = "dark"

    # ── Global App Shell (derived from Blueprint IA) ──
    global_context: GlobalContext | None = None

    # ── Design system (from design_tokens in UIUXPack) ──
    design_tokens: DesignTokensInput = DesignTokensInput()

    # ── User story context (resolved from derived_from_story_ids) ──
    linked_stories: list[LinkedStory] = []


class GenerateScreenResponse(BaseModel):
    screen_resource_name: str   # e.g. "projects/xxx/screens/yyy"
    project_id: str
    screen_id: str
    status: str                 # IN_PROGRESS initially


class ScreenStatusResponse(BaseModel):
    screen_resource_name: str
    status: str                 # IN_PROGRESS | COMPLETE | FAILED
    screenshot_url: str | None = None
    html_url: str | None = None
    status_message: str | None = None


# ── MCP Tool Helpers ────────────────────────────────────────────────────────────

async def _call_tool(api_key: str, tool_name: str, arguments: dict, timeout: float = 300.0) -> dict:
    """
    Calls a Stitch MCP tool via the HTTP MCP protocol.
    Stitch MCP uses JSON-RPC 2.0 over HTTP POST.
    It returns MCP wrapper objects like `{"content": [{"text": "..."}], "structuredContent": {...}}`.
    This wrapper automatically extracts the raw payload.
    """
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {
            "name": tool_name,
            "arguments": arguments
        }
    }
    async with httpx.AsyncClient(timeout=timeout) as client:
        try:
            response = await client.post(
                STITCH_MCP_URL,
                headers=_headers(api_key),
                json=payload
            )
            response.raise_for_status()
            data = response.json()
            if "error" in data:
                raise HTTPException(status_code=502, detail=f"Stitch MCP error: {data['error']}")
            
            # The result is nested inside MCP's standard wrapper
            result_node = data.get("result", {})
            
            # Try structuredContent first (Google MCP typically provides this)
            if "structuredContent" in result_node:
                return result_node["structuredContent"]
                
            # Fallback to parsing content[0].text
            content_list = result_node.get("content", [])
            for item in content_list:
                if item.get("type") == "text":
                    try:
                        import json
                        return json.loads(item["text"])
                    except Exception as e:
                        logger.error(f"[Stitch] Failed to parse content text: {e}")
                        logger.error(f"[Stitch Debug] Raw text was: {item['text'][:1000]}")
            
            return result_node
            
        except httpx.HTTPStatusError as e:
            logger.error(f"[Stitch] HTTP error calling {tool_name}: {e}")
            raise HTTPException(status_code=502, detail=f"Stitch API error: {str(e)}")
        except httpx.RequestError as e:
            logger.error(f"[Stitch] Connection error calling {tool_name}: {e}")
            raise HTTPException(status_code=504, detail=f"Stitch connection error: {str(e)}")
        
        # Fallback return to satisfy static typing (unreachable gracefully)
        return {}


async def _resolve_project(api_key: str) -> str:
    """
    Returns the projectId for the FYP-Blueprint project,
    creating it if it doesn't exist.
    """
    result = await _call_tool(api_key, "list_projects", {})
    
    # Safely unwrap if it is nested
    if "structuredContent" in result:
        result = result["structuredContent"]
    projects = result.get("projects", [])

    for project in projects:
        if project.get("title") == STITCH_PROJECT_TITLE:
            name: str = project["name"]            # "projects/XXXXX"
            return name.split("/")[-1]             # return just the ID

    # Not found — create it
    logger.info(f"[Stitch] Creating project '{STITCH_PROJECT_TITLE}'")
    create_result = await _call_tool(api_key, "create_project", {"title": STITCH_PROJECT_TITLE})
    
    if "structuredContent" in create_result:
        create_result = create_result["structuredContent"]
        
    name: str = create_result.get("name", "")
    if not name:
        raise HTTPException(status_code=502, detail=f"Stitch create_project did not return a project name. Got: {create_result}")
    return name.split("/")[-1]


def _slug(value: str, max_len: int = 40) -> str:
    raw = (value or "").strip().lower()
    if not raw:
        return "run"
    chars: list[str] = []
    for ch in raw:
        if ch.isalnum():
            chars.append(ch)
        else:
            chars.append("-")
    compact = "".join(chars)
    while "--" in compact:
        compact = compact.replace("--", "-")
    compact = compact.strip("-")
    return (compact[:max_len] or "run")


async def _create_isolated_project(api_key: str, req: GenerateScreenRequest, job_id: str) -> str:
    """
    Create a unique Stitch project per generation job to avoid cross-screen/project
    context bleed that can cause hallucinated domain layouts.
    """
    base_project = req.project_name or STITCH_PROJECT_TITLE
    title = f"{_slug(base_project, 24)}-{_slug(req.screen_name, 20)}-{job_id[:8]}"
    logger.info(f"[Stitch] Creating isolated project '{title}' for job {job_id}")

    create_result = await _call_tool(api_key, "create_project", {"title": title})
    if "structuredContent" in create_result:
        create_result = create_result["structuredContent"]

    name: str = create_result.get("name", "")
    if not name:
        raise HTTPException(status_code=502, detail=f"Stitch create_project did not return a project name. Got: {create_result}")
    return name.split("/")[-1]


_projects_by_run: dict[str, str] = {}
_projects_lock = asyncio.Lock()


async def _resolve_project_for_run(api_key: str, req: GenerateScreenRequest, job_id: str) -> str:
        """
        Ensures all screens in a pipeline run share one Stitch project, while
        different runs get different projects.
        """
        if not req.run_id:
            return await _create_isolated_project(api_key, req, job_id)

        run_key = req.run_id
        cached = _projects_by_run.get(run_key)
        if cached:
            return cached

        async with _projects_lock:
            cached = _projects_by_run.get(run_key)
            if cached:
                    return cached

            base_project = req.project_name or STITCH_PROJECT_TITLE
            title = f"{_slug(base_project, 24)}-run-{_slug(run_key, 20)}"
            logger.info(f"[Stitch] Creating run-scoped project '{title}' for run {run_key}")

            create_result = await _call_tool(api_key, "create_project", {"title": title})
            if "structuredContent" in create_result:
                    create_result = create_result["structuredContent"]

            name: str = create_result.get("name", "")
            if not name:
                    raise HTTPException(status_code=502, detail=f"Stitch create_project did not return a project name. Got: {create_result}")

            project_id = name.split("/")[-1]
            _projects_by_run[run_key] = project_id
            return project_id


def _build_prompt(req: GenerateScreenRequest) -> str:
    """
    Constructs a rich, fully spec-aware prompt from the screen's complete
    UI/UX artifact AND its linked user story context.
    Ensures visual consistency via reference anchors and deterministic navigation via Action IDs.
    """
    components_str = ", ".join(req.components) if req.components else "Standard layout"
    colors_str = ", ".join(req.design_tokens.colors) if req.design_tokens.colors else "Dark zinc, high-contrast"
    typography_str = ", ".join(req.design_tokens.typography) if req.design_tokens.typography else "Inter, sans-serif"
    access_str = ", ".join(req.permissions_required) if req.permissions_required else "Public"

    # ── Context (Project Name) ──────────────────────────────────
    project_prefix = f"For the Project '{req.project_name}':\n" if req.project_name else ""

    # ── Build user story sections ───────────────────────────────
    story_sections = ""
    if req.linked_stories:
        story_sections = "\n\nUSER STORY REQUIREMENTS:\n"
        for story in req.linked_stories:
            story_sections += f"\n[Story: {story.id}]"
            if story.title:
                story_sections += f" — {story.title}"
            if story.persona:
                story_sections += f"\n  Persona: {story.persona}"
            if story.story:
                story_sections += f"\n  Story: {story.story}"
            if story.objective:
                story_sections += f"\n  Objective: {story.objective}"
            if story.flow:
                story_sections += f"\n  User Flow:\n" + "\n".join(f"    {i+1}. {step}" for i, step in enumerate(story.flow))
            if story.ac:
                story_sections += f"\n  Acceptance Criteria:\n" + "\n".join(f"    ✓ {ac}" for ac in story.ac)
            if story.preconditions:
                story_sections += f"\n  Preconditions: {', '.join(story.preconditions)}"

    # ── Build UI acceptance criteria section ────────────────────
    ui_ac_section = ""
    if req.ui_acceptance_criteria:
        ui_ac_section = "\n\nUI ACCEPTANCE CRITERIA (must be visually satisfied):\n"
        ui_ac_section += "\n".join(f"  ✓ {ac}" for ac in req.ui_acceptance_criteria)

    # ── Build component states section ──────────────────────────
    states_section = ""
    if req.states:
        states_section = "\n\nCOMPONENT STATES TO DESIGN FOR:\n"
        states_section += "\n".join(f"  [{state}]: {desc}" for state, desc in req.states.items())

    # ── Global App Shell (Blueprint-Derived) ───────────────────
    shell_section = ""
    if req.global_context and req.global_context.nav_items:
        gc = req.global_context
        shell_section = f"""

COMPOSABILITY REQUIREMENT:
You are generating a strict INNER CONTENT panel that will be embedded inside an existing native React App Shell.
DO NOT generate a left sidebar. DO NOT generate a top navigation header. DO NOT generate an overarching App Shell. 
Start your layout directly with the main screen content (e.g., page title, breadcrumbs, content cards, grids).
The external React application will handle global navigation.
"""

    # ── Semantic color map ───────────────────────────────────────
    colors = req.design_tokens.colors
    gc = req.global_context
    
    # 🌟 STRICT COLOR ENFORCEMENT 🌟
    # If dark mode, background MUST be #0f172a and surface #1e293b. Do not let surface bleed into bg.
    color_bg       = "#0f172a" if req.theme == "dark" else "#f8fafc"
    color_surface  = gc.surface_color if gc and gc.surface_color else (colors[0] if len(colors) > 0 else "#1e293b")
    # If surface accidentally is identical to bg, distinguish them
    if color_surface == color_bg:
        color_surface = "#1e293b" if req.theme == "dark" else "#ffffff"

    color_accent   = gc.primary_color if gc and gc.primary_color else (colors[1] if len(colors) > 1 else "#0ea5e9")
    color_accent2  = "#38bdf8" if req.theme == "dark" else "#0284c7"
    color_text     = "#f8fafc" if req.theme == "dark" else "#0f172a"
    color_text_muted = "#94a3b8" if req.theme == "dark" else "#64748b"
    color_border   = "#334155" if req.theme == "dark" else "#e2e8f0"

    semantic_colors = f"""
MANDATORY COLOR SYSTEM:
- Page background: {color_bg}
- Surface/Cards: {color_surface}
- Primary Accent: {color_accent}
- Secondary Action: {color_accent2}
- Primary Text: {color_text}
- Muted Text: {color_text_muted}
- Borders/Dividers: {color_border}

CRITICAL REQUIREMENT:
You must strictly use these exact hex colors in your CSS variables. 
The absolute main body background MUST be a solid {color_bg} exactly. DO NOT use gradients for the main background.
The text must be {color_text}.
"""

    # ── Journey context ─────────────────────────────────────────
    journey_section = f"\nUSER JOURNEY: {req.journey}" if req.journey else ""

    return f"""{project_prefix}Generate a high-fidelity desktop UI mockup for the "{req.screen_name}" screen in a {req.domain} application.{shell_section}

SCREEN PURPOSE: {req.purpose}{journey_section}

UI COMPONENTS TO RENDER: {components_str}

DESIGN SYSTEM:
  Typography: {typography_str}
  Spacing: {", ".join(req.design_tokens.spacing) if req.design_tokens.spacing else "8px base grid"}
{semantic_colors}
ACCESS CONTROL: {access_str}{story_sections}{ui_ac_section}{states_section}

INTERACTION RULES:
  - Wrap all primary navigable elements (buttons, nav links) in a descriptive 'data-action-id' attribute.
    - The 'data-action-id' should follow the screen ID or action name (e.g., data-action-id="invoice_approval").
  - Do NOT use generic links; everything must be traceable via Action IDs.

VISUAL STYLE REQUIREMENTS:
  - Professional, data-dense {req.domain} application interface
  - Theme: {req.theme.upper()} MODE (Ensure background and text contrast strictly follow this)
  - Minimal clutter, high-quality layout
  - Strong visual hierarchy — primary actions prominent
  - All listed UI components must appear in the layout
  - Respect the acceptance criteria as hard layout constraints
  - Premium, modern SaaS aesthetic

Generate a complete, pixel-realistic desktop screen that a developer could implement directly."""


import uuid
from typing import Any

# In-memory job state for Background Generation
_jobs: dict[str, Any] = {}


async def _run_stitch_generation(api_key: str, job_id: str, req: GenerateScreenRequest):
    """Background worker to call Stitch MCP with Auto-Retry logic."""
    import time
    worker_start = time.time()
    logger.info(f"[Stitch Worker] Job {job_id} ({req.screen_name}) starting at {time.strftime('%H:%M:%S')}")
    
    max_attempts = 2
    for attempt in range(1, max_attempts + 1):
        try:
            if attempt > 1:
                wait_time = (attempt - 1) * 5
                logger.info(f"[Stitch Worker] Job {job_id} retrying (Attempt {attempt}/{max_attempts}) in {wait_time}s...")
                _jobs[job_id]["status"] = "RETRYING"
                _jobs[job_id]["status_message"] = f"Attempt {attempt}/{max_attempts}..."
                await asyncio.sleep(wait_time)

            async with _STITCH_SEMAPHORE:
                project_id = await _resolve_project_for_run(api_key, req, job_id)
                prompt = _build_prompt(req)

                # Prepare call arguments
                call_args = {
                    "projectId": project_id,
                    "prompt": prompt,
                    "deviceType": "DESKTOP"
                }

                # This call may block for several minutes for complex screens.
                result = await _call_tool(api_key, "generate_screen_from_text", call_args, timeout=360.0)
            
            # Extract results
            found_url = None
            html_url = None
            for item in result.get("outputComponents", []):
                if "design" in item:
                    screens = item["design"].get("screens", [])
                    if screens:
                        found_url = screens[0].get("screenshot", {}).get("downloadUrl")
                        html_url = screens[0].get("htmlCode", {}).get("downloadUrl")
                        break
                        
            if found_url:
                logger.info(f"[Stitch Worker] Job {job_id} complete on attempt {attempt}!")
                import urllib.parse
                encoded_url = urllib.parse.quote_plus(found_url)
                backend_public_url = os.getenv("BACKEND_PUBLIC_URL", "").strip().rstrip("/")
                proxy_path = f"/api/stitch/proxy-image?url={encoded_url}"

                proxied_url = (
                    f"{backend_public_url}{proxy_path}"
                    if backend_public_url
                    else proxy_path
                )
                _jobs[job_id] = {
                    "status": "COMPLETE",
                    "screenshot_url": proxied_url,
                    "html_url": html_url,
                    "job_id": job_id
                }
                return # SUCCESS
            else:
                raise Exception("Generation completed but returned no screen data.")

        except Exception as e:
            logger.error(f"[Stitch Worker] Job {job_id} failed on attempt {attempt}: {type(e).__name__}: {str(e)}")
            _jobs[job_id]["status_message"] = f"Attempt {attempt}/{max_attempts} failed: {type(e).__name__}: {str(e)}"
            if attempt == max_attempts:
                _jobs[job_id] = {
                    "status": "FAILED",
                    "status_message": f"Final attempt failed: {type(e).__name__}: {str(e)}"
                }
            # Otherwise, loop continues to next attempt
            pass
            
def _get_api_key() -> str:
    """Reads the Stitch API key from server environment variables."""
    key = os.getenv("STITCH_API_KEY", "")
    if not key:
        raise HTTPException(
            status_code=503,
            detail="STITCH_API_KEY is not configured. Add it to apps/api/.env."
        )
    return key


# ── Routes ────────────────────────────────────────────────────────────────────────

@router.post("/generate-screen")
async def generate_screen(
    req: GenerateScreenRequest, 
    background_tasks: BackgroundTasks,
    api_key: str = Depends(_get_api_key)
):

    """
    Phase 2 Endpoint: Triggers async Stitch generation using a FastAPI BackgroundTask.
    Returns immediately with a local `job_id`.
    Poll /screen-status?job_id=... for the final result.
    """
    import time
    start_time = time.time()
    job_id = str(uuid.uuid4())
    _jobs[job_id] = {
        "status": "IN_PROGRESS",
        "screenshot_url": None,
        "html_url": None
    }
    
    logger.info(f"[Stitch API] Received request for {req.screen_name} at {time.strftime('%H:%M:%S')}. JobID: {job_id}")
    background_tasks.add_task(_run_stitch_generation, api_key, job_id, req)
    
    return {"job_id": job_id, "status": "IN_PROGRESS", "received_at": start_time}


@router.get("/screen-status")
async def screen_status(job_id: str = Query(..., description="The local job ID UUID")):
    """
    Phase 2 Endpoint: Polls the local in-memory registry for the generation status.
    When status=COMPLETE, returns screenshot_url.
    """
    if job_id not in _jobs:
        raise HTTPException(
            status_code=404,
            detail=f"Job {job_id} not found."
        )

    state = _jobs[job_id]
    logger.info(f"[Stitch] Polled local job {job_id}: status={state['status']}")

    return {
        "job_id": job_id,
        "status": state["status"],
        "screenshot_url": state.get("screenshot_url"),
        "html_url": state.get("html_url"),
        "status_message": state.get("status_message")
    }


import urllib.parse

@router.get("/proxy-image")
async def proxy_image(url: str = Query(..., description="Image URL to proxy")):
    """
    Downloads a Google-hosted image server-side and streams it back to the browser.
    This bypasses CORS / auth restrictions on lh3.googleusercontent.com URLs.
    """
    api_key = _get_api_key()
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(url, headers={"X-Goog-Api-Key": api_key}, follow_redirects=True)
            response.raise_for_status()
            content_type = response.headers.get("content-type", "image/png")
            return StreamingResponse(
                iter([response.content]),
                media_type=content_type,
                headers={"Cache-Control": "public, max-age=3600"}
            )
    except Exception as e:
        logger.error(f"[Stitch Proxy] Failed to proxy image: {e}")
        raise HTTPException(status_code=502, detail=f"Image proxy error: {str(e)}")


import zipfile
import io
from fastapi.responses import HTMLResponse

@router.get("/proxy-html")
async def proxy_html(url: str = Query(..., description="HTML Zip URL to proxy")):
    """
    Downloads the HTML payload from Google, determines if it's a ZIP or raw HTML,
    and returns its content directly to an iframe.
    """
    api_key = _get_api_key()
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(url, headers={"X-Goog-Api-Key": api_key}, follow_redirects=True)
            response.raise_for_status()
            
            content_type = response.headers.get("content-type", "").lower()

            # Some endpoints return pure HTML directly now
            if "text/html" in content_type:
                return HTMLResponse(content=response.text, status_code=200)

            # Fallback for zipped payloads
            with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
                html_filename = next((f for f in archive.namelist() if f.endswith(".html")), None)
                if not html_filename:
                    raise Exception("No HTML file found in ZIP")
                html_content = archive.read(html_filename).decode("utf-8")
                
            return HTMLResponse(content=html_content, status_code=200)
    except Exception as e:
        logger.error(f"[Stitch Proxy] Failed to proxy HTML: {e}")
        return HTMLResponse(content=f"<html><body><h2>Error loading prototype HTML: {str(e)}</h2></body></html>", status_code=502)
