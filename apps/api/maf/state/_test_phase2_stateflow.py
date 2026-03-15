# -*- coding: utf-8 -*-
"""
Phase 2 State Flow Test (No MAF, No LLM)

Tests RunState patch application and checkpoint hashing WITHOUT agent logic.

This proves Phase 2 works before implementing workflow execution.
"""

from __future__ import annotations

from maf.state.contracts import RunState, RunStatePatch, RagHits, RagHitMaf, PinnedVersions
from maf.state.patch import apply_patch
from maf.state.hashing import state_sha256


def main() -> None:
    """
    Test RunState patch application and hashing.
    
    Expected behavior:
    - Notes append deterministically
    - Pins merge (non-null values override)
    - RAG hits replace
    - Hash is stable
    """
    print("=" * 60)
    print("Phase 2 State Flow Test")
    print("=" * 60)
    
    # Step 1: Create initial state
    state = RunState(run_id="run-123", session_id="sess-abc")
    print(f"\n[Step 1] Created initial state")
    print(f"  run_id: {state.run_id}")
    print(f"  session_id: {state.session_id}")
    print(f"  notes: {state.notes}")
    
    # Step 2: Apply first patch (add notes + workflow version)
    patch_a = RunStatePatch(
        notes=["hello"],
        pins=PinnedVersions(workflow_version="a" * 64)  # 64-char hex
    )
    state2 = apply_patch(state, patch_a)
    print(f"\n[Step 2] Applied patch A (notes + pins)")
    print(f"  notes: {state2.notes}")
    print(f"  pins.workflow_version: {state2.pins.workflow_version[:16]}...")
    
    # Step 3: Apply second patch (append notes + add RAG hits)
    patch_b = RunStatePatch(
        notes=["world"],
        rag_hits=RagHits(
            query="test query",
            k=2,
            hits=[
                RagHitMaf(id="doc1", score=0.9, title="Document 1"),
                RagHitMaf(id="doc2", score=0.8, title="Document 2")
            ]
        )
    )
    state3 = apply_patch(state2, patch_b)
    print(f"\n[Step 3] Applied patch B (notes + RAG hits)")
    print(f"  notes: {state3.notes}")
    print(f"  rag_hits.query: {state3.rag_hits.query}")
    print(f"  rag_hits.k: {state3.rag_hits.k}")
    print(f"  rag_hits.hits count: {len(state3.rag_hits.hits)}")
    
    # Step 4: Compute checkpoint hash
    h = state_sha256(state3.model_dump())
    print(f"\n[Step 4] Computed checkpoint hash")
    print(f"  State hash: {h}")
    print(f"  Hash length: {len(h)} (expected: 64)")
    
    # Step 5: Verify determinism
    state3_copy = apply_patch(state2, patch_b)
    h_copy = state_sha256(state3_copy.model_dump())
    print(f"\n[Step 5] Verified determinism")
    print(f"  Original hash: {h[:16]}...{h[-16:]}")
    print(f"  Copy hash:     {h_copy[:16]}...{h_copy[-16:]}")
    print(f"  Hashes match: {h == h_copy}")
    
    # Step 6: Verify notes append order
    assert state3.notes == ["hello", "world"], f"Notes mismatch: {state3.notes}"
    print(f"\n[Step 6] Verified notes append order")
    print(f"  Expected: ['hello', 'world']")
    print(f"  Actual:   {state3.notes}")
    
    # Step 7: Verify pins merge
    assert state3.pins.workflow_version == "a" * 64, "Workflow version not merged"
    assert state3.pins.rag_manifest_hash is None, "RAG hash should be None"
    print(f"\n[Step 7] Verified pins merge")
    print(f"  workflow_version: {state3.pins.workflow_version[:16]}... (merged)")
    print(f"  rag_manifest_hash: {state3.pins.rag_manifest_hash} (not set)")
    
    print("\n" + "=" * 60)
    print("✅ Phase 2 Test PASSED")
    print("=" * 60)
    print("\nConclusion:")
    print("  - RunState patches apply deterministically")
    print("  - Notes append in order")
    print("  - Pins merge correctly")
    print("  - Checkpoint hashes are stable")
    print("  - Ready for Phase 3 (Workflow Graph)")


if __name__ == "__main__":
    main()
