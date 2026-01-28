"""Check for schema drift between models and DB."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from db.session import SessionLocal
from sqlalchemy import text

db = SessionLocal()

print("=" * 60)
print("SCHEMA DRIFT CHECK")
print("=" * 60)

# Check sessions table - all columns
print("\n[1] SESSIONS TABLE (all timestamp columns)")
print("-" * 40)
result = db.execute(text("""
    SELECT column_name, data_type, column_default, is_nullable 
    FROM information_schema.columns 
    WHERE table_name = 'sessions' 
    AND table_schema = 'public'
    ORDER BY ordinal_position
"""))
for row in result:
    col, dtype, default, nullable = row
    print(f"  {col}: {dtype}, default={default}, nullable={nullable}")

# Check runs table - all columns
print("\n[2] RUNS TABLE (all timestamp columns)")
print("-" * 40)
result = db.execute(text("""
    SELECT column_name, data_type, column_default, is_nullable 
    FROM information_schema.columns 
    WHERE table_name = 'runs' 
    AND table_schema = 'public'
    ORDER BY ordinal_position
"""))
for row in result:
    col, dtype, default, nullable = row
    print(f"  {col}: {dtype}, default={default}, nullable={nullable}")

db.close()

print("\n" + "=" * 60)
print("Schema drift fixes needed:")
print("  1. sessions.created_at: should have DEFAULT now()")
print("  2. sessions.updated_at: should be NULLABLE")
print("  3. runs.started_at: should have DEFAULT now()")
print("  4. runs.updated_at: should be NULLABLE")
print("=" * 60)
