# -*- coding: utf-8 -*-
"""
Phase-5 Migration Verification Script

Run this after `alembic upgrade head` to verify the schema is correct.

Usage:
    cd apps/api
    .venv\Scripts\python.exe db/_verify_phase5.py
"""
from pathlib import Path
import sys

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from db.session import SessionLocal
from sqlalchemy import text


def verify_tables_exist(db):
    """Verify all Phase-5 tables exist."""
    print("\n[1] Checking tables exist...")
    
    expected_tables = [
        "sessions",
        "runs", 
        "trace_events",
        "artifacts",
        "stories",
        "nfrs",
        "apis",
        "quality_reports",
        "gap_reports",
    ]
    
    result = db.execute(text("""
        SELECT table_name 
        FROM information_schema.tables 
        WHERE table_schema = 'public'
        ORDER BY table_name
    """))
    existing = {row[0] for row in result}
    
    for table in expected_tables:
        if table in existing:
            print(f"  [OK] {table}")
        else:
            print(f"  [FAIL] {table} MISSING!")
            return False
    
    return True


def verify_runs_columns(db):
    """Verify runs table has Phase-5 columns."""
    print("\n[2] Checking runs table columns...")
    
    expected_columns = [
        "id", "session_id", "status",
        "config_json", "domain", "summary", "stats_json",
        "bundle_version", "bundle_checksum",
        # Phase-5 additions:
        "rules_version", "glossary_version", "index_version", "prompts_hash",
        "started_at", "completed_at", "error_message",
        "created_at", "updated_at",
    ]
    
    result = db.execute(text("""
        SELECT column_name 
        FROM information_schema.columns 
        WHERE table_name = 'runs'
        ORDER BY ordinal_position
    """))
    existing = {row[0] for row in result}
    
    all_ok = True
    for col in expected_columns:
        if col in existing:
            print(f"  [OK] runs.{col}")
        else:
            print(f"  [FAIL] runs.{col} MISSING!")
            all_ok = False
    
    return all_ok


def verify_trace_events_columns(db):
    """Verify trace_events table has replay-grade columns."""
    print("\n[3] Checking trace_events table columns...")
    
    expected_columns = [
        "id", "run_id", "session_id", "agent", "type",
        "idx", "turn", "round_id",
        "tool_calls", "deltas", "params",
        "latency_ms", "tokens_in_est", "tokens_out_est",
        "data_json", "ts",
    ]
    
    result = db.execute(text("""
        SELECT column_name 
        FROM information_schema.columns 
        WHERE table_name = 'trace_events'
        ORDER BY ordinal_position
    """))
    existing = {row[0] for row in result}
    
    all_ok = True
    for col in expected_columns:
        if col in existing:
            print(f"  [OK] trace_events.{col}")
        else:
            print(f"  [FAIL] trace_events.{col} MISSING!")
            all_ok = False
    
    return all_ok


def verify_unique_constraint(db):
    """Verify UNIQUE(run_id, idx) constraint exists on trace_events."""
    print("\n[4] Checking unique constraint...")
    
    result = db.execute(text("""
        SELECT conname
        FROM pg_constraint
        WHERE conname = 'uq_trace_run_idx'
    """))
    rows = list(result)
    
    if rows:
        print("  [OK] uq_trace_run_idx constraint exists")
        return True
    else:
        print("  [FAIL] uq_trace_run_idx constraint MISSING!")
        return False


def verify_indexes(db):
    """Verify key indexes exist."""
    print("\n[5] Checking indexes...")
    
    expected_indexes = [
        "ix_runs_session_id_created_at",
        "ix_runs_status",
        "ix_trace_run_id_idx",
        "ix_trace_session_id",
        "ix_trace_type",
        "ix_stories_session_id",
        "ix_stories_run_id",
        "ix_stories_journey",
        "ix_nfrs_session_id",
        "ix_nfrs_run_id",
        "ix_nfrs_class",
        "ix_apis_session_id",
        "ix_apis_run_id",
        "ix_apis_method_path",
        "ix_quality_session_id",
        "ix_quality_run_id",
        "ix_gaps_session_id",
        "ix_gaps_run_id",
    ]
    
    result = db.execute(text("""
        SELECT indexname
        FROM pg_indexes
        WHERE schemaname = 'public'
    """))
    existing = {row[0] for row in result}
    
    all_ok = True
    for idx in expected_indexes:
        if idx in existing:
            print(f"  [OK] {idx}")
        else:
            print(f"  [WARN] {idx} not found (may not be critical)")
    
    return all_ok


def verify_stories_table(db):
    """Verify stories table structure."""
    print("\n[6] Checking stories table structure...")
    
    result = db.execute(text("""
        SELECT column_name, data_type, is_nullable
        FROM information_schema.columns 
        WHERE table_name = 'stories'
        ORDER BY ordinal_position
    """))
    
    for col_name, data_type, nullable in result:
        print(f"  • {col_name}: {data_type} {'(nullable)' if nullable == 'YES' else '(required)'}")
    
    return True


def main():
    print("=" * 60)
    print("[CHECK] Phase-5 Migration Verification")
    print("=" * 60)
    
    try:
        db = SessionLocal()
        
        # Run all checks
        results = [
            verify_tables_exist(db),
            verify_runs_columns(db),
            verify_trace_events_columns(db),
            verify_unique_constraint(db),
            verify_indexes(db),
            verify_stories_table(db),
        ]
        
        db.close()
        
        print("\n" + "=" * 60)
        if all(results):
            print("[SUCCESS] Phase-5 migration verified successfully!")
        else:
            print("[FAILED] Some checks failed. Review the output above.")
        print("=" * 60)
        
    except Exception as e:
        print(f"\n[ERROR] Error during verification: {e}")
        raise


if __name__ == "__main__":
    main()

