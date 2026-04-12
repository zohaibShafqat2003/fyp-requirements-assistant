# apps/api/routers/v0.py
import logging
import httpx
import uuid
import time
import os
import json
import re
from typing import Any, Optional, cast
from fastapi import APIRouter, HTTPException, Query, BackgroundTasks, Header, Response
from pydantic import BaseModel

# Persistence for development reloads
JOBS_FILE = "v0_jobs.json"

def _load_jobs() -> dict:
    if os.path.exists(JOBS_FILE):
        try:
            with open(JOBS_FILE, "r") as f:
                return json.load(f)
        except:
            return {}
    return {}

def _save_job(job_id: str, data: dict):
    jobs = _load_jobs()
    existing = jobs.get(job_id, {})
    jobs[job_id] = {**existing, **data}
    with open(JOBS_FILE, "w") as f:
        json.dump(jobs, f, indent=2)

def _get_job(job_id: str) -> Optional[dict]:
    return _load_jobs().get(job_id)

logger = logging.getLogger(__name__)

router = APIRouter()
V0_API_BASE = "https://api.v0.dev/v1"

# ─── Models ───────────────────────────────────────────────────────────────────

class V0GenerateRequest(BaseModel):
    system_brief: Optional[str] = None
    information_architecture: Optional[list[str]] = None
    user_stories: list[dict[str, Any]] = []
    screens: list[dict[str, Any]] = []           
    api_endpoints: list[dict[str, Any]] = []     
    data_models: list[dict[str, Any]] = []        
    design_tokens: dict[str, Any] = {}
    tech_stack: list[str] = ["React", "TypeScript", "Tailwind CSS", "Lucide Icons"]

class V0JobResponse(BaseModel):
    job_id: str
    status: str
    demo_url: Optional[str] = None
    chat_id: Optional[str] = None
    error: Optional[str] = None

# ─── Routes ───────────────────────────────────────────────────────────────────

@router.post("/generate", response_model=V0JobResponse)
async def generate_v0_prototype(
    req: V0GenerateRequest,
    background_tasks: BackgroundTasks,
    x_v0_api_key: str = Header(..., alias="X-V0-Api-Key")
):
    """Trigger a new v0 generation job."""
    job_id = str(uuid.uuid4())
    _save_job(job_id, {"status": "generating", "created_at": time.time()})
    
    background_tasks.add_task(_run_v0_generation, x_v0_api_key, job_id, req)
    
    return {
        "job_id": job_id,
        "status": "generating"
    }

@router.get("/status", response_model=V0JobResponse)
async def get_v0_status(job_id: str = Query(...)):
    """Poll for v0 generation status."""
    job_data = _get_job(job_id)
    if not job_data:
        raise HTTPException(status_code=404, detail="Job ID not found")
    
    return {
        "job_id": job_id,
        "status": job_data.get("status", "UNKNOWN"),
        "demo_url": job_data.get("demo_url"),
        "chat_id": job_data.get("chat_id"),
        "error": job_data.get("error")
    }

@router.get("/code")
async def get_v0_code(
    chat_id: str = Query(...),
    x_v0_api_key: str = Header(..., alias="X-V0-Api-Key")
):
    """
    Fetch raw code content for a v0 chat ID.
    Implements a multi-stage fallback: Chats -> Projects -> Scraping -> Hydration Blocks.
    """
    actual_id = _extract_cid(chat_id)
    headers = {
        "Authorization": f"Bearer {x_v0_api_key}",
        "Content-Type": "application/json"
    }
    
    async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
        # STAGE 0: Canonical ID Discovery & Scrape Recovery
        resolved_id = actual_id
        html_content = ""
        
        try:
            logger.info(f"[v0 Code] STAGE 0: Discovering Canonical ID for: {actual_id}")
            # Try the landing page to find the real UUID
            sres = await client.get(f"https://v0.app/chat/{actual_id}", headers={"User-Agent": "Mozilla/5.0 ..."})
            if sres.status_code == 200:
                html_content = sres.text
                # Try to find UUID in HTML JSON hydration
                id_match = re.search(r'"chatId":"([a-f0-9-]{36})"', html_content)
                if id_match:
                    resolved_id = id_match.group(1)
                    logger.info(f"[v0 Code] Discovered Canonical UUID: {resolved_id}")
                else:
                    pid_match = re.search(r'"projectId":"([a-f0-9-]{36})"', html_content)
                    if pid_match:
                         resolved_id = pid_match.group(1)
                         logger.info(f"[v0 Code] Discovered Canonical Project UUID: {resolved_id}")
        except Exception as e:
            logger.error(f"[v0 Code] STAGE 0 Error: {str(e)}")

        # STAGE 1: Fetch via Official API (using resolved UUID if possible)
        try:
            logger.info(f"[v0 Code] STAGE 1: Attempting API fetch for: {resolved_id}")
            res = await client.get(f"{V0_API_BASE}/chats/{resolved_id}", headers=headers)
            if res.status_code == 200:
                chat_data = res.json()
                messages = chat_data.get("messages", [])
                for msg in reversed(messages):
                    content = msg.get("content", "")
                    # Look for code in both raw and escaped formats
                    match = re.search(r"```[tj]sx\n(.*?)\n```", content, re.DOTALL)
                    if not match: match = re.search(r"```[tj]sx\\n(.*?)\\n```", content, re.DOTALL)
                    
                    if match: 
                        code = match.group(1).replace("\\n", "\n").replace('\\"', '"')
                        logger.info(f"[v0 Code] Found code in Chat API for {resolved_id}")
                        return {"chat_id": resolved_id, "code": code, "language": "tsx"}
            else:
                logger.warn(f"[v0 Code] Chat API failed ({res.status_code}): {res.text[:100]}")
        except Exception as e:
             logger.error(f"[v0 Code] STAGE 1 Error: {str(e)}")

        # STAGE 2: Direct Scrape Recovery (If API failed or we have a slug)
        if html_content:
            logger.info(f"[v0 Code] STAGE 2: Harvesting from Scratch...")
            # Pattern A: Escaped JSON code block
            match_json = re.search(r'```[tj]sx\\\\n(.*?)\\\\n```', html_content, re.DOTALL)
            if not match_json: match_json = re.search(r'```[tj]sx\\n(.*?)\\n```', html_content, re.DOTALL)
            
            if match_json:
                code = match_json.group(1).replace("\\\\n", "\n").replace("\\n", "\n").replace('\\"', '"')
                logger.info(f"[v0 Code] Success via Deep Scrape for {actual_id}")
                return {"chat_id": resolved_id, "code": code, "language": "tsx"}

            # Pattern B: Raw Component Fragments
            match_raw = re.search(r'("content":\s*")?(import React.*?export default .*?)("|\n|\\n)', html_content, re.DOTALL)
            if match_raw:
                code = match_raw.group(2).replace("\\n", "\n").replace('\\"', '"')
                logger.info(f"[v0 Code] Success via Raw Component Scrape for {actual_id}")
                return {"chat_id": resolved_id, "code": code, "language": "tsx"}

        raise HTTPException(status_code=404, detail=f"Source code not found for ID: {resolved_id}. Ensure generation is complete.")

