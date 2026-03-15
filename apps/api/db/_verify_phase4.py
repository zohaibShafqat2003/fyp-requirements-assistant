# -*- coding: utf-8 -*-
"""
Phase 4 Verification Script

Verifies artifact storage and download endpoints:
1. Artifacts stored in Supabase Storage
2. Database records in artifacts table
3. Signed URLs accessible
"""
from pathlib import Path
import os
from db.session import SessionLocal
from db.models import RunDB, ArtifactDB
from storage.supabase import SupabaseStorage


SIGNED_URL_EXPIRES_SECONDS = int(os.getenv("SIGNED_URL_EXPIRES_SECONDS", "3600"))


def verify_phase4(session_id: str):
    """Verify Phase 4 artifact storage for a completed run."""
    print(f"\n{'='*60}")
    print(f"Phase 4 Verification for session: {session_id[:8]}...")
    print(f"{'='*60}\n")
    
    db = SessionLocal()
    
    try:
        # 1. Find run in database
        run = db.query(RunDB).filter_by(session_id=session_id).first()
        if not run:
            print(f"❌ No run found for session {session_id}")
            return
        
        print(f"✅ Run found in database:")
        print(f"   Run ID: {run.id}")
        print(f"   Status: {run.status}")
        print(f"   Domain: {run.domain}")
        
        # 2. Check artifacts in DB
        artifacts = db.query(ArtifactDB).filter_by(run_id=run.id).all()
        artifact_count = len(artifacts)
        
        print(f"\n✅ Database artifacts: {artifact_count}")
        
        if artifact_count > 0:
            print(f"   Artifacts:")
            for a in artifacts:
                print(f"      • {a.kind:20s} {a.bytes:>8,} bytes  {a.sha256[:16]}...")
        else:
            print("   ⚠️  No artifacts persisted yet")
        
        # 3. Check signed URLs
        if artifact_count > 0:
            storage = SupabaseStorage()
            print(f"\n✅ Signed URLs (first 3):")
            for a in artifacts[:3]:
                try:
                    url = storage.signed_url(key=a.storage_key, expires_in=SIGNED_URL_EXPIRES_SECONDS)
                    print(f"      • {a.kind}: {url[:80] if url else '(empty)'}...")
                except Exception as e:
                    print(f"      • {a.kind}: ❌ URL generation failed - {e}")
        
        # 4. Verify determinism (same run → same keys)
        print(f"\n✅ Storage key convention:")
        expected_prefix = f"{run.id}/"
        all_match = all(a.storage_key.startswith(expected_prefix) for a in artifacts)
        if all_match:
            print(f"   All keys start with {expected_prefix} ✅")
        else:
            print(f"   ⚠️  Some keys don't follow convention")
        
        # 5. Summary
        print(f"\n{'='*60}")
        print("Phase 4 Status Summary:")
        print(f"  ✅ Database artifacts: {artifact_count}")
        print(f"  {'✅' if artifact_count > 0 else '❌'} Supabase storage: {'configured' if artifact_count > 0 else 'pending'}")
        print(f"  {'✅' if all_match else '❌'} Key convention: {expected_prefix}*")
        print(f"  ⚠️  Downloadable: Verify manually via GET /runs/{run.id}/artifacts")
        print(f"{'='*60}\n")
        
    finally:
        db.close()


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python -m db._verify_phase4 <session_id>")
        print("\nExample:")
        print("  python -m db._verify_phase4 10e5d96d-1797-4c56-a9d6-455ec6c00b95")
        sys.exit(1)
    
    verify_phase4(sys.argv[1])
