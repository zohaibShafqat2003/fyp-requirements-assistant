# -*- coding: utf-8 -*-
"""End-to-end test for Phase 4: Artifact Storage with Supabase."""
import asyncio
import requests
import time
from pathlib import Path

API_BASE = "http://localhost:8000"

def test_phase4_workflow():
    """Test complete workflow: create session → run pipeline → verify artifacts."""
    
    print("=" * 60)
    print("PHASE 4 END-TO-END TEST: Artifact Storage with Supabase")
    print("=" * 60)
    
    # Step 1: Create Session
    print("\n[1/4] Creating session...")
    brief = {
        "requirements": "Build a simple todo list app with user authentication",
        "domain": "productivity"
    }
    
    resp = requests.post(f"{API_BASE}/sessions/", json=brief)
    if resp.status_code != 200:
        print(f"❌ Failed to create session: {resp.status_code}")
        print(resp.text)
        return
    
    session_data = resp.json()["data"]
    session_id = session_data["id"]
    print(f"✅ Session created: {session_id}")
    
    # Step 2: Start Pipeline
    print("\n[2/4] Starting pipeline run...")
    resp = requests.post(f"{API_BASE}/crew/run/{session_id}", json=brief)
    if resp.status_code != 200:
        print(f"❌ Failed to start run: {resp.status_code}")
        print(resp.text)
        return
    
    print(f"✅ Pipeline started")
    
    # Step 3: Poll for completion (SSE stream or polling)
    print("\n[3/4] Waiting for pipeline completion...")
    print("   (This may take 1-2 minutes depending on Gemini API)")
    
    max_wait = 300  # 5 minutes
    start_time = time.time()
    completed = False
    
    while time.time() - start_time < max_wait:
        time.sleep(5)  # Poll every 5 seconds
        
        # Try to get artifacts
        resp = requests.get(f"{API_BASE}/download/{session_id}")
        if resp.status_code != 200:
            print(f"   ⚠️ Error checking status: {resp.status_code}")
            continue
        
        data = resp.json()
        
        # Check if data is not None (artifacts ready)
        if data.get("data") is not None:
            completed = True
            break
        
        elapsed = int(time.time() - start_time)
        print(f"   ⏳ Still running... ({elapsed}s elapsed)")
    
    if not completed:
        print(f"❌ Pipeline did not complete within {max_wait}s")
        print("   Check server logs for errors")
        return
    
    print("✅ Pipeline completed!")
    
    # Step 4: Verify Artifacts
    print("\n[4/4] Verifying artifacts in Supabase...")
    
    resp = requests.get(f"{API_BASE}/download/{session_id}")
    result = resp.json()
    
    if not result.get("ok"):
        print(f"❌ Error fetching artifacts: {result.get('error', {}).get('message')}")
        return
    
    bundle_links = result["data"].get("bundle_links")
    
    if not bundle_links:
        print("❌ No bundle_links found in response")
        return
    
    print("\n📦 Artifact URLs:")
    artifacts = {
        "stories.md": bundle_links.get("stories_url"),
        "srs.md": bundle_links.get("srs_url"),
        "quality.json": bundle_links.get("quality_url"),
        "trace.jsonl": bundle_links.get("trace_url"),
        "bundle.zip": bundle_links.get("zip_url"),
    }
    
    all_present = True
    for name, url in artifacts.items():
        if url:
            # Verify URL is accessible
            try:
                head_resp = requests.head(url, allow_redirects=True, timeout=10)
                if head_resp.status_code == 200:
                    print(f"   ✅ {name:15} -> {url[:80]}...")
                else:
                    print(f"   ⚠️ {name:15} -> URL exists but status {head_resp.status_code}")
                    all_present = False
            except Exception as e:
                print(f"   ❌ {name:15} -> Cannot access: {e}")
                all_present = False
        else:
            print(f"   ⚠️ {name:15} -> Not available")
            all_present = False
    
    print("\n" + "=" * 60)
    if all_present:
        print("✅ PHASE 4 TEST PASSED!")
        print("   All artifacts uploaded to Supabase Storage successfully")
    else:
        print("⚠️ PHASE 4 TEST PARTIALLY PASSED")
        print("   Some artifacts missing or inaccessible")
    print("=" * 60)


if __name__ == "__main__":
    try:
        test_phase4_workflow()
    except KeyboardInterrupt:
        print("\n\n❌ Test interrupted by user")
    except Exception as e:
        print(f"\n\n❌ Test failed with exception: {e}")
        import traceback
        traceback.print_exc()
