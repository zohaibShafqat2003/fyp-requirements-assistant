# -*- coding: utf-8 -*-
"""Test Supabase Postgres connection."""
import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env
API_ROOT = Path(__file__).parent
load_dotenv(API_ROOT / ".env")

print("=== Testing Supabase Postgres Connection ===\n")

db_url = os.getenv("DATABASE_URL")
print(f"DATABASE_URL: {db_url[:60]}..." if db_url else "NOT SET")

try:
    import psycopg2
    from urllib.parse import urlparse
    
    # Parse connection string
    parsed = urlparse(db_url)
    
    print(f"\nConnection details:")
    print(f"  Host: {parsed.hostname}")
    print(f"  Port: {parsed.port}")
    print(f"  Database: {parsed.path.lstrip('/')}")
    print(f"  User: {parsed.username}")
    
    print("\nAttempting direct connection...")
    conn = psycopg2.connect(db_url)
    print("✅ Connection successful!")
    
    # Test query
    cursor = conn.cursor()
    cursor.execute("SELECT version();")
    version = cursor.fetchone()[0]
    print(f"\nPostgreSQL version: {version[:80]}...")
    
    cursor.close()
    conn.close()
    
except Exception as e:
    print(f"\n❌ Connection failed: {e}")
    print("\nTroubleshooting:")
    print("1. Verify project is active in Supabase Dashboard")
    print("2. Check Database → Settings → Connection String")
    print("3. Try using Connection Pooler (port 6543) instead of Direct (5432)")
    print("4. Ensure your IP is not blocked (Supabase → Project Settings → Database → Connection pooling)")
    import traceback
    traceback.print_exc()

print("\n" + "="*50)
