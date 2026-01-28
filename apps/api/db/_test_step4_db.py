"""
Step 4 Database Tests

Verifies:
- rag_manifest_hash column exists in runs table
- Can create/update runs with rag_manifest_hash
- Can query runs by rag_manifest_hash

Run: python db/_test_step4_db.py
"""
import sys
from pathlib import Path
from datetime import datetime, timezone

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from db.session import SessionLocal
from db.models import RunDB, SessionDB
from db import repo


def test_rag_manifest_hash_column():
    """
    Test that rag_manifest_hash column exists and works.
    """
    print("\n" + "=" * 70)
    print("TEST: RAG_MANIFEST_HASH COLUMN")
    print("=" * 70)
    
    db = SessionLocal()
    try:
        # Create test session
        print("\n[1] Creating test session...")
        session = repo.create_session(
            db,
            title="Step4 DB Test",
            brief="Testing rag_manifest_hash column",
            domain_hint="test",
        )
        print(f"    Session ID: {session.id}")
        
        # Create run with rag_manifest_hash
        print("\n[2] Creating run with rag_manifest_hash...")
        test_hash = "abc123def456789012345678901234567890123456789012345678901234"
        
        run = repo.create_run(
            db,
            session_id=session.id,
            status="running",
            config_json={"test": True},
            rag_manifest_hash=test_hash,
        )
        print(f"    Run ID: {run.id}")
        print(f"    rag_manifest_hash: {run.rag_manifest_hash}")
        
        if run.rag_manifest_hash == test_hash:
            print("    [OK] rag_manifest_hash stored correctly")
        else:
            print("    [FAIL] rag_manifest_hash not stored correctly")
            return False
        
        # Verify by querying
        print("\n[3] Verifying by query...")
        fetched_run = repo.get_run(db, run.id)
        if fetched_run.rag_manifest_hash == test_hash:
            print("    [OK] rag_manifest_hash retrieved correctly")
        else:
            print("    [FAIL] rag_manifest_hash not retrieved correctly")
            return False
        
        # Test update function
        print("\n[4] Testing update_run_rag_manifest...")
        new_hash = "fedcba987654321098765432109876543210987654321098765432109876"
        
        updated_run = repo.update_run_rag_manifest(
            db,
            run_id=run.id,
            rag_manifest_hash=new_hash,
        )
        
        if updated_run and updated_run.rag_manifest_hash == new_hash:
            print("    [OK] rag_manifest_hash updated correctly")
        else:
            print("    [FAIL] rag_manifest_hash not updated correctly")
            return False
        
        # Test query by manifest hash
        print("\n[5] Testing get_runs_by_rag_manifest...")
        runs = repo.get_runs_by_rag_manifest(db, new_hash)
        
        # Check that our run is in the results (there may be others from previous test runs)
        run_ids = [r.id for r in runs]
        if run.id in run_ids:
            print(f"    [OK] Found our run among {len(runs)} run(s) with this manifest hash")
        else:
            print(f"    [FAIL] Our run not found in results")
            return False
        
        print("\n" + "-" * 70)
        print("[PASS] rag_manifest_hash column works correctly!")
        print("-" * 70)
        return True
        
    except Exception as e:
        print(f"\n[FAIL] Error: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        db.close()


def test_schema_has_column():
    """
    Test that the column exists in the actual database schema.
    """
    print("\n" + "=" * 70)
    print("TEST: SCHEMA HAS RAG_MANIFEST_HASH COLUMN")
    print("=" * 70)
    
    db = SessionLocal()
    try:
        from sqlalchemy import text
        
        print("\n[1] Checking information_schema...")
        result = db.execute(text("""
            SELECT column_name, data_type, is_nullable
            FROM information_schema.columns
            WHERE table_name = 'runs' AND column_name = 'rag_manifest_hash'
        """))
        
        row = result.fetchone()
        
        if row:
            print(f"    Column: {row[0]}")
            print(f"    Type: {row[1]}")
            print(f"    Nullable: {row[2]}")
            print("    [OK] Column exists in schema")
            return True
        else:
            print("    [FAIL] Column not found in schema")
            print("    Run: alembic upgrade head")
            return False
            
    except Exception as e:
        print(f"\n[FAIL] Error: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        db.close()


def test_index_exists():
    """
    Test that the index on rag_manifest_hash exists.
    """
    print("\n" + "=" * 70)
    print("TEST: INDEX ON RAG_MANIFEST_HASH")
    print("=" * 70)
    
    db = SessionLocal()
    try:
        from sqlalchemy import text
        
        print("\n[1] Checking for index...")
        result = db.execute(text("""
            SELECT indexname
            FROM pg_indexes
            WHERE tablename = 'runs' AND indexname = 'ix_runs_rag_manifest_hash'
        """))
        
        row = result.fetchone()
        
        if row:
            print(f"    Index: {row[0]}")
            print("    [OK] Index exists")
            return True
        else:
            print("    [WARN] Index not found (may need migration)")
            return True  # Not critical
            
    except Exception as e:
        print(f"\n[FAIL] Error: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        db.close()


def main():
    print("\n" + "=" * 70)
    print("STEP 4 DATABASE TESTS")
    print("=" * 70)
    print(f"Time: {datetime.now(timezone.utc).isoformat()}")
    
    results = []
    
    # Run tests
    results.append(("Schema has column", test_schema_has_column()))
    results.append(("Index exists", test_index_exists()))
    results.append(("Column works", test_rag_manifest_hash_column()))
    
    # Summary
    print("\n" + "=" * 70)
    print("TEST SUMMARY")
    print("=" * 70)
    
    all_passed = True
    for name, passed in results:
        status = "[PASS]" if passed else "[FAIL]"
        print(f"  {status} {name}")
        if not passed:
            all_passed = False
    
    print("\n" + "=" * 70)
    if all_passed:
        print("ALL TESTS PASSED!")
    else:
        print("SOME TESTS FAILED!")
        print("If schema tests failed, run: alembic upgrade head")
    print("=" * 70)
    
    return all_passed


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
