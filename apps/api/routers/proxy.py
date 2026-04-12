from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import HTMLResponse
import httpx
import logging
import re
from typing import Optional

router = APIRouter(prefix="/api/proxy", tags=["proxy"])
logger = logging.getLogger(__name__)

@router.get("/v0", response_class=HTMLResponse)
async def proxy_v0(url: str = Query(..., description="The v0.dev chat URL to proxy")):
    """
    Proxies a v0.dev page, stripping security headers to allow iframe embedding.
    """
    try:
        if not (url.startswith("https://v0.dev") or url.startswith("https://v0.app")):
            raise HTTPException(status_code=400, detail="Only v0.dev and v0.app URLs are allowed")

        # Extract base domain for asset rewriting
        base_domain = "https://v0.dev" if "v0.dev" in url else "https://v0.app"

        async with httpx.AsyncClient(follow_redirects=True, timeout=30.0) as client:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept-Language": "en-US,en;q=0.9",
            }
            resp = await client.get(url, headers=headers)
            resp.raise_for_status()
            
            content = resp.text
            
            # 1. Strip security-related <meta> tags if present
            content = re.sub(r'<meta http-equiv="Content-Security-Policy"[^>]*>', '', content, flags=re.IGNORECASE)
            
            # 2. Rewrite relative URLs to absolute ones so assets (CSS/JS) still load from v0
            content = content.replace('src="/', f'src="{base_domain}/')
            content = content.replace('href="/', f'href="{base_domain}/')
            
            # 3. Inject a small script to handle any frame-trapping redirects (optional but safer)
            inject_script = """
            <script>
                // Prevent top-level redirection if v0 tries to escape the iframe
                window.onbeforeunload = function() {
                    return "AIMARES is keeping this prototype in-window.";
                };
            </script>
            """
            content = content.replace('</head>', f'{inject_script}</head>')

            # Return the HTML with NO X-Frame-Options or CSP headers
            return HTMLResponse(
                content=content,
                headers={
                    "Access-Control-Allow-Origin": "*",
                    "X-Frame-Options": "ALLOWALL",  # Explicitly allow framing
                    "Content-Security-Policy": "default-src * 'unsafe-inline' 'unsafe-eval'; frame-ancestors *;"
                }
            )

    except Exception as e:
        logger.error(f"[Proxy] Failed to proxy {url}: {str(e)}")
        raise HTTPException(status_code=502, detail=f"Failed to fetch v0 page: {str(e)}")
