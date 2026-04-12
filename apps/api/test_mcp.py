import asyncio
import httpx
import os
import json
from dotenv import load_dotenv

load_dotenv()

async def main():
    key = os.getenv("STITCH_API_KEY")
    if not key:
        print("NO KEY")
        return
    
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/list",
        "params": {}
    }
    
    async with httpx.AsyncClient() as c:
        r = await c.post("https://stitch.googleapis.com/mcp", 
            headers={"X-Goog-Api-Key": key, "Content-Type": "application/json"},
            json=payload)
        
        print(json.dumps(r.json(), indent=2))

if __name__ == "__main__":
    asyncio.run(main())
