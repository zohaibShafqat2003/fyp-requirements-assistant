"""
SQL Sanity Checks for Phase-5 Migration

Runs the SQL checks specified in the implementation guide:
- Table structures (\d equivalent)
- Determinism constraint verification
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

from db.session import SessionLocal
from sqlalchemy import text


def main():
    db = SessionLocal()
    
    # Check table structures
    tables = ['runs', 'trace_events', 'stories', 'nfrs', 'apis', 'quality_reports', 'gap_reports']
    
    for t in tables:
        print(f"\n=== {t.upper()} ===")
        result = db.execute(text(f"""
            SELECT column_name, data_type, is_nullable
            FROM information_schema.columns 
            WHERE table_name = '{t}'
            ORDER BY ordinal_position
        """))
        for col, dtype, null in result:
            nullable_str = "(nullable)" if null == "YES" else "(NOT NULL)"
            print(f"  {col}: {dtype} {nullable_str}")
    
    # Check determinism constraint
    print("\n=== DETERMINISM CONSTRAINT ===")
    result = db.execute(text("""
        SELECT conname, contype
        FROM pg_constraint
        WHERE conname = 'uq_trace_run_idx'
    """))
    rows = list(result)
    if rows:
        print(f"  [OK] FOUND: {rows[0][0]} (type: {rows[0][1]} = unique)")
    else:
        print("  [FAIL] NOT FOUND!")
    
    # Check all indexes
    print("\n=== INDEXES ===")
    result = db.execute(text("""
        SELECT indexname, tablename
        FROM pg_indexes
        WHERE schemaname = 'public'
        AND indexname LIKE 'ix_%'
        ORDER BY tablename, indexname
    """))
    for idx_name, table_name in result:
        print(f"  {table_name}.{idx_name}")
    
    # Check GIN indexes
    print("\n=== GIN INDEXES ===")
    result = db.execute(text("""
        SELECT indexname, tablename
        FROM pg_indexes
        WHERE schemaname = 'public'
        AND indexname LIKE '%_gin'
        ORDER BY tablename, indexname
    """))
    gin_indexes = list(result)
    if gin_indexes:
        for idx_name, table_name in gin_indexes:
            print(f"  [OK] {table_name}.{idx_name}")
    else:
        print("  (no GIN indexes found)")
    
    db.close()
    print("\n[DONE] SQL sanity checks complete.")


if __name__ == "__main__":
    main()

