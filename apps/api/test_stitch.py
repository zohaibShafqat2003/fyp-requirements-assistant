import asyncio
import httpx
import os
import json
from dotenv import load_dotenv

load_dotenv()

async def main():
    key = os.getenv("STITCH_API_KEY")

    # Reconstruct the exact prompt that is failing
    prompt = """Generate a high-fidelity desktop UI mockup for the "Dashboard" screen in a "SaaS" application.
MANDATORY SHARED APP SHELL:
All generated screens in this application MUST have an identical App Shell layout wrapping the main content area.
- Add a consistent sidebar navigation on the left, with the title "Test App".
- The sidebar MUST contain these navigation items:
    - Home (Action ID: home)
    - Settings (Action ID: settings)
- The active selected navigation item must be: "Home"

SCREEN PURPOSE: A simple dashboard.

UI COMPONENTS TO RENDER: Header, Sidebar, Cards

DESIGN SYSTEM:
  Typography: Inter, sans-serif
  Spacing: 8px base grid

MANDATORY COLOR SYSTEM:
- Page background: #0f172a
- Surface/Cards: #1e293b
- Sidebar: #0f172a
- Primary Accent: #0ea5e9
- Secondary Action: #38bdf8
- Primary Text: #f8fafc
- Muted Text: #94a3b8
- Borders/Dividers: #334155

CRITICAL REQUIREMENT:
You must strictly use these exact hex colors. The page body background must be #0f172a and text must be #f8fafc.

ACCESS CONTROL: 
"""
    # Pad prompt to 2000 chars to test length limits
    prompt += "A" * 2000

    async with httpx.AsyncClient() as c:
        headers = {"X-Goog-Api-Key": key, "Content-Type": "application/json"}
        
        # 1. Resolve project
        r = await c.post("https://stitch.googleapis.com/mcp", 
                         headers=headers,
                         json={"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "list_projects", "arguments": {}}})
        try:
            data = r.json()
            pid = data["result"]["structuredContent"]["projects"][0]["name"].split("/")[-1]
            print(f"Using Project: {pid}")
        except Exception as e:
            print("Failed to get project", e)
            return

        call_args = {
            "projectId": pid,
            "prompt": prompt,
            "deviceType": "DESKTOP"
        }

        payload = {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {
                "name": "generate_screen_from_text",
                "arguments": call_args
            }
        }
        
        r2 = await c.post("https://stitch.googleapis.com/mcp", headers=headers, json=payload, timeout=60.0)
        print(f"Status: {r2.status_code}")
        
        try:
            print(json.dumps(r2.json(), indent=2))
        except:
            print(r2.text)

if __name__ == "__main__":
    asyncio.run(main())
