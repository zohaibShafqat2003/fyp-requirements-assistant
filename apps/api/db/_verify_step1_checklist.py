"""
Step-1 Final Checklist Verification

Verifies all critical requirements from the implementation guide.
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

from db.session import SessionLocal
from sqlalchemy import text


def main():
    db = SessionLocal()
    all_pass = True
    
    print("=" * 70)
    print("STEP-1 FINAL CHECKLIST VERIFICATION")
    print("=" * 70)
    
    # =========================================
    # 1. TRACE_EVENTS COLUMNS
    # =========================================
    print("\n[1] TRACE_EVENTS COLUMNS")
    print("-" * 40)
    
    result = db.execute(text("""
        SELECT column_name, data_type, is_nullable
        FROM information_schema.columns
        WHERE table_name='trace_events'
        ORDER BY ordinal_position
    """))
    
    trace_cols = {row[0]: (row[1], row[2]) for row in result}
    
    # Check idx specifically
    if "idx" in trace_cols:
        dtype, nullable = trace_cols["idx"]
        if dtype == "integer" and nullable == "NO":
            print(f"  [OK] idx: {dtype} (NOT NULL)")
        else:
            print(f"  [FAIL] idx: {dtype} ({nullable}) - should be INT NOT NULL")
            all_pass = False
    else:
        print("  [FAIL] idx column MISSING!")
        all_pass = False
    
    # Check other replay-grade fields
    replay_fields = ["turn", "round_id", "tool_calls", "deltas", "params", 
                     "latency_ms", "tokens_in_est", "tokens_out_est", "session_id"]
    for field in replay_fields:
        if field in trace_cols:
            print(f"  [OK] {field}: {trace_cols[field][0]}")
        else:
            print(f"  [FAIL] {field} MISSING!")
            all_pass = False
    
    # Check MAF graph fields (Phase-5b)
    maf_fields = ["agent_instance_id", "node_id", "parent_node_id", "edge_type"]
    for field in maf_fields:
        if field in trace_cols:
            print(f"  [OK] {field}: {trace_cols[field][0]} (MAF)")
        else:
            print(f"  [WARN] {field} missing (MAF field - optional)")
    
    # =========================================
    # 2. UNIQUE CONSTRAINT
    # =========================================
    print("\n[2] UNIQUE(run_id, idx) CONSTRAINT")
    print("-" * 40)
    
    result = db.execute(text("""
        SELECT conname, contype
        FROM pg_constraint
        WHERE conname = 'uq_trace_run_idx'
    """))
    rows = list(result)
    if rows:
        print(f"  [OK] {rows[0][0]} exists (type=unique)")
    else:
        print("  [FAIL] uq_trace_run_idx NOT FOUND!")
        all_pass = False
    
    # =========================================
    # 3. RUNS COLUMNS
    # =========================================
    print("\n[3] RUNS COLUMNS")
    print("-" * 40)
    
    result = db.execute(text("""
        SELECT column_name
        FROM information_schema.columns
        WHERE table_name='runs'
        ORDER BY column_name
    """))
    runs_cols = {row[0] for row in result}
    
    required_runs_cols = [
        "config_json", "domain", "summary", "stats_json",
        "bundle_version", "bundle_checksum",
        "rules_version", "glossary_version", "index_version", "prompts_hash"
    ]
    
    for col in required_runs_cols:
        if col in runs_cols:
            print(f"  [OK] {col}")
        else:
            print(f"  [FAIL] {col} MISSING!")
            all_pass = False
    
    # Check MAF-ready field (Phase-5b)
    if "config_fingerprint" in runs_cols:
        print(f"  [OK] config_fingerprint (MAF-ready)")
    else:
        print(f"  [WARN] config_fingerprint missing (MAF field - optional)")
    
    # =========================================
    # 4. PHASE-5 TABLES
    # =========================================
    print("\n[4] PHASE-5 TABLES")
    print("-" * 40)
    
    result = db.execute(text("""
        SELECT table_name 
        FROM information_schema.tables 
        WHERE table_schema = 'public'
        ORDER BY table_name
    """))
    tables = {row[0] for row in result}
    
    phase5_tables = ["stories", "nfrs", "apis", "quality_reports", "gap_reports"]
    for t in phase5_tables:
        if t in tables:
            print(f"  [OK] {t}")
        else:
            print(f"  [FAIL] {t} MISSING!")
            all_pass = False
    
    # =========================================
    # 5. FOREIGN KEY CONSTRAINTS
    # =========================================
    print("\n[5] FOREIGN KEY CONSTRAINTS")
    print("-" * 40)
    
    result = db.execute(text("""
        SELECT 
            tc.table_name, 
            kcu.column_name,
            ccu.table_name AS foreign_table_name
        FROM information_schema.table_constraints AS tc 
        JOIN information_schema.key_column_usage AS kcu
            ON tc.constraint_name = kcu.constraint_name
        JOIN information_schema.constraint_column_usage AS ccu
            ON ccu.constraint_name = tc.constraint_name
        WHERE tc.constraint_type = 'FOREIGN KEY'
        AND tc.table_name IN ('trace_events', 'stories', 'nfrs', 'apis', 'quality_reports', 'gap_reports')
        ORDER BY tc.table_name, kcu.column_name
    """))
    
    fks = {}
    for table, col, foreign_table in result:
        key = f"{table}.{col}"
        fks[key] = foreign_table
    
    # Check run_id FKs
    for table in ["trace_events", "stories", "nfrs", "apis", "quality_reports", "gap_reports"]:
        key = f"{table}.run_id"
        if key in fks and fks[key] == "runs":
            print(f"  [OK] {key} -> runs")
        else:
            print(f"  [WARN] {key} FK to runs not found (may be fine)")
    
    # Check session_id FKs for Phase-5 tables
    for table in ["stories", "nfrs", "apis", "quality_reports", "gap_reports"]:
        key = f"{table}.session_id"
        if key in fks and fks[key] == "sessions":
            print(f"  [OK] {key} -> sessions")
        else:
            print(f"  [WARN] {key} FK to sessions not found")
    
    # =========================================
    # 6. INDEXES ON run_id AND session_id
    # =========================================
    print("\n[6] INDEXES ON run_id AND session_id")
    print("-" * 40)
    
    result = db.execute(text("""
        SELECT indexname, tablename
        FROM pg_indexes
        WHERE schemaname = 'public'
        AND (indexname LIKE '%run_id%' OR indexname LIKE '%session_id%')
        ORDER BY tablename, indexname
    """))
    
    for idx_name, table_name in result:
        print(f"  [OK] {table_name}.{idx_name}")
    
    # =========================================
    # 7. API UNIQUE CONSTRAINT (Phase-5b)
    # =========================================
    print("\n[7] API UNIQUE CONSTRAINT (Phase-5b)")
    print("-" * 40)
    
    result = db.execute(text("""
        SELECT conname
        FROM pg_constraint
        WHERE conname = 'uq_apis_run_method_path'
    """))
    rows = list(result)
    if rows:
        print(f"  [OK] {rows[0][0]} exists")
    else:
        print("  [WARN] uq_apis_run_method_path not found (MAF optional)")
    
    # =========================================
    # 8. SCHEMA HARDENING (Phase-5c)
    # =========================================
    print("\n[8] SCHEMA HARDENING (Phase-5c)")
    print("-" * 40)
    
    # Check trace_events.session_id FK
    result = db.execute(text("""
        SELECT conname FROM pg_constraint WHERE conname = 'fk_trace_events_session_id'
    """))
    if list(result):
        print("  [OK] trace_events.session_id FK exists")
    else:
        print("  [WARN] trace_events.session_id FK missing")
    
    # Check artifacts.session_id column
    result = db.execute(text("""
        SELECT column_name FROM information_schema.columns 
        WHERE table_name='artifacts' AND column_name='session_id'
    """))
    if list(result):
        print("  [OK] artifacts.session_id column exists")
    else:
        print("  [WARN] artifacts.session_id column missing")
    
    # Check composite index on trace_events
    result = db.execute(text("""
        SELECT indexname FROM pg_indexes WHERE indexname = 'ix_trace_session_id_ts'
    """))
    if list(result):
        print("  [OK] ix_trace_session_id_ts index exists")
    else:
        print("  [WARN] ix_trace_session_id_ts index missing")
    
    # Check story/nfr unique constraints
    result = db.execute(text("""
        SELECT conname FROM pg_constraint 
        WHERE conname IN ('uq_stories_run_story_id', 'uq_nfrs_run_nfr_id')
    """))
    constraints = [r[0] for r in result]
    if 'uq_stories_run_story_id' in constraints:
        print("  [OK] uq_stories_run_story_id constraint exists")
    else:
        print("  [WARN] uq_stories_run_story_id constraint missing")
    if 'uq_nfrs_run_nfr_id' in constraints:
        print("  [OK] uq_nfrs_run_nfr_id constraint exists")
    else:
        print("  [WARN] uq_nfrs_run_nfr_id constraint missing")
    
    # =========================================
    # SUMMARY
    # =========================================
    print("\n" + "=" * 70)
    if all_pass:
        print("[SUCCESS] All Step-1 requirements verified!")
    else:
        print("[INCOMPLETE] Some requirements are missing. Review above.")
    print("=" * 70)
    
    db.close()
    return all_pass


if __name__ == "__main__":
    main()