def _extract_cid(cid: str) -> str:
    """Helper to extract chat ID from full URL or return ID directly."""
    if "v0.dev/chat/" in cid: return cid.split("v0.dev/chat/")[1].split("?")[0]
    if "v0.app/t/" in cid: return cid.split("v0.app/t/")[1].split("?")[0]
    if "v0.app/chat/" in cid: return cid.split("v0.app/chat/")[1].split("?")[0]
    return cid

@router.get("/proxy-view/{chat_id:path}")
async def proxy_v0_view(chat_id: str):
    """
    [DEPRECATED] Internal proxy to bypass Vercel headers. 
    Favor the 'Seamless Sidecar' (window.open) approach in the frontend for 100% stability.
    """
    actual_id = _extract_cid(chat_id)
    urls = [
        f"https://v0.app/chat/{actual_id}",
        f"https://v0.dev/chat/{actual_id}"
    ]
    
    async with httpx.AsyncClient(follow_redirects=True, timeout=20.0) as client:
        last_error = None
        for url in urls:
            try:
                resp = await client.get(url, headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
                })
                if resp.status_code == 200:
                    html = resp.text
                    
                    # Hardened Stripping Logic
                    html = re.sub(r'<meta[^>]*http-equiv=["\']Content-Security-Policy["\'][^>]*>', '', html, flags=re.I)
                    html = html.replace('window.top', 'window.self').replace('parent.location', 'self.location')
                    
                    base_url = "https://v0.app/" if "v0.app" in url else "https://v0.dev/"
                    base_tag = f'<base href="{base_url}chat/{actual_id}">'
                    html = html.replace('<head>', f'<head>{base_tag}')
                    
                    return Response(
                        content=html,
                        media_type="text/html",
                        headers={
                            "X-Frame-Options": "ALLOWALL",
                            "Content-Security-Policy": "frame-ancestors *",
                            "Cache-Control": "no-cache"
                        }
                    )
            except Exception as e:
                last_error = str(e)
                continue
                
        raise HTTPException(status_code=404, detail=f"Could not fetch v0 chat ID: {actual_id}. (Last err: {last_error})")

# ─── Workers & Helpers ────────────────────────────────────────────────────────

async def _run_v0_generation(api_key: str, job_id: str, req: V0GenerateRequest):
    """Background task to call v0 API and update job state."""
    try:
        prompt = _build_v0_prompt(req)
        
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{V0_API_BASE}/chats",
                headers=headers,
                json={"prompt": prompt}
            )
            response.raise_for_status()
            res_data = response.json()
            
            chat_id = res_data.get("id")
            demo_url = res_data.get("demo")
            
            if chat_id:
                logger.info(f"[V0 Worker] Job {job_id} complete! ChatID: {chat_id}")
                _save_job(job_id, {
                    "status": "complete",
                    "chat_id": chat_id,
                    "demo_url": demo_url,
                    "completed_at": time.time()
                })
            else:
                raise ValueError("No chat ID returned from v0 API")
                
    except Exception as e:
        logger.error(f"[V0 Worker] Job {job_id} failed: {str(e)}")
        _save_job(job_id, {
            "status": "error",
            "error": str(e),
            "failed_at": time.time()
        })

