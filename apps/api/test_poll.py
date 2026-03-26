import time
import requests
import json
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BASE_URL = "http://localhost:8000/api/stitch"

# Full artifact payload using real spec-aware parameters
payload = {
    "screen_name": "Command Center Dashboard",
    "purpose": "Provide a high-density overview of system health and active operations",
    "components": ["TopNav", "ActivityFeed", "MetricsBentoGrid", "QuickActionsSidebar"],
    "domain": "DevOps SaaS",
    "permissions_required": ["ADMIN_ROLE"],
    "ui_acceptance_criteria": [
        "Include a large glowing green metric for System Uptime.",
        "Include a recent activity list with timestamped events."
    ],
    "design_tokens": {
        "colors": ["#09090b", "#3b82f6", "#10b981", "#ffffff"],
        "typography": ["Inter", "font-black"],
        "spacing": ["8px"]
    }
}

def wait_for_server():
    logger.info("Waiting for FastAPI server on port 8000...")
    while True:
        try:
            requests.get("http://localhost:8000/health", timeout=2) # Or just check routes exist
            break
        except requests.ConnectionError:
            time.sleep(1)

def run_test():
    logger.info("Triggering generation...")
    res = requests.post(f"{BASE_URL}/generate-screen", json=payload)
    if res.status_code != 200:
        logger.error(f"Generate failed: {res.status_code} {res.text}")
        return
        
    data = res.json()
    job_id = data.get("job_id")
    logger.info(f"Triggered! Local Job ID: {job_id}")
    logger.info(f"Initial Status: {data.get('status')}")
    
    logger.info("Polling for completion (this takes 2-5 minutes)...")
    attempts = 0
    while True:
        time.sleep(10)
        attempts += 1
        logger.info(f"--- Poll attempt {attempts} ---")
        try:
            poll_res = requests.get(f"{BASE_URL}/screen-status", params={"job_id": job_id})
            if poll_res.status_code != 200:
                logger.error(f"Poll failed: {poll_res.status_code} {poll_res.text}")
                continue
                
            status_data = poll_res.json()
            status = status_data.get("status")
            msg = status_data.get("status_message", "")
            
            logger.info(f"Status: {status} {f'({msg})' if msg else ''}")
            
            if status == "COMPLETE":
                img_url = status_data.get("screenshot_url")
                html_url = status_data.get("html_url")
                logger.info(f"SUCCESS! Image URL: {img_url}")
                logger.info(f"SUCCESS! HTML URL: {html_url}")
                
                # Fetch image and save it globally so we can view it
                if img_url:
                    logger.info("Downloading image to tmp_mockup.png...")
                    img_data = requests.get(img_url).content
                    with open("tmp_mockup.png", "wb") as f:
                        f.write(img_data)
                    logger.info("Image saved.")
                break
                
            elif status == "FAILED":
                logger.error("Generation failed irreparably.")
                break
                
        except Exception as e:
            logger.error(f"Polling error: {e}")

if __name__ == "__main__":
    wait_for_server()
    run_test()
