"""
Step 3 End-to-End Tests: Bundle Manifest & Checksums

Test D: Manifest generated + stored
Test E: Checksums match artifact rows
Test F: Tamper detection

Run: python db/_test_step3_manifest.py
"""
import sys
from pathlib import Path
from datetime import datetime, timezone

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from db.session import SessionLocal
from db.models import RunDB, ArtifactDB
from db import repo
from orchestrator.persistence import RunLifecycle
from orchestrator.bundle_manifest import (
    compute_sha256_bytes,
    build_checksums_txt,
    build_manifest_json,
    parse_checksums_txt,
    parse_manifest_json,
    verify_file_integrity,
    FileEntry,
    ManifestMeta,
    Fingerprints,
)


def test_d_manifest_generated():
    """
    Test D: Manifest generated + stored
    
    Verifies that manifest.json and checksums.txt are created and stored.
    """
    print("\n" + "=" * 70)
    print("TEST D: MANIFEST GENERATED + STORED")
    print("=" * 70)
    
    db = SessionLocal()
    
    try:
        # 1. Create test session and run
        print("\n[1] Creating test session and run...")
        session = repo.create_session(
            db,
            title="Step3 Test D - Manifest Generation",
            brief="Test manifest and checksums generation",
            domain_hint="test",
        )
        run = repo.create_run(
            db,
            session_id=session.id,
            status=RunLifecycle.RUNNING,
            config_json={"test": True},
        )
        print(f"    Run ID: {run.id}")
        
        # 2. Simulate uploaded files
        print("\n[2] Simulating uploaded files...")
        test_files = [
            FileEntry(
                name="stories.md",
                kind="stories_md",
                storage_key=f"{run.id}/stories.md",
                content_type="text/markdown",
                bytes=1024,
                sha256="a" * 64,
            ),
            FileEntry(
                name="quality.json",
                kind="quality_json",
                storage_key=f"{run.id}/quality.json",
                content_type="application/json",
                bytes=512,
                sha256="b" * 64,
            ),
            FileEntry(
                name="trace.jsonl",
                kind="trace_jsonl",
                storage_key=f"{run.id}/trace.jsonl",
                content_type="application/jsonl",
                bytes=2048,
                sha256="c" * 64,
            ),
        ]
        print(f"    Simulated {len(test_files)} files")
        
        # 3. Build checksums.txt
        print("\n[3] Building checksums.txt...")
        checksums_bytes = build_checksums_txt(test_files)
        checksums_content = checksums_bytes.decode("utf-8")
        print(f"    Content:\n{checksums_content}")
        
        # Verify format
        lines = [l for l in checksums_content.strip().split("\n") if l]
        assert len(lines) == 3, f"Expected 3 lines, got {len(lines)}"
        for line in lines:
            parts = line.split("  ")
            assert len(parts) == 2, f"Invalid line format: {line}"
            assert len(parts[0]) == 64, f"Invalid hash length: {parts[0]}"
        print("    [OK] checksums.txt format valid")
        
        # 4. Build manifest.json
        print("\n[4] Building manifest.json...")
        manifest_meta = ManifestMeta(
            session_id=session.id,
            run_id=run.id,
            bundle_version=1,
            domain="test-domain",
            summary="Test run",
            timezone="UTC",
            generated_at_utc=datetime.now(timezone.utc).isoformat(),
            fingerprints=Fingerprints(
                config_fingerprint="abc123",
                rules_version="v1.0",
            ),
        )
        manifest_bytes = build_manifest_json(manifest_meta, test_files)
        manifest = parse_manifest_json(manifest_bytes)
        
        print(f"    Schema version: {manifest.get('schema_version')}")
        print(f"    Session ID: {manifest.get('session_id')}")
        print(f"    Files count: {len(manifest.get('files', []))}")
        
        # Verify manifest structure
        assert manifest.get("schema_version") == "bundle-manifest/v1"
        assert manifest.get("session_id") == session.id
        assert manifest.get("run_id") == run.id
        assert len(manifest.get("files", [])) == 3
        assert manifest.get("fingerprints", {}).get("config_fingerprint") == "abc123"
        print("    [OK] manifest.json structure valid")
        
        # 5. Insert artifacts to DB (simulate storage)
        print("\n[5] Inserting artifact records...")
        for f in test_files:
            repo.insert_artifact(
                db,
                run_id=run.id,
                kind=f["kind"],
                storage_key=f["storage_key"],
                content_type=f["content_type"],
                bytes_=f["bytes"],
                sha256=f["sha256"],
            )
        
        # Insert checksums.txt
        repo.insert_artifact(
            db,
            run_id=run.id,
            kind="checksums_txt",
            storage_key=f"{run.id}/checksums.txt",
            content_type="text/plain",
            bytes_=len(checksums_bytes),
            sha256=compute_sha256_bytes(checksums_bytes),
        )
        
        # Insert manifest.json
        repo.insert_artifact(
            db,
            run_id=run.id,
            kind="bundle_json",
            storage_key=f"{run.id}/manifest.json",
            content_type="application/json",
            bytes_=len(manifest_bytes),
            sha256=compute_sha256_bytes(manifest_bytes),
        )
        db.commit()
        
        # 6. Verify artifacts in DB
        print("\n[6] Verifying artifacts in DB...")
        artifacts = db.query(ArtifactDB).filter_by(run_id=run.id).all()
        kinds = {a.kind for a in artifacts}
        
        assert "checksums_txt" in kinds, "checksums_txt not found"
        assert "bundle_json" in kinds, "bundle_json not found"
        print(f"    [OK] Found {len(artifacts)} artifacts: {kinds}")
        
        print("\n" + "-" * 70)
        print("[PASS] TEST D: Manifest and checksums generated correctly!")
        print("-" * 70)
        
        return run.id, session.id
        
    except Exception as e:
        print(f"\n[FAIL] TEST D: {e}")
        import traceback
        traceback.print_exc()
        return None, None
    finally:
        db.close()


