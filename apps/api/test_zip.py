import httpx
import os
from dotenv import load_dotenv
import zipfile
import io

load_dotenv()
api_key = os.getenv("STITCH_API_KEY")

payload = {
    "jsonrpc": "2.0",
    "id": 2,
    "method": "tools/call",
    "params": {
        "name": "generate_screen_from_text",
        "arguments": {
            "projectId": "415259929241951590",
            "prompt": "Create a simple dashboard.",
            "deviceType": "DESKTOP"
        }
    }
}

r = httpx.post("https://stitch.googleapis.com/mcp", 
            headers={"X-Goog-Api-Key": api_key, "Content-Type": "application/json"},
            json=payload, timeout=60.0)

data = r.json()
url = data["result"]["content"][0]["design"]["screens"][0]["htmlCode"]["downloadUrl"]

print("Downloading ZIP...")
r_zip = httpx.get(url, headers={"X-Goog-Api-Key": api_key}, follow_redirects=True)

with zipfile.ZipFile(io.BytesIO(r_zip.content)) as z:
    for name in z.namelist():
        print(f"File inside zip: {name}")
