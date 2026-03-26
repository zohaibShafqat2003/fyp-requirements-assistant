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

from fastapi import APIRouter, HTTPException, Query, BackgroundTasks
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

logger = logging.getLogger(__name__)

router = APIRouter()

# ── Config ─────────────────────────────────────────────────────────────────────

STITCH_MCP_URL = "https://stitch.googleapis.com/mcp"
STITCH_PROJECT_TITLE = "FYP-Blueprint"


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
    # ── Core screen spec fields (from ScreenSpec in blueprint.ts) ──
    screen_name: str
    purpose: str
    components: list[str] = []
    domain: str = "general"
    permissions_required: list[str] = []
    ui_acceptance_criteria: list[str] = []   # screen-level UI ACs from UIUXPack
    states: dict[str, str] = {}              # e.g. { "loading": "Show spinner" }
    journey: str | None = None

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


def _build_prompt(req: GenerateScreenRequest) -> str:
    """
    Constructs a rich, fully spec-aware prompt from the screen's complete
    UI/UX artifact AND its linked user story context.
    """
    components_str = ", ".join(req.components) if req.components else "Standard layout"
    colors_str = ", ".join(req.design_tokens.colors) if req.design_tokens.colors else "Dark zinc, high-contrast"
    typography_str = ", ".join(req.design_tokens.typography) if req.design_tokens.typography else "Inter, sans-serif"
    access_str = ", ".join(req.permissions_required) if req.permissions_required else "Public"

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

    # ── Journey context ─────────────────────────────────────────
    journey_section = f"\nUSER JOURNEY: {req.journey}" if req.journey else ""

    return f"""Generate a high-fidelity desktop UI mockup for the "{req.screen_name}" screen in a {req.domain} application.

SCREEN PURPOSE: {req.purpose}{journey_section}

UI COMPONENTS TO RENDER: {components_str}

DESIGN SYSTEM:
  Colors: {colors_str}
  Typography: {typography_str}
  Spacing: {", ".join(req.design_tokens.spacing) if req.design_tokens.spacing else "8px base grid"}

ACCESS CONTROL: {access_str}{story_sections}{ui_ac_section}{states_section}

VISUAL STYLE REQUIREMENTS:
  - Professional, data-dense {req.domain} application interface
  - Dark-themed, high contrast, minimal clutter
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
    """
    Background worker that runs the 5-minute blocking Stitch generation call.
    """
    try:
        project_id = await _resolve_project(api_key)
        prompt = _build_prompt(req)
        
        logger.info(f"[Stitch Worker] Job {job_id} starting generation for {req.screen_name}")
        logger.info(f"[Stitch Prompt]\n{'='*60}\n{prompt}\n{'='*60}")
        
        # This call blocks for up to 5 minutes!
        result = await _call_tool(api_key, "generate_screen_from_text", {
            "projectId": project_id,
            "prompt": prompt,
            "deviceType": "DESKTOP"
        }, timeout=400.0)
        
        # Extract screenshot from outputComponents -> design -> screens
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
            logger.info(f"[Stitch Worker] Job {job_id} complete!")
            import urllib.parse
            # Store a proxied URL so the browser can load the image without CORS issues
            encoded_url = urllib.parse.quote_plus(found_url)
            proxied_url = f"http://localhost:8000/api/stitch/proxy-image?url={encoded_url}"
            _jobs[job_id] = {
                "status": "COMPLETE",
                "screenshot_url": proxied_url,
                "html_url": html_url
            }
        else:
            logger.error(f"[Stitch Worker] Job {job_id} returned no screen data.")
            _jobs[job_id] = {
                "status": "FAILED",
                "status_message": "Generation completed but returned no screenshot."
            }
            
    except Exception as e:
        logger.error(f"[Stitch Worker] Job {job_id} failed: {e}")
        _jobs[job_id] = {
            "status": "FAILED",
            "status_message": str(e)
        }


# ── Routes ──────────────────────────────────────────────────────────────────────

@router.post("/generate-screen")
async def generate_screen(req: GenerateScreenRequest, background_tasks: BackgroundTasks):
    """
    Phase 2 Endpoint: Triggers async Stitch generation using a FastAPI BackgroundTask.
    Returns immediately with a local `job_id`.
    Poll /screen-status?job_id=... for the final result.
    """
    api_key = _get_api_key()

    job_id = str(uuid.uuid4())
    _jobs[job_id] = {
        "status": "IN_PROGRESS",
        "screenshot_url": None,
        "html_url": None
    }

    logger.info(f"[Stitch] Dispatched background generation job: {job_id}")
    background_tasks.add_task(_run_stitch_generation, api_key, job_id, req)

    return {
        "job_id": job_id,
        "status": "IN_PROGRESS"
    }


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
