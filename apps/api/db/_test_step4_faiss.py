"""
Step 4 FAISS Packaging Acceptance Tests

Test G: Manifest integrity (checksums match)
Test H: Pin respected (replay uses pinned version)
Test I: Rollback works (switch to older index)

Run: python db/_test_step4_faiss.py
"""
import os
import sys
import json
import shutil
import tempfile
from pathlib import Path
from datetime import datetime, timezone

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from rag.builder import (
    FaissIndexBuilder,
    ChunkInput,
    compute_sha256_file,
    compute_sha256_bytes,
)
from rag.index import (
    RagIndexLoader,
    ManifestVerificationError,
    IndexNotFoundError,
)


def create_test_chunks(count: int = 10, domain: str = "test") -> list:
    """Create mock chunks for testing."""
    chunks = []
    for i in range(count):
        text = f"This is test chunk number {i} with some content about {domain} domain."
        content_hash = compute_sha256_bytes(text.encode("utf-8"))
        chunks.append(ChunkInput(
            chunk_id=f"{domain}#chunk-{i:03d}",
            text=text,
            title=f"Test Chunk {i}",
            domain=domain,
            journey=f"journey-{i % 3}",
            persona=f"persona-{i % 2}",
            tags=[f"tag{i % 5}"],
            content_hash=content_hash,
        ))
    return chunks


def test_g_manifest_integrity():
    """
    Test G: Manifest Integrity
    
    Verifies:
    - manifest.sha256 matches computed hash
    - vectors.faiss and meta.parquet hashes match manifest
    """
    print("\n" + "=" * 70)
    print("TEST G: MANIFEST INTEGRITY")
    print("=" * 70)
    
    # Create temp directory for build
    with tempfile.TemporaryDirectory() as temp_dir:
        build_dir = Path(temp_dir)
        
        # Build index
        print("\n[1] Building test index...")
        chunks = create_test_chunks(10, domain="hospital")
        
        builder = FaissIndexBuilder(
            domain="hospital",
            glossary_version="test-v1",
            index_version="20260128-test",
            build_dir=build_dir,
        )
        
        manifest_hash = builder.build(chunks)
        print(f"    Build complete. Manifest hash: {manifest_hash[:16]}...")
        
        # Get output paths
        output_dir = build_dir / "hospital" / "test-v1" / "20260128-test"
        
        # Verify manifest.sha256 matches computed hash
        print("\n[2] Verifying manifest.sha256...")
        checksum_path = output_dir / "manifest.sha256"
        manifest_path = output_dir / "manifest.json"
        
        with open(checksum_path, "r") as f:
            recorded_hash = f.read().strip().split()[0]
        
        computed_hash = compute_sha256_file(manifest_path)
        
        if recorded_hash == computed_hash:
            print(f"    [OK] manifest.sha256 matches computed hash")
        else:
            print(f"    [FAIL] Hash mismatch! Recorded: {recorded_hash}, Computed: {computed_hash}")
            return False
        
        # Verify file hashes in manifest
        print("\n[3] Verifying file hashes in manifest...")
        with open(manifest_path, "r") as f:
            manifest = json.load(f)
        
        files_to_check = ["vectors.faiss", "meta.parquet"]
        all_ok = True
        
        for filename in files_to_check:
            filepath = output_dir / filename
            expected_hash = manifest["files"][filename]["sha256"]
            actual_hash = compute_sha256_file(filepath)
            
            if expected_hash == actual_hash:
                print(f"    [OK] {filename} hash matches")
            else:
                print(f"    [FAIL] {filename} hash mismatch!")
                all_ok = False
        
        if all_ok:
            print("\n" + "-" * 70)
            print("[PASS] TEST G: Manifest integrity verified!")
            print("-" * 70)
            return True
        else:
            print("\n" + "-" * 70)
            print("[FAIL] TEST G: Manifest integrity check failed!")
            print("-" * 70)
            return False


