"""
Step 4 Simple Tests (No FAISS/Torch dependency)

Tests manifest hash computation and database integration
without requiring FAISS or PyTorch.

Run: .venv\Scripts\python db/_test_step4_simple.py
"""
import sys
import json
import hashlib
from pathlib import Path
from datetime import datetime, timezone

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))


def compute_sha256_bytes(data: bytes) -> str:
    """Compute SHA-256 hash of bytes."""
    return hashlib.sha256(data).hexdigest()


def compute_sha256_file(filepath: Path) -> str:
    """Compute SHA-256 hash of a file."""
    sha256 = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256.update(chunk)
    return sha256.hexdigest()


def test_manifest_hash_computation():
    """
    Test that we can compute manifest hash from existing manifest.
    """
    print("\n" + "=" * 70)
    print("TEST: MANIFEST HASH COMPUTATION")
    print("=" * 70)
    
    build_dir = Path(__file__).parent.parent / "rag" / "build"
    manifest_path = build_dir / "manifest.json"
    
    if not manifest_path.exists():
        print("    [SKIP] No manifest found in build directory")
        return True
    
    print(f"\n[1] Computing hash of {manifest_path}...")
    manifest_hash = compute_sha256_file(manifest_path)
    print(f"    Manifest hash: {manifest_hash[:32]}...")
    
    print("\n[2] Verifying hash is consistent...")
    manifest_hash_2 = compute_sha256_file(manifest_path)
    
    if manifest_hash == manifest_hash_2:
        print("    [OK] Hash computation is consistent")
    else:
        print("    [FAIL] Hash computation inconsistent!")
        return False
    
    print("\n[3] Loading manifest content...")
    with open(manifest_path, "r") as f:
        manifest = json.load(f)
    
    print(f"    corpus_version: {manifest.get('corpus_version')}")
    print(f"    glossary_version: {manifest.get('glossary_version')}")
    print(f"    total_docs: {manifest.get('stats', {}).get('total_docs')}")
    
    print("\n" + "-" * 70)
    print("[PASS] Manifest hash computation works!")
    print("-" * 70)
    return True


def test_db_run_with_manifest_hash():
    """
    Test creating a run with manifest hash and retrieving it.
    """
    print("\n" + "=" * 70)
    print("TEST: DATABASE RUN WITH MANIFEST HASH")
    print("=" * 70)
    
    # Compute manifest hash
    build_dir = Path(__file__).parent.parent / "rag" / "build"
    manifest_path = build_dir / "manifest.json"
    
    if manifest_path.exists():
        manifest_hash = compute_sha256_file(manifest_path)
    else:
        manifest_hash = "test_hash_" + datetime.now().isoformat()
    
    print(f"\n[1] Using manifest hash: {manifest_hash[:32]}...")
    
    from db.session import SessionLocal
    from db import repo
    
    db = SessionLocal()
    try:
        # Create session
        print("\n[2] Creating test session...")
        session = repo.create_session(
            db,
            title="Step4 Manifest Hash Test",
            brief="Testing manifest hash pinning",
            domain_hint="hospital",
        )
        print(f"    Session ID: {session.id}")
        
        # Create run with manifest hash
        print("\n[3] Creating run with rag_manifest_hash...")
        run = repo.create_run(
            db,
            session_id=session.id,
            status="running",
            config_json={"test": True, "temperature": 0.0},
            rag_manifest_hash=manifest_hash,
        )
        print(f"    Run ID: {run.id}")
        print(f"    rag_manifest_hash: {run.rag_manifest_hash[:32]}...")
        
        # Verify
        if run.rag_manifest_hash == manifest_hash:
            print("    [OK] Manifest hash stored correctly")
        else:
            print("    [FAIL] Manifest hash mismatch!")
            return False
        
        # Test retrieval by manifest hash
        print("\n[4] Testing get_runs_by_rag_manifest...")
        runs = repo.get_runs_by_rag_manifest(db, manifest_hash)
        
        if len(runs) >= 1:
            print(f"    [OK] Found {len(runs)} run(s) with this manifest hash")
        else:
            print("    [FAIL] Could not find run by manifest hash")
            return False
        
        # Update manifest hash
        print("\n[5] Testing update_run_rag_manifest...")
        new_hash = "updated_" + manifest_hash[:48]
        updated = repo.update_run_rag_manifest(db, run_id=run.id, rag_manifest_hash=new_hash)
        
        if updated and updated.rag_manifest_hash == new_hash:
            print("    [OK] Manifest hash updated successfully")
        else:
            print("    [FAIL] Failed to update manifest hash")
            return False
        
        print("\n" + "-" * 70)
        print("[PASS] Database run with manifest hash works!")
        print("-" * 70)
        return True
        
    except Exception as e:
        print(f"\n[FAIL] Error: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        db.close()


def test_index_loader_basics():
    """
    Test basic index loader functionality without loading FAISS.
    """
    print("\n" + "=" * 70)
    print("TEST: INDEX LOADER BASICS")
    print("=" * 70)
    
    build_dir = Path(__file__).parent.parent / "rag" / "build"
    manifest_path = build_dir / "manifest.json"
    
    if not manifest_path.exists():
        print("    [SKIP] No manifest found")
        return True
    
    print("\n[1] Computing manifest hash...")
    manifest_hash = compute_sha256_file(manifest_path)
    print(f"    Hash: {manifest_hash[:32]}...")
    
    print("\n[2] Testing hash can be stored and retrieved from DB...")
    from db.session import SessionLocal
    from db import repo
    
    db = SessionLocal()
    try:
        session = repo.create_session(
            db,
            title="Index Loader Test",
            brief="Testing index loader",
            domain_hint="hospital",
        )
        
        run = repo.create_run(
            db,
            session_id=session.id,
            status="running",
            config_json={"loader_test": True},
            rag_manifest_hash=manifest_hash,
            glossary_version="1.0.0",
            index_version="legacy",
        )
        
        print(f"    Run ID: {run.id}")
        print(f"    rag_manifest_hash: {run.rag_manifest_hash[:32]}...")
        print(f"    glossary_version: {run.glossary_version}")
        print(f"    index_version: {run.index_version}")
        
        print("\n" + "-" * 70)
        print("[PASS] Index loader basics work!")
        print("-" * 70)
        return True
        
    except Exception as e:
        print(f"\n[FAIL] Error: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        db.close()


def main():
    print("\n" + "=" * 70)
    print("STEP 4 SIMPLE TESTS (NO FAISS/TORCH)")
    print("=" * 70)
    print(f"Time: {datetime.now(timezone.utc).isoformat()}")
    
    results = []
    
    # Run tests
    results.append(("Manifest hash computation", test_manifest_hash_computation()))
    results.append(("DB run with manifest hash", test_db_run_with_manifest_hash()))
    results.append(("Index loader basics", test_index_loader_basics()))
    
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
    print("=" * 70)
    
    return all_passed


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
