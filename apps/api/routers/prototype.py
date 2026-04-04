# apps/api/routers/prototype.py
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel
import os
import time
import httpx
import logging
from typing import List, Optional, Any, cast

router = APIRouter(prefix="/api/prototype", tags=["prototype"])
logger = logging.getLogger(__name__)

# --- Models ---
class PrototypeGenerateRequest(BaseModel):
    run_id: str
    system_brief: Optional[str] = None
    information_architecture: Optional[List[str]] = None
    screens: Optional[List[Any]] = None
    data_models: Optional[List[Any]] = None
    api_endpoints: Optional[List[Any]] = None
    user_stories: Optional[List[Any]] = None
    design_tokens: Optional[dict] = None

class PrototypeStatus(BaseModel):
    status: str
    code: Optional[str] = None
    error: Optional[str] = None

# --- In-Memory State (Simple for MVP) ---
_jobs = {}

# --- Gemini Config ---
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL_ID", "gemini-1.5-flash")

# --- Routes ---

@router.post("/generate")
async def generate_prototype(req: PrototypeGenerateRequest, background_tasks: BackgroundTasks):
    job_id = f"proto_{int(time.time())}"
    _jobs[job_id] = {"status": "generating", "created_at": time.time()}
    
    background_tasks.add_task(_run_native_generation, job_id, req)
    
    return {"job_id": job_id}

@router.get("/status/{job_id}")
async def get_status(job_id: str):
    if job_id not in _jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    return _jobs[job_id]

# --- Core Logic ---

async def _run_native_generation(job_id: str, req: PrototypeGenerateRequest):
    try:
        if not GEMINI_API_KEY:
            raise ValueError("GEMINI_API_KEY not configured in .env")

        prompt = _build_sandbox_prompt(req)
        
        # Call Gemini API
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent?key={GEMINI_API_KEY}"
        
        headers = {"Content-Type": "application/json"}
        payload = {
            "contents": [{
                "parts": [{"text": prompt}]
            }],
            "generationConfig": {
                "temperature": 0.2,
                "topP": 0.8,
                "topK": 40
            }
        }

        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
            
            # Extract text
            if 'candidates' not in data or not data['candidates']:
                logger.error(f"[Prototype] Gemini returned no candidates: {data}")
                raise ValueError("AI returned an empty response")

            candidate = data['candidates'][0]
            if 'content' not in candidate or 'parts' not in candidate['content']:
                 logger.error(f"[Prototype] Gemini response structure invalid: {data}")
                 raise ValueError("AI response structure mismatch")

            raw_text = candidate['content']['parts'][0]['text']
            logger.info(f"[Prototype] Gemini raw response length: {len(raw_text)}")
            
            # Clean up code blocks if LLM included them
            clean_code = _extract_code(raw_text)
            logger.info(f"[Prototype] Extracted code length: {len(clean_code)}")
            
            _jobs[job_id] = {
                "status": "complete",
                "code": clean_code,
                "completed_at": time.time()
            }
            logger.info(f"[Prototype] Job {job_id} MARKED COMPLETE")
            
    except Exception as e:
        import traceback
        logger.error(f"[Prototype] Generation failed for {job_id}: {str(e)}")
        logger.error(traceback.format_exc())
        _jobs[job_id] = {
            "status": "error",
            "error": str(e),
            "failed_at": time.time()
        }

def _build_sandbox_prompt(req: PrototypeGenerateRequest) -> str:
    """Build a prompt that forces a SINGLE-FILE standalone React/Tailwind/Lucide app."""
    
    context = f"""
Initialize a high-fidelity, functional React web application prototype.
YOU MUST OUTPUT ONLY A SINGLE HTML FILE that can be rendered inside an iframe using srcDoc.

CONSTRAINTS:
1. Use the Tailwind CSS CDN: <script src="https://cdn.tailwindcss.com"></script>
2. Use the Lucide Icons script: <script src="https://unpkg.com/lucide@latest"></script>
3. Include React and ReactDOM via CDN (v18).
4. Use Babel Standalone to transpile JSX: <script src="https://unpkg.com/@babel/standalone/babel.min.js"></script>
5. IMPORTANT: DO NOT USE 'import' or 'export' statements. They will break the runtime.
6. Use global variables: 'React', 'useState', 'useEffect', 'lucide' (for icons).
7. ALL Logic, Components, and Mock Data must be in the same file.
8. The app MUST be interactive (working tabs, buttons, modals using React state).
9. Use 'tailwind.config = { ... }' for custom themes if needed.
10. To render icons, use the 'lucide.createIcons()' or the Lucide React components if available globally.
    Simpler: Use standard Lucide icons via `<i data-lucide="home"></i>` and call `lucide.createIcons()` in `useEffect`.

PROJECT REQUIREMENTS:
System Brief: {req.system_brief or 'N/A'}

DATA MODELS (Use for Mocking):
{_format_list(req.data_models)}

SCREEN SPECIFICATIONS:
{_format_list(req.screens)}

USER STORIES (Functional Depth):
{_format_list(req.user_stories)}

DESIGN TOKENS:
{req.design_tokens or 'Standard SaaS (Zinc/Blue)'}

OUTPUT FORMAT:
Return a complete valid HTML string. Start with <!DOCTYPE html>.
Inside the <script type="text/babel">, implement a top-level 'App' component.
At the END of the file, use `ReactDOM.createRoot(document.getElementById('root')).render(<App />);`
"""
    return context

def _format_list(items: Optional[List[Any]]) -> str:
    if not items: return "None provided."
    res = ""
    for item in items[:15]:
        res += f"- {str(item)}\n"
    return res

def _extract_code(text: str) -> str:
    """Extract code from markdown blocks recursively with regex."""
    import re
    
    # Try to find common code blocks: html, jsx, javascript, or generic
    patterns = [
        r"```html\s*(.*?)\s*```",
        r"```jsx\s*(.*?)\s*```",
        r"```javascript\s*(.*?)\s*```",
        r"```js\s*(.*?)\s*```",
        r"```\s*(.*?)\s*```"
    ]
    
    for pattern in patterns:
        match = re.search(pattern, text, re.DOTALL | re.IGNORECASE)
        if match:
            content = match.group(1).strip()
            # If the content looks like HTML, return it
            if "<!DOCTYPE" in content.upper() or "<html" in content.lower():
                return content
            # If it's just code, we might need to wrap it, 
            # but for now, we assume the LLM follows the prompt.

    # Fallback to entire text if it looks like HTML
    if "<!DOCTYPE" in text.upper() or "<html" in text.lower():
        return text.strip()
        
    return text.strip()