def test_h_pin_respected():
    """
    Test H: Pin Respected
    
    Verifies:
    - Create run A pinned to manifest hash X
    - Build new index Y
    - Loading with pin X still loads X, not Y
    """
    print("\n" + "=" * 70)
    print("TEST H: PIN RESPECTED")
    print("=" * 70)
    
    with tempfile.TemporaryDirectory() as temp_dir:
        build_dir = Path(temp_dir)
        
        # Build index X (version 1)
        print("\n[1] Building index X (version 1)...")
        chunks_x = create_test_chunks(10, domain="hospital")
        
        builder_x = FaissIndexBuilder(
            domain="hospital",
            glossary_version="test-v1",
            index_version="v001",
            build_dir=build_dir,
        )
        
        manifest_hash_x = builder_x.build(chunks_x)
        print(f"    Index X manifest hash: {manifest_hash_x[:16]}...")
        
        # Build index Y (version 2) with different content
        print("\n[2] Building index Y (version 2) with different content...")
        chunks_y = create_test_chunks(15, domain="hospital")  # Different count
        
        builder_y = FaissIndexBuilder(
            domain="hospital",
            glossary_version="test-v1",
            index_version="v002",  # Different version
            build_dir=build_dir,
        )
        
        manifest_hash_y = builder_y.build(chunks_y)
        print(f"    Index Y manifest hash: {manifest_hash_y[:16]}...")
        
        # Verify hashes are different
        if manifest_hash_x == manifest_hash_y:
            print("    [WARN] Index hashes are the same - test may be invalid")
        
        # Load with pin to X (should get X, not Y)
        print("\n[3] Loading with pin to X...")
        loader = RagIndexLoader(
            pinned_manifest_hash=manifest_hash_x,
            build_dir=build_dir,
        )
        loader.load()
        
        loaded_hash = loader.get_manifest_hash()
        identity = loader.get_identity()
        
        print(f"    Loaded manifest hash: {loaded_hash[:16]}...")
        print(f"    Loaded version: {identity.index_version}")
        print(f"    Loaded chunks: {identity.total_chunks}")
        
        if loaded_hash == manifest_hash_x:
            print("    [OK] Pinned to X, loaded X")
        else:
            print(f"    [FAIL] Expected X ({manifest_hash_x[:16]}), got ({loaded_hash[:16]})")
            return False
        
        # Verify it's actually version v001, not v002
        if identity.index_version == "v001":
            print("    [OK] Correct version (v001) loaded")
        else:
            print(f"    [FAIL] Expected v001, got {identity.index_version}")
            return False
        
        # Verify chunk count matches X (10), not Y (15)
        if identity.total_chunks == 10:
            print("    [OK] Correct chunk count (10) loaded")
        else:
            print(f"    [FAIL] Expected 10 chunks, got {identity.total_chunks}")
            return False
        
        print("\n" + "-" * 70)
        print("[PASS] TEST H: Pin respected - replay uses pinned version!")
        print("-" * 70)
        return True


