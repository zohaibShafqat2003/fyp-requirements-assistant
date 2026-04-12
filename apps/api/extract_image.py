import json
import httpx

with open("gen_result.json", "r") as f:
    result = json.load(f)

# Find the design object in content list
screens = []
for item in result.get("outputComponents", []):
    if "design" in item:
        screens = item["design"].get("screens", [])
        break

if screens:
    url = screens[0].get("screenshot", {}).get("downloadUrl")
    if url:
        print(f"Found URL: {url}")
        img = httpx.get(url).content
        with open("tmp_mockup.png", "wb") as f:
            f.write(img)
        print("MOCKUP SAVED TO tmp_mockup.png!")
    else:
        print("No screenshot URL found.")
else:
    print("No screens found in the design object.")