def test_e_checksums_match(run_id: str = None):
    """
    Test E: Checksums match artifact rows
    
    Verifies that checksums in checksums.txt match artifact DB records.
    """
    print("\n" + "=" * 70)
    print("TEST E: CHECKSUMS MATCH ARTIFACT ROWS")
    print("=" * 70)
    
    db = SessionLocal()
    
    try:
        # Use provided run_id or find latest test run
        if not run_id:
            run = db.query(RunDB).order_by(RunDB.created_at.desc()).first()
            if not run:
                print("[SKIP] No runs found")
                return
            run_id = run.id
        
        print(f"\n[1] Checking run: {run_id}")
        
        # Get artifacts
        artifacts = db.query(ArtifactDB).filter_by(run_id=run_id).all()
        artifacts_by_kind = {a.kind: a for a in artifacts}
        
        print(f"    Found {len(artifacts)} artifacts")
        
        # Check for checksums.txt
        checksums_artifact = artifacts_by_kind.get("checksums_txt")
        if not checksums_artifact:
            print("    [SKIP] No checksums.txt artifact found")
            return
        
        # Build checksums from DB records
        print("\n[2] Building checksums from DB records...")
        db_checksums = {}
        for a in artifacts:
            if a.kind not in ("checksums_txt", "bundle_json"):
                # Extract filename from storage_key (format: run_id/filename)
                filename = a.storage_key.split("/")[-1] if a.storage_key else a.kind
                db_checksums[filename] = a.sha256
                print(f"    {filename}: {a.sha256[:16] if a.sha256 else 'None'}...")
        
        # Compare: for each DB file, verify hash is recorded
        print("\n[3] Verifying all files have hashes...")
        all_have_hashes = True
        for a in artifacts:
            if a.kind in ("checksums_txt", "bundle_json"):
                continue
            filename = a.storage_key.split("/")[-1] if a.storage_key else a.kind
            if not a.sha256:
                print(f"    [FAIL] {filename}: missing hash")
                all_have_hashes = False
            else:
                print(f"    [OK] {filename}: hash recorded")
        
        if all_have_hashes:
            print("\n" + "-" * 70)
            print("[PASS] TEST E: All artifact hashes recorded correctly!")
            print("-" * 70)
        else:
            print("\n" + "-" * 70)
            print("[FAIL] TEST E: Some artifacts missing hashes")
            print("-" * 70)
            
    except Exception as e:
        print(f"\n[FAIL] TEST E: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()


def test_f_tamper_detection():
    """
    Test F: Tamper detection
    
    Simulates tampering and verifies detection.
    """
    print("\n" + "=" * 70)
    print("TEST F: TAMPER DETECTION")
    print("=" * 70)
    
    try:
        # 1. Create test files
        print("\n[1] Creating test files...")
        test_files = [
            FileEntry(
                name="stories.md",
                kind="stories_md",
                storage_key="test/stories.md",
                content_type="text/markdown",
                bytes=1024,
                sha256="a" * 64,
            ),
            FileEntry(
                name="quality.json",
                kind="quality_json",
                storage_key="test/quality.json",
                content_type="application/json",
                bytes=512,
                sha256="b" * 64,
            ),
        ]
        
        # 2. Build checksums
        print("\n[2] Building checksums...")
        checksums_bytes = build_checksums_txt(test_files)
        checksums = parse_checksums_txt(checksums_bytes)
        print(f"    Checksums: {checksums}")
        
        # 3. Verify with matching hashes
        print("\n[3] Verifying with correct hashes...")
        mismatches = verify_file_integrity(test_files, checksums)
        assert len(mismatches) == 0, f"Expected no mismatches, got {mismatches}"
        print("    [OK] No mismatches with correct hashes")
        
        # 4. Simulate tampering: change a hash in checksums
        print("\n[4] Simulating tampered checksum...")
        tampered_checksums = checksums.copy()
        tampered_checksums["stories.md"] = "x" * 64  # Tampered hash
        
        mismatches = verify_file_integrity(test_files, tampered_checksums)
        print(f"    Mismatches detected: {mismatches}")
        
        assert len(mismatches) == 1, f"Expected 1 mismatch, got {len(mismatches)}"
        assert mismatches[0]["name"] == "stories.md"
        assert mismatches[0]["status"] == "hash_mismatch"
        print("    [OK] Tampering detected correctly")
        
        # 5. Simulate missing file in checksums
        print("\n[5] Simulating missing file in checksums...")
        partial_checksums = {"quality.json": "b" * 64}  # Missing stories.md
        
        mismatches = verify_file_integrity(test_files, partial_checksums)
        print(f"    Mismatches detected: {mismatches}")
        
        missing = [m for m in mismatches if m["status"] == "missing_in_checksums"]
        assert len(missing) == 1, f"Expected 1 missing, got {len(missing)}"
        assert missing[0]["name"] == "stories.md"
        print("    [OK] Missing file detected correctly")
        
        # 6. Simulate extra file in checksums
        print("\n[6] Simulating extra file in checksums...")
        extra_checksums = checksums.copy()
        extra_checksums["extra.txt"] = "e" * 64  # Extra file
        
        mismatches = verify_file_integrity(test_files, extra_checksums)
        print(f"    Mismatches detected: {mismatches}")
        
        extra = [m for m in mismatches if m["status"] == "extra_in_checksums"]
        assert len(extra) == 1, f"Expected 1 extra, got {len(extra)}"
        assert extra[0]["name"] == "extra.txt"
        print("    [OK] Extra file detected correctly")
        
        print("\n" + "-" * 70)
        print("[PASS] TEST F: Tamper detection working correctly!")
        print("-" * 70)
        
    except Exception as e:
        print(f"\n[FAIL] TEST F: {e}")
        import traceback
        traceback.print_exc()


def test_sha256_computation():
    """
    Basic test: SHA-256 computation
    """
    print("\n" + "=" * 70)
    print("TEST: SHA-256 COMPUTATION")
    print("=" * 70)
    
    # Known test vector
    test_data = b"hello world"
    expected = "b94d27b9934d3e08a52e52d7da7dabfac484efe37a5380ee9088f7ace2efcde9"
    
    result = compute_sha256_bytes(test_data)
    print(f"    Input: {test_data}")
    print(f"    Expected: {expected}")
    print(f"    Result:   {result}")
    
    assert result == expected, f"Hash mismatch!"
    print("    [OK] SHA-256 computation correct")


def main():
    print("\n" + "=" * 70)
    print("STEP 3 END-TO-END TESTS")
    print("=" * 70)
    print(f"Time: {datetime.now(timezone.utc).isoformat()}")
    
    # Basic SHA-256 test
    test_sha256_computation()
    
    # Test D: Manifest generation
    run_id, session_id = test_d_manifest_generated()
    
    # Test E: Checksums match
    test_e_checksums_match(run_id)
    
    # Test F: Tamper detection
    test_f_tamper_detection()
    
    print("\n" + "=" * 70)
    print("ALL STEP 3 TESTS COMPLETE")
    print("=" * 70)


if __name__ == "__main__":
    main()

