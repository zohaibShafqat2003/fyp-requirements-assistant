import httpx
import os
import json
from dotenv import load_dotenv

load_dotenv()

key = os.getenv("STITCH_API_KEY")
r = httpx.post("https://stitch.googleapis.com/mcp", 
            headers={"X-Goog-Api-Key": key, "Content-Type": "application/json"},
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}})

data = r.json()
tools = data.get("result", {}).get("tools", [])
for t in tools:
    if t.get("name") == "generate_screen_from_text":
        print(json.dumps(t["inputSchema"], indent=2))
        exit(0)

print("TOOL NOT FOUND")
