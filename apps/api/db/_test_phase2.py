# -*- coding: utf-8 -*-
"""
Test Phase 2 - Database persistence
"""
from db.session import SessionLocal
from db import repo

def test_phase2():
    print("🧪 Testing Phase 2 - Database Persistence")
    print("-" * 50)
    
    db = SessionLocal()
    
    try:
        # 1. Create session
        print("\n1️⃣ Creating session...")
        session = repo.create_session(
            db,
            title="Test Hospital Management",
            brief="Build a hospital management system",
            domain_hint="healthcare",
        )
        print(f"   ✅ Session created: {session.id}")
        
        # 2. Create run
        print("\n2️⃣ Creating run...")
        run = repo.create_run(
            db,
            session_id=session.id,
            status="running",
            config_json={
                "provider": "gemini",
                "model": "gemini-2.0-flash",
                "temperature": 0.0,
                "seed": 42,
            },
        )
        print(f"   ✅ Run created: {run.id}")
        print(f"   ✅ Status: {run.status}")
        
        # 3. Insert trace event
        print("\n3️⃣ Inserting trace event...")
        trace = repo.insert_trace_event(
            db,
            run_id=run.id,
            idx=0,
            agent="Orchestrator",
            type="domain_detected",
            data_json={"domain": "healthcare", "confidence": 0.95},
        )
        print(f"   ✅ Trace event inserted: idx={trace.idx}, agent={trace.agent}")
        
        # 4. Update run status (Step 2: use persisted_storage for full completion)
        print("\n4️⃣ Updating run status...")
        updated_run = repo.update_run_status(
            db,
            run_id=run.id,
            status="persisted_storage",  # New standardized status (Step 2)
            domain="healthcare",
            summary="Generated 10 user stories",
        )
        print(f"   ✅ Run updated: {updated_run.status}")
        print(f"   ✅ Domain: {updated_run.domain}")
        print(f"   ✅ Summary: {updated_run.summary}")
        
        # 5. Insert artifact
        print("\n5️⃣ Inserting artifact...")
        artifact = repo.insert_artifact(
            db,
            run_id=run.id,
            kind="bundle_zip",
            storage_key=f"exports/{run.id}/bundle.zip",
            content_type="application/zip",
            bytes_=1024,
            sha256="abc123...",
        )
        print(f"   ✅ Artifact inserted: {artifact.kind}")
        
        print("\n" + "=" * 50)
        print("✅ Phase 2 Database Tests PASSED!")
        print("=" * 50)
        
        # Cleanup
        db.delete(artifact)
        db.delete(trace)
        db.delete(run)
        db.delete(session)
        db.commit()
        print("\n🧹 Test data cleaned up")
        
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()

if __name__ == "__main__":
    test_phase2()
