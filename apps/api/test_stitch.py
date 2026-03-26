import asyncio
import logging
from dotenv import load_dotenv
from routers.stitch import _call_tool, _get_api_key

load_dotenv()
logging.basicConfig(level=logging.INFO)

async def main():
    key = _get_api_key()
    
    # 1. List projects
    res = await _call_tool(key, 'list_projects', {})
    print("=== LIST_PROJECTS ===")
    print(res)
    
    # 2. Extract or create
    projects = res.get("projects", [])
    for project in projects:
        if project.get("title") == "FYP-Blueprint":
            print(f"FOUND: {project}")
            return
            
    print("--- Not found. Calling create_project ---")
    res2 = await _call_tool(key, 'create_project', {'title': 'FYP-Blueprint'})
    print("=== CREATE_PROJECT ===")
    import json
    with open("test_out.json", "w") as f:
        json.dump(res2, f, indent=2)
    print("Wrote response to test_out.json")

if __name__ == "__main__":
    asyncio.run(main())