def _build_v0_prompt(req: V0GenerateRequest) -> str:
    """Transform full SRS requirements into a highly detailed, functional v0 prompt."""
    prompt: str = "Initialize a high-fidelity, functional React web application prototype based on these detailed requirements:\n\n"
    
    # 1. System Brief
    if req.system_brief:
        prompt += f"### 1. SYSTEM CONTEXT\n{req.system_brief}\n\n"
    
    # 2. Navigation & Sitemap
    if req.information_architecture:
        prompt += "### 2. ARCHITECTURE & NAVIGATION\n"
        ia_list = req.information_architecture if isinstance(req.information_architecture, list) else []
        for item in ia_list:
            prompt += f"- {item}\n"
        prompt += "\n"
    
    # 3. Screen Specifications (DEEP CONTEXT)
    if req.screens and isinstance(req.screens, list):
        prompt += "### 3. SCREEN SPECIFICATIONS & UI LOGIC\n"
        screens_list = cast(list[dict[str, Any]], req.screens[:20])
        for screen in screens_list:
            if not isinstance(screen, dict): continue
            name = screen.get("name", "Unnamed Screen")
            prompt += f"#### {name}\n"
            prompt += f"- **Purpose:** {screen.get('purpose', 'N/A')}\n"
            
            components = screen.get("components", [])
            if isinstance(components, list) and components:
                prompt += f"- **Key Components:** {', '.join(str(c) for c in components)}\n"
            
            ui_ac = screen.get("ui_acceptance_criteria", [])
            if isinstance(ui_ac, list) and ui_ac:
                prompt += "- **UI Requirements:**\n"
                for ac in cast(list[Any], ui_ac[:5]):
                    prompt += f"  * {ac}\n"
            prompt += "\n"

    # 4. Data Models (For Realistic Mocking)
    if req.data_models and isinstance(req.data_models, list):
        prompt += "### 4. DATA ARCHITECTURE (Use for Mocks)\n"
        models_list = cast(list[dict[str, Any]], req.data_models[:10])
        for model in models_list:
            if not isinstance(model, dict): continue
            name = model.get("name", "Model")
            fields = model.get("fields", [])
            if isinstance(fields, list):
                field_items = cast(list[dict[str, Any]], fields[:10])
                field_str = ", ".join([f"{f.get('name')}({f.get('type')})" for f in field_items if isinstance(f, dict)])
                prompt += f"- **{name}:** [{field_str}]\n"
        prompt += "\n"

    # 5. API Endpoints (For Functional Contracts)
    if req.api_endpoints and isinstance(req.api_endpoints, list):
        prompt += "### 5. API CONTRACTS (Implement Mock Fetch)\n"
        ep_list = cast(list[dict[str, Any]], req.api_endpoints[:10])
        for ep in ep_list:
            if not isinstance(ep, dict): continue
            prompt += f"- {ep.get('method')} {ep.get('path')}: {ep.get('purpose')}\n"
        prompt += "\n"

    # 6. User Stories (Functional Depth)
    if req.user_stories:
        prompt += "### 6. CORE USER JOURNEYS\n"
        stories = cast(list[dict[str, Any]], req.user_stories if isinstance(req.user_stories, list) else [])
        for i, story in enumerate(stories[:10]):
            prompt += f"{i+1}. {story.get('title', 'Feature')}: {story.get('story', '')}\n"
            ac = story.get('ac', [])
            if ac:
                ac_list = ac if isinstance(ac, list) else [str(ac)]
                prompt += f"   - AC: {', '.join(cast(list[str], ac_list[:3]))}\n"
        prompt += "\n"

    # 7. Visual Identity
    if req.design_tokens:
        prompt += "### 7. VISUAL IDENTITY\n"
        colors = req.design_tokens.get("colors", [])
        if colors:
            prompt += f"- Primary Palette: {', '.join(str(c) for c in (cast(list[Any], colors) if isinstance(colors, list) else []))}\n"
        
        fonts = req.design_tokens.get("typography", [])
        if fonts:
            prompt += f"- Typography: {', '.join(str(f) for f in (cast(list[Any], fonts) if isinstance(fonts, list) else []))}\n"
        prompt += "\n"

    # 8. Technical Directives
    prompt += "### 8. TECHNICAL IMPLEMENTATION DIRECTIVES\n"
    prompt += "- **Framework:** Next.js 14 (App Router), React 18, Tailwind CSS\n"
    prompt += "- **UI Library:** Shadcn/UI (Radix), Lucide Icons\n"
    prompt += "- **Mocking Strategy:** Implement dummy API handlers using `useEffect` or `react-query` with local state. Use the Data Models provided above to populate all tables and lists with rich, realistic data.\n"
    prompt += "- **Navigation:** Ensure the sidebar/header navigation is fully functional and routes between the screens described in Section 3.\n"
    prompt += "- **Form Logic:** Implement real state handling for all forms, including validation and success/error feedback.\n"
    
    return prompt
