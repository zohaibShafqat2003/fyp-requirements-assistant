# -*- coding: utf-8 -*-
"""
Phase 3 Verification Script

Verifies trace persistence triple-write pattern:
1. Database (queryable)
2. JSONL file (forensic log)
3. SSE streaming (via store.py - manual verification)
"""
from pathlib import Path
from db.session import SessionLocal
from db.models import RunDB, TraceEventDB
import json


def verify_phase3(session_id: str):
    """Verify Phase 3 trace persistence for a completed run."""
    print(f"\n{'='*60}")
    print(f"Phase 3 Verification for session: {session_id[:8]}...")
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
        
        # 2. Check trace events in DB
        trace_count = db.query(TraceEventDB).filter_by(run_id=run.id).count()
        print(f"\n✅ Database trace events: {trace_count}")
        
        if trace_count > 0:
            events = db.query(TraceEventDB).filter_by(run_id=run.id).order_by(TraceEventDB.idx).all()
            print(f"   First 3 events:")
            for e in events[:3]:
                print(f"      [{e.idx}] {e.agent}:{e.type}")
        
        # 3. Check JSONL file
        # __file__ is in apps/api/db/, so parent.parent.parent goes to workspace root
        workspace_root = Path(__file__).parent.parent.parent.parent
        jsonl_path = workspace_root / "data" / "traces" / f"{run.id}.trace.jsonl"
        
        if jsonl_path.exists():
            file_size = jsonl_path.stat().st_size
            line_count = sum(1 for _ in open(jsonl_path, 'r', encoding='utf-8'))
            print(f"\n✅ JSONL file exists:")
            print(f"   Path: {jsonl_path.name}")
            print(f"   Size: {file_size:,} bytes")
            print(f"   Lines: {line_count}")
            
            # Verify JSONL format
            with open(jsonl_path, 'r', encoding='utf-8') as f:
                first_line = f.readline()
                event = json.loads(first_line)
                print(f"   First event: {event['agent']}:{event['type']}")
        else:
            print(f"\n❌ JSONL file not found: {jsonl_path}")
        
        # 4. Summary
        print(f"\n{'='*60}")
        print("Phase 3 Status Summary:")
        print(f"  ✅ Database persistence: {trace_count} events")
        print(f"  {'✅' if jsonl_path.exists() else '❌'} JSONL persistence: {line_count if jsonl_path.exists() else 0} lines")
        print(f"  ⚠️  SSE streaming: Verify manually via /trace/{{session_id}}/stream")
        print(f"{'='*60}\n")
        
    finally:
        db.close()


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python -m db._verify_phase3 <session_id>")
        print("\nExample:")
        print("  python -m db._verify_phase3 10e5d96d-1797-4c56-a9d6-455ec6c00b95")
        sys.exit(1)
    
    verify_phase3(sys.argv[1])
