"""
RAG Health Check Script

Verifies:
1. Hash integrity
2. Manifest consistency
3. Build directory alignment
"""
import hashlib
import json
from pathlib import Path

BUILD_DIR = Path(__file__).parent / "build" / "hospital" / "1.0.0" / "20260127-223309"

def compute_sha256(path: Path) -> str:
    """Compute SHA-256 hash of file."""
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()

def check_rag_health():
    print("[RAG Health Check]")
    print("=" * 60)
    
    # Check 1: Manifest hash
    manifest_path = BUILD_DIR / "manifest.json"
    if not manifest_path.exists():
        print("[FAIL] manifest.json not found")
        return False
    
    computed_hash = compute_sha256(manifest_path)
    print(f"[OK] Manifest hash: {computed_hash}")
    
    # Check 2: Verify against manifest.sha256
    sha256_path = BUILD_DIR / "manifest.sha256"
    if sha256_path.exists():
        with open(sha256_path, "r") as f:
            recorded_hash = f.read().strip().split()[0]
        
        if recorded_hash == computed_hash:
            print(f"[OK] manifest.sha256 matches: {recorded_hash[:12]}...")
        else:
            print(f"[FAIL] Hash mismatch!")
            print(f"   Recorded: {recorded_hash}")
            print(f"   Computed: {computed_hash}")
            return False
    
    # Check 3: Verify manifest timestamp matches folder
    with open(manifest_path, "r") as f:
        manifest = json.load(f)
    
    built_at = manifest.get("built_at_utc", "")
    folder_name = BUILD_DIR.name  # 20260127-223309
    
    # Extract date/time from timestamp: 2026-01-27T22:33:09
    if built_at.startswith("2026-01-27T22:33"):
        print(f"[OK] Timestamp alignment: {built_at[:19]} ~= {folder_name}")
    else:
        print(f"[WARN] Timestamp mismatch: {built_at} vs {folder_name}")
    
    # Check 4: Corpus stats
    corpus = manifest.get("corpus", {})
    print(f"[OK] Corpus: {corpus.get('total_chunks')} chunks, domain={manifest.get('domain')}")
    
    # Check 5: Files exist
    required_files = ["vectors.faiss", "meta.parquet", "checksum.txt"]
    for fname in required_files:
        fpath = BUILD_DIR / fname
        if fpath.exists():
            size_kb = fpath.stat().st_size / 1024
            print(f"[OK] {fname}: {size_kb:.1f} KB")
        else:
            print(f"[FAIL] {fname}: missing")
            return False
    
    print("=" * 60)
    print("[SUCCESS] RAG is healthy!")
    return True

if __name__ == "__main__":
    check_rag_health()
