"""
Direct Stitch API test — bypasses FastAPI completely.
Calls generate_screen_from_text with NO timeout and waits as long as it takes.
Then polls get_screen until COMPLETE and downloads the image.
"""
import os
import time
import json
import logging
import asyncio
import httpx
from dotenv import load_dotenv

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

STITCH_MCP_URL = "https://stitch.googleapis.com/mcp"
API_KEY = os.getenv("STITCH_API_KEY", "")


def headers():
    return {"X-Goog-Api-Key": API_KEY, "Content-Type": "application/json"}


def unwrap(result: dict) -> dict:
    if "structuredContent" in result:
        return result["structuredContent"]
    for item in result.get("content", []):
        if item.get("type") == "text":
            try:
                return json.loads(item["text"])
            except Exception:
                pass
    return result


async def call_tool(tool_name: str, arguments: dict, timeout: float | None = None) -> dict:
    payload = {
        "jsonrpc": "2.0", "id": 1,
        "method": "tools/call",
        "params": {"name": tool_name, "arguments": arguments}
    }
    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.post(STITCH_MCP_URL, headers=headers(), json=payload)
        response.raise_for_status()
        data = response.json()
        if "error" in data:
            raise RuntimeError(f"Stitch error: {data['error']}")
        return unwrap(data.get("result", {}))


async def resolve_project() -> str:
    result = await call_tool("list_projects", {}, timeout=30.0)
    logger.info(f"list_projects keys: {list(result.keys())}")
    projects = result.get("projects", [])
    for p in projects:
        if p.get("title") == "FYP-Blueprint":
            pid = p["name"].split("/")[-1]
            logger.info(f"Found existing project: {pid}")
            return pid
    logger.info("Creating new project...")
    cr = await call_tool("create_project", {"title": "FYP-Blueprint"}, timeout=30.0)
    name = cr.get("name", "")
    logger.info(f"Created: {name}")
    return name.split("/")[-1]


async def main():
    if not API_KEY:
        logger.error("STITCH_API_KEY not set!")
        return

    project_id = await resolve_project()

    prompt = (
        'Generate a high-fidelity desktop UI mockup for the "Command Center Dashboard" screen '
        'in a DevOps SaaS application. '
        'PURPOSE: Provide a high-density overview of system health and active operations. '
        'COMPONENTS: TopNav, ActivityFeed, MetricsBentoGrid, QuickActionsSidebar. '
        'DESIGN SYSTEM: Colors: #09090b dark zinc, #3b82f6 electric blue, #10b981 emerald. '
        'Typography: Inter font-black. '
        'UI ACCEPTANCE CRITERIA: Include a large glowing System Uptime metric. '
        'Include a recent activity list with timestamped events. '
        'STYLE: Premium dark themed SaaS command center with neon glows.'
    )

    logger.info("=== Calling generate_screen_from_text (NO TIMEOUT — may take 5+ min) ===")
    start = time.time()
    result = await call_tool(
        "generate_screen_from_text",
        {"projectId": project_id, "prompt": prompt, "deviceType": "DESKTOP"},
        timeout=None  # unlimited
    )
    elapsed = time.time() - start
    logger.info(f"=== generate_screen_from_text returned in {elapsed:.0f}s ===")
    logger.info(f"Result keys: {list(result.keys())}")

    with open("gen_result.json", "w") as f:
        json.dump(result, f, indent=2)
    logger.info("Wrote raw result to gen_result.json")

    # Extract screen resource name
    screens = result.get("screens", [])
    if screens:
        screen = screens[0]
        screen_name = screen.get("name", "")
        status = screen.get("screenMetadata", {}).get("status", "")
        logger.info(f"Screen: {screen_name}, Status: {status}")

        # Try to get screenshot from generation result
        screenshot_url = screen.get("screenshot", {}).get("downloadUrl")
        if screenshot_url:
            logger.info(f"Screenshot URL from generation: {screenshot_url}")
            img = httpx.get(screenshot_url).content
            with open("tmp_mockup.png", "wb") as f:
                f.write(img)
            logger.info("Image saved to tmp_mockup.png!")
            return

        # Poll if not complete yet
        logger.info("Polling for completion...")
        parts = screen_name.split("/")
        sid = parts[-1] if len(parts) >= 2 else screen_name

        for attempt in range(30):
            time.sleep(15)
            logger.info(f"Poll {attempt+1}...")
            poll = await call_tool("get_screen", {"name": screen_name, "projectId": project_id, "screenId": sid}, timeout=30.0)
            s = poll.get("screenMetadata", {}).get("status", "")
            logger.info(f"Status: {s}")
            if s == "COMPLETE":
                url = poll.get("screenshot", {}).get("downloadUrl")
                logger.info(f"DONE! screenshot_url={url}")
                if url:
                    img = httpx.get(url).content
                    with open("tmp_mockup.png", "wb") as f:
                        f.write(img)
                    logger.info("Image saved to tmp_mockup.png!")
                break
            elif s == "FAILED":
                logger.error("Generation FAILED.")
                break
    else:
        logger.warning("No 'screens' in result. Check gen_result.json for raw data.")


if __name__ == "__main__":
    asyncio.run(main())