def test_i_rollback_works():
    """
    Test I: Rollback Works
    
    Verifies:
    - Build versions X and Y
    - Mark Y as "bad" (simulate by not using it)
    - Switch default to X
    - RAG still works with X
    """
    print("\n" + "=" * 70)
    print("TEST I: ROLLBACK WORKS")
    print("=" * 70)
    
    with tempfile.TemporaryDirectory() as temp_dir:
        build_dir = Path(temp_dir)
        
        # Build index X (older, "good" version)
        print("\n[1] Building index X (older, good version)...")
        chunks_x = create_test_chunks(10, domain="hospital")
        
        builder_x = FaissIndexBuilder(
            domain="hospital",
            glossary_version="test-v1",
            index_version="v001",
            build_dir=build_dir,
        )
        
        manifest_hash_x = builder_x.build(chunks_x)
        print(f"    Index X manifest hash: {manifest_hash_x[:16]}...")
        
        # Build index Y (newer, "bad" version)
        print("\n[2] Building index Y (newer, bad version)...")
        chunks_y = create_test_chunks(5, domain="hospital")  # Fewer chunks (simulating issue)
        
        builder_y = FaissIndexBuilder(
            domain="hospital",
            glossary_version="test-v1",
            index_version="v002",
            build_dir=build_dir,
        )
        
        manifest_hash_y = builder_y.build(chunks_y)
        print(f"    Index Y manifest hash: {manifest_hash_y[:16]}...")
        
        # Simulate "rollback" by loading with X's hash
        print("\n[3] Simulating rollback to X...")
        loader = RagIndexLoader(
            pinned_manifest_hash=manifest_hash_x,
            build_dir=build_dir,
        )
        loader.load()
        
        identity = loader.get_identity()
        print(f"    Loaded version: {identity.index_version}")
        print(f"    Loaded chunks: {identity.total_chunks}")
        
        # Verify rollback worked
        if identity.index_version == "v001" and identity.total_chunks == 10:
            print("    [OK] Successfully rolled back to v001 with 10 chunks")
        else:
            print("    [FAIL] Rollback did not work correctly")
            return False
        
        # Verify RAG functionality still works
        print("\n[4] Verifying RAG functionality with rolled-back index...")
        try:
            # Note: We can't do a full search without the embedding model,
            # but we can verify the index is loaded and accessible
            if loader.is_loaded() and loader._index is not None:
                print(f"    [OK] Index is loaded and accessible")
                print(f"    [OK] Index has {loader._index.ntotal} vectors")
            else:
                print("    [FAIL] Index not properly loaded")
                return False
        except Exception as e:
            print(f"    [FAIL] Error accessing index: {e}")
            return False
        
        print("\n" + "-" * 70)
        print("[PASS] TEST I: Rollback works - can switch to older index!")
        print("-" * 70)
        return True


def test_manifest_verification_failure():
    """
    Additional test: Manifest verification catches tampering.
    """
    print("\n" + "=" * 70)
    print("TEST: MANIFEST VERIFICATION CATCHES TAMPERING")
    print("=" * 70)
    
    with tempfile.TemporaryDirectory() as temp_dir:
        build_dir = Path(temp_dir)
        
        # Build index
        print("\n[1] Building test index...")
        chunks = create_test_chunks(10, domain="hospital")
        
        builder = FaissIndexBuilder(
            domain="hospital",
            glossary_version="test-v1",
            index_version="v001",
            build_dir=build_dir,
        )
        
        manifest_hash = builder.build(chunks)
        
        # Tamper with manifest
        print("\n[2] Tampering with manifest...")
        output_dir = build_dir / "hospital" / "test-v1" / "v001"
        manifest_path = output_dir / "manifest.json"
        
        with open(manifest_path, "r") as f:
            manifest = json.load(f)
        
        # Change something
        manifest["tampered"] = True
        
        with open(manifest_path, "w") as f:
            json.dump(manifest, f)
        
        print("    Added 'tampered' field to manifest")
        
        # Try to load with original hash (should fail)
        print("\n[3] Attempting to load with original hash (should fail)...")
        try:
            loader = RagIndexLoader(
                pinned_manifest_hash=manifest_hash,  # Original hash
                build_dir=build_dir,
            )
            loader.load()
            print("    [FAIL] Should have raised an error")
            return False
        except ManifestVerificationError as e:
            print(f"    [OK] Caught tampering (verification error): {e}")
        except IndexNotFoundError as e:
            # This is also valid - tampered manifest has different hash so it's not found
            print(f"    [OK] Caught tampering (index not found): {e}")
        except Exception as e:
            print(f"    [FAIL] Unexpected error: {e}")
            return False
        
        print("\n" + "-" * 70)
        print("[PASS] Manifest verification catches tampering!")
        print("-" * 70)
        return True


def main():
    print("\n" + "=" * 70)
    print("STEP 4 FAISS PACKAGING ACCEPTANCE TESTS")
    print("=" * 70)
    print(f"Time: {datetime.now(timezone.utc).isoformat()}")
    
    results = []
    
    # Run tests
    results.append(("Test G: Manifest Integrity", test_g_manifest_integrity()))
    results.append(("Test H: Pin Respected", test_h_pin_respected()))
    results.append(("Test I: Rollback Works", test_i_rollback_works()))
    results.append(("Test: Tampering Detection", test_manifest_verification_failure()))
    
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
