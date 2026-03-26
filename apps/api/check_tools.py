"""Quick script to list MCP tools and valid model IDs from Stitch."""
import asyncio, httpx, os, json
from dotenv import load_dotenv

load_dotenv()
API_KEY = os.getenv("STITCH_API_KEY", "")

async def main():
    async with httpx.AsyncClient(timeout=30.0) as client:
        # List available tools
        res = await client.post(
            "https://stitch.googleapis.com/mcp",
            headers={"X-Goog-Api-Key": API_KEY, "Content-Type": "application/json"},
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
        )
        data = res.json()
        # Save full tool list 
        with open("tools_list.json", "w") as f:
            json.dump(data, f, indent=2)
        
        # Print just the tools names and their input schemas for modelId
        tools = data.get("result", {}).get("tools", [])
        for t in tools:
            name = t.get("name")
            schema = t.get("inputSchema", {})
            model_prop = schema.get("properties", {}).get("modelId", {})
            print(f"\nTool: {name}")
            if model_prop:
                print(f"  modelId: {model_prop}")

asyncio.run(main())
