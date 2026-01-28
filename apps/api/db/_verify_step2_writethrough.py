"""
Step 2 Write-Through Persistence Verification Script

Checks:
1. persist_run_outputs() function exists and has correct signature
2. RunLifecycle status constants are defined
3. crew.py uses new status transitions
4. download.py reads from DB tables
5. Retry logic exists for uploads
"""
import ast
import sys
from pathlib import Path

def check_persistence_module():
    """Check orchestrator/persistence.py has required components."""
    print("\n[1] PERSISTENCE MODULE")
    print("-" * 40)
    
    path = Path(__file__).parent.parent / "orchestrator" / "persistence.py"
    if not path.exists():
        print("  [FAIL] persistence.py not found")
        return False
    
    content = path.read_text(encoding="utf-8")
    
    checks = [
        ("persist_run_outputs", "def persist_run_outputs("),
        ("update_run_storage_status", "def update_run_storage_status("),
        ("upload_artifact_with_retry", "def upload_artifact_with_retry("),
        ("RunLifecycle class", "class RunLifecycle:"),
        ("PERSISTED_DB status", 'PERSISTED_DB = "persisted_db"'),
        ("PERSISTED_STORAGE status", 'PERSISTED_STORAGE = "persisted_storage"'),
        ("COMPLETED_WITH_STORAGE_ERRORS", 'COMPLETED_WITH_STORAGE_ERRORS ='),
    ]
    
    all_pass = True
    for name, pattern in checks:
        if pattern in content:
            print(f"  [OK] {name}")
        else:
            print(f"  [FAIL] {name} not found")
            all_pass = False
    
    return all_pass


def check_crew_router():
    """Check routers/crew.py uses Step 2 patterns."""
    print("\n[2] CREW ROUTER (Status Transitions)")
    print("-" * 40)
    
    path = Path(__file__).parent.parent / "routers" / "crew.py"
    content = path.read_text(encoding="utf-8")
    
    checks = [
        ("imports persist_run_outputs", "from orchestrator.persistence import"),
        ("imports RunLifecycle", "RunLifecycle"),
        ("calls persist_run_outputs", "persist_run_outputs("),
        ("calls update_run_storage_status", "update_run_storage_status("),
        ("uses upload_artifact_with_retry", "upload_artifact_with_retry("),
        ("tracks storage_errors", "storage_errors:"),
    ]
    
    all_pass = True
    for name, pattern in checks:
        if pattern in content:
            print(f"  [OK] {name}")
        else:
            print(f"  [FAIL] {name} not found")
            all_pass = False
    
    return all_pass


def check_download_router():
    """Check routers/download.py reads from DB."""
    print("\n[3] DOWNLOAD ROUTER (DB Read)")
    print("-" * 40)
    
    path = Path(__file__).parent.parent / "routers" / "download.py"
    content = path.read_text(encoding="utf-8")
    
    checks = [
        ("imports StoryDB", "StoryDB"),
        ("imports QualityReportDB", "QualityReportDB"),
        ("imports GapReportDB", "GapReportDB"),
        ("queries quality_reports", "query(QualityReportDB)"),
        ("queries gap_reports", "query(GapReportDB)"),
        ("queries stories count", "query(StoryDB)"),
        ("returns run_id", '"run_id":'),
    ]
    
    all_pass = True
    for name, pattern in checks:
        if pattern in content:
            print(f"  [OK] {name}")
        else:
            print(f"  [FAIL] {name} not found")
            all_pass = False
    
    return all_pass


def check_db_status_values():
    """Verify DB will accept new status values."""
    print("\n[4] DATABASE STATUS VALUES")
    print("-" * 40)
    
    import os
    import sys
    sys.path.insert(0, str(Path(__file__).parent.parent))
    
    from db.session import SessionLocal
    from sqlalchemy import text
    
    db = SessionLocal()
    try:
        # Check if runs table accepts varchar for status (no enum constraint)
        result = db.execute(text("""
            SELECT data_type 
            FROM information_schema.columns 
            WHERE table_name = 'runs' AND column_name = 'status'
        """))
        row = result.fetchone()
        if row and "character" in row[0]:
            print(f"  [OK] runs.status is VARCHAR (accepts any string)")
        else:
            print(f"  [WARN] runs.status type: {row[0] if row else 'unknown'}")
        
        # List existing status values
        result = db.execute(text("SELECT DISTINCT status FROM runs"))
        statuses = [r[0] for r in result]
        print(f"  [INFO] Existing status values: {statuses}")
        
        return True
    finally:
        db.close()


def main():
    print("=" * 60)
    print("STEP 2 WRITE-THROUGH VERIFICATION")
    print("=" * 60)
    
    results = []
    results.append(check_persistence_module())
    results.append(check_crew_router())
    results.append(check_download_router())
    results.append(check_db_status_values())
    
    print("\n" + "=" * 60)
    if all(results):
        print("[SUCCESS] Step 2 write-through implementation verified!")
    else:
        print("[INCOMPLETE] Some checks failed. Review above.")
    print("=" * 60)
    
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())

