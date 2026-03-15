# -*- coding: utf-8 -*-
"""Quick test for Supabase connection and bucket verification."""
import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env
API_ROOT = Path(__file__).parent
load_dotenv(API_ROOT / ".env")

print("=== Supabase Connection Test ===\n")
print(f"SUPABASE_URL: {os.getenv('SUPABASE_URL')[:40]}..." if os.getenv('SUPABASE_URL') else "NOT SET")
print(f"SUPABASE_SERVICE_KEY: {'SET (' + str(len(os.getenv('SUPABASE_SERVICE_KEY', ''))) + ' chars)' if os.getenv('SUPABASE_SERVICE_KEY') else 'NOT SET'}")
print(f"SUPABASE_BUCKET: {os.getenv('SUPABASE_BUCKET', 'exports')}\n")

try:
    from storage.supabase import SupabaseStorage, _get_client
    
    print("Connecting to Supabase...")
    client = _get_client()
    print("\u2705 Connected successfully!\n")
    
    print("Fetching buckets...")
    buckets = client.storage.list_buckets()
    bucket_names = [b.name if hasattr(b, 'name') else b['name'] for b in buckets]
    print(f"Available buckets: {bucket_names}")
    
    exports_exists = 'exports' in bucket_names
    print(f"\n{'✅' if exports_exists else '❌'} 'exports' bucket exists: {exports_exists}")
    
    if not exports_exists:
        print("\n⚠️  WARNING: 'exports' bucket not found!")
        print("   Create it in Supabase Dashboard: Storage → New Bucket")
        print("   Bucket name: exports")
        print("   Public: No (use signed URLs)")
    
except Exception as e:
    print(f"\n❌ Connection failed: {e}")
    import traceback
    traceback.print_exc()

print("\n" + "="*40)
