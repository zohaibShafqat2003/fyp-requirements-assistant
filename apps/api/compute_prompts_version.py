# -*- coding: utf-8 -*-
"""
Test script to compute prompts_version hash for v1.

This demonstrates the deterministic hashing of prompts directory.
"""

from pathlib import Path
import sys

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from maf.state.hashing import compute_prompts_version, sha256_hex


def main():
    """Compute and display prompts_version for v1."""
    
    prompts_dir = Path(__file__).parent / "prompts" / "v1"
    
    if not prompts_dir.exists():
        print(f"❌ Prompts directory not found: {prompts_dir}")
        return 1
    
    # List files found
    print("📁 Prompts v1 Directory:")
    print(f"   {prompts_dir}")
    print()
    
    print("📄 Files included in hash:")
    md_files = sorted(prompts_dir.glob("*.md"))
    json_files = sorted(prompts_dir.glob("*.json"))
    all_files = md_files + json_files
    
    for i, file in enumerate(all_files, 1):
        size_kb = file.stat().st_size / 1024
        print(f"   {i}. {file.name} ({size_kb:.1f} KB)")
    
    print()
    
    # Compute version hash
    print("🔐 Computing prompts_version...")
    try:
        version_hash = compute_prompts_version(prompts_dir)
        print(f"   ✅ prompts_version (SHA-256):")
        print(f"   {version_hash}")
        print()
        
        # Show first/last 8 chars for easy reference
        print(f"   Short reference: {version_hash[:8]}...{version_hash[-8:]}")
        
        return 0
        
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return 1


if __name__ == "__main__":
    exit(main())
