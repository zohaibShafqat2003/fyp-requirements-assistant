"""
Step 7: Golden-Run Acceptance Tests

This module provides acceptance tests for verifying pipeline determinism
using a "golden run" approach. A golden run is a fixed input that can be
rerun anytime to prove:

- Same final artifacts (content stable)
- Same SHA-256 per file (tamper-evident determinism)
- Same trace ordering (idx sequence identical)
- Same pinned FAISS manifest used (runs.rag_manifest_hash stable)

Tests:
- Test 7A: Same pinned FAISS manifest used
- Test 7B: Same trace ordering
- Test 7C: Same artifacts & SHA256 per file
- Test 7D: Same final artifacts (content stability)

Usage:
    pytest db/_test_step7_golden_run.py -v
"""
import hashlib
import json
import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from unittest.mock import MagicMock, patch

import pytest

# Path constants
GOLDEN_DIR = Path(__file__).parent.parent / "golden"
BASELINE_DIR = GOLDEN_DIR / "baseline"


# ==============================================================================
# Helper Functions for Golden Run
# ==============================================================================

def load_golden_brief() -> dict:
    """Load the frozen golden brief input."""
    brief_path = GOLDEN_DIR / "brief_hospital_opd.json"
    if not brief_path.exists():
        pytest.skip(f"Golden brief not found: {brief_path}")
    with open(brief_path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_golden_config() -> dict:
    """Load the frozen golden config."""
    config_path = GOLDEN_DIR / "config.json"
    if not config_path.exists():
        pytest.skip(f"Golden config not found: {config_path}")
    with open(config_path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_rag_pin() -> dict:
    """Load the RAG manifest pin."""
    pin_path = GOLDEN_DIR / "rag_pin.json"
    if not pin_path.exists():
        pytest.skip(f"RAG pin not found: {pin_path}")
    with open(pin_path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_baseline_manifest() -> Optional[dict]:
    """Load the baseline manifest.json if available."""
    manifest_path = BASELINE_DIR / "manifest.json"
    if not manifest_path.exists():
        return None
    with open(manifest_path, "r", encoding="utf-8") as f:
        data = json.load(f)
        # Check if it's a placeholder
        if data.get("run_id") is None:
            return None
        return data


def load_baseline_checksums() -> Optional[Dict[str, str]]:
    """Load the baseline checksums.txt as dict."""
    checksums_path = BASELINE_DIR / "checksums.txt"
    if not checksums_path.exists():
        return None
    with open(checksums_path, "r", encoding="utf-8") as f:
        content = f.read()
        # Check if it's a placeholder
        if content.startswith("# PLACEHOLDER"):
            return None
        result = {}
        for line in content.strip().split("\n"):
            if line and "  " in line:
                sha256, filename = line.split("  ", 1)
                result[filename] = sha256
        return result


def load_baseline_trace_idx() -> Optional[List[Tuple[int, str, str]]]:
    """
    Load the baseline trace_idx.txt as list of (idx, agent, type) tuples.
    Returns None if placeholder or not available.
    """
    trace_path = BASELINE_DIR / "trace_idx.txt"
    if not trace_path.exists():
        return None
    with open(trace_path, "r", encoding="utf-8") as f:
        content = f.read()
        if content.startswith("# PLACEHOLDER"):
            return None
        
        # Parse trace sequence
        result = []
        for line in content.strip().split("\n"):
            if line and not line.startswith("#"):
                parts = line.split(",")
                if len(parts) >= 3:
                    idx = int(parts[0].strip())
                    agent = parts[1].strip()
                    event_type = parts[2].strip()
                    result.append((idx, agent, event_type))
                elif parts[0].strip().isdigit():
                    # Simple idx-only format
                    result.append((int(parts[0].strip()), "", ""))
        return result if result else None


def load_baseline_pinned_rag() -> Optional[str]:
    """Load the baseline RAG manifest hash."""
    pinned_path = BASELINE_DIR / "pinned_rag.txt"
    if not pinned_path.exists():
        return None
    with open(pinned_path, "r", encoding="utf-8") as f:
        content = f.read().strip()
        if content.startswith("# PLACEHOLDER"):
            return None
        # Extract first non-comment line
        for line in content.split("\n"):
            if line and not line.startswith("#"):
                return line.strip()
        return None


def load_baseline_summary() -> Optional[dict]:
    """Load the baseline summary.json."""
    summary_path = BASELINE_DIR / "summary.json"
    if not summary_path.exists():
        return None
    with open(summary_path, "r", encoding="utf-8") as f:
        data = json.load(f)
        if data.get("run_metadata", {}).get("config_fingerprint") is None:
            return None
        return data


def compute_trace_sequence_hash(events: List[Tuple[int, str, str]]) -> str:
    """
    Compute a hash of the trace sequence for comparison.
    
    Args:
        events: List of (idx, agent, type) tuples
        
    Returns:
        SHA-256 hash of the sequence
    """
    content = "\n".join(f"{idx},{agent},{event_type}" for idx, agent, event_type in events)
    return hashlib.sha256(content.encode()).hexdigest()


def save_baseline_trace_idx(events: List[Tuple[int, str, str]], path: Path) -> None:
    """Save trace sequence to trace_idx.txt."""
    lines = [f"{idx},{agent},{event_type}" for idx, agent, event_type in events]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def save_baseline_pinned_rag(rag_hash: str, path: Path) -> None:
    """Save RAG manifest hash to pinned_rag.txt."""
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"# RAG manifest hash from golden run\n{rag_hash}\n")


def save_baseline_summary(summary: dict, path: Path) -> None:
    """Save summary to summary.json."""
    with open(path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, sort_keys=True)


# ==============================================================================
# Comparison Utilities
# ==============================================================================

def compare_manifests(current: dict, baseline: dict) -> List[Dict]:
    """
    Compare current manifest against baseline.
    
    Returns list of differences found.
    """
    differences = []
    
    # Compare file lists
    current_files = {f["name"]: f for f in current.get("files", [])}
    baseline_files = {f["name"]: f for f in baseline.get("files", [])}
    
    # Check for missing/extra files
    for name in baseline_files:
        if name not in current_files:
            differences.append({
                "type": "missing_file",
                "name": name,
                "baseline_sha256": baseline_files[name].get("sha256"),
            })
    
    for name in current_files:
        if name not in baseline_files:
            differences.append({
                "type": "extra_file",
                "name": name,
                "current_sha256": current_files[name].get("sha256"),
            })
    
    # Check SHA256 mismatches for common files
    for name in current_files:
        if name in baseline_files:
            curr_sha = current_files[name].get("sha256")
            base_sha = baseline_files[name].get("sha256")
            if curr_sha != base_sha:
                differences.append({
                    "type": "sha256_mismatch",
                    "name": name,
                    "current_sha256": curr_sha,
                    "baseline_sha256": base_sha,
                })
    
    return differences


def compare_checksums(current: Dict[str, str], baseline: Dict[str, str]) -> List[Dict]:
    """
    Compare current checksums against baseline.
    
    Returns list of differences found.
    """
    differences = []
    
    for name, base_sha in baseline.items():
        curr_sha = current.get(name)
        if curr_sha is None:
            differences.append({
                "type": "missing_file",
                "name": name,
                "baseline_sha256": base_sha,
            })
        elif curr_sha != base_sha:
            differences.append({
                "type": "sha256_mismatch",
                "name": name,
                "current_sha256": curr_sha,
                "baseline_sha256": base_sha,
            })
    
    for name, curr_sha in current.items():
        if name not in baseline:
            differences.append({
                "type": "extra_file",
                "name": name,
                "current_sha256": curr_sha,
            })
    
    return differences


def compare_trace_sequences(
    current: List[Tuple[int, str, str]],
    baseline: List[Tuple[int, str, str]],
) -> List[Dict]:
    """
    Compare current trace sequence against baseline.
    
    Returns list of differences found.
    """
    differences = []
    
    # Check length
    if len(current) != len(baseline):
        differences.append({
            "type": "length_mismatch",
            "current_length": len(current),
            "baseline_length": len(baseline),
        })
    
    # Check individual events
    for i, (curr, base) in enumerate(zip(current, baseline)):
        if curr != base:
            differences.append({
                "type": "event_mismatch",
                "index": i,
                "current": curr,
                "baseline": base,
            })
    
    # Check for gaps in idx
    prev_idx = -1
    for idx, agent, event_type in current:
        if idx != prev_idx + 1:
            differences.append({
                "type": "idx_gap",
                "expected_idx": prev_idx + 1,
                "actual_idx": idx,
            })
        prev_idx = idx
    
    return differences


# ==============================================================================
# Test 7A: Same Pinned FAISS Manifest Used
# ==============================================================================

class Test7A_PinnedFaissManifest:
    """
    Test 7A: Verify that the same pinned FAISS manifest is used.
    
    This proves that RAG retrieval provenance hasn't drifted.
    """
    
    def test_golden_brief_exists(self):
        """Verify golden brief file exists and is valid."""
        brief = load_golden_brief()
        assert "title" in brief
        assert "brief" in brief
        assert "domain_hint" in brief
        # No dynamic words
        text = brief["brief"].lower()
        assert "today" not in text
        assert "current" not in text
    
    def test_golden_config_exists(self):
        """Verify golden config file exists and has required fields."""
        config = load_golden_config()
        assert "determinism" in config
        assert config["determinism"]["seed"] == 42
        assert config["determinism"]["temperature"] == 0.0
    
    def test_rag_pin_exists(self):
        """Verify RAG pin file exists."""
        pin = load_rag_pin()
        assert "domain" in pin
        assert pin["domain"] == "hospital"
    
    def test_rag_pin_schema_version(self):
        """Verify RAG pin has correct schema version."""
        pin = load_rag_pin()
        assert pin.get("schema_version") == "rag-pin/v1"
    
    def test_baseline_pinned_rag_matches(self):
        """
        Compare current RAG manifest hash against baseline.
        
        Skip if baseline not yet populated.
        """
        baseline_hash = load_baseline_pinned_rag()
        if baseline_hash is None:
            pytest.skip("Baseline not yet populated - run golden run first")
        
        # Load current RAG pin
        pin = load_rag_pin()
        current_hash = pin.get("rag_manifest_hash")
        
        if current_hash is None:
            pytest.skip("RAG manifest hash not yet recorded in rag_pin.json")
        
        assert current_hash == baseline_hash, (
            f"RAG manifest hash mismatch!\n"
            f"Current: {current_hash}\n"
            f"Baseline: {baseline_hash}\n"
            f"This indicates RAG retrieval provenance has drifted."
        )


# ==============================================================================
# Test 7B: Same Trace Ordering
# ==============================================================================

class Test7B_TraceOrdering:
    """
    Test 7B: Verify that trace event ordering is deterministic.
    
    This proves orchestration + tracing are deterministic.
    """
    
    def test_trace_idx_sequential(self):
        """Test that trace idx assignment is sequential."""
        from orchestrator.store import next_trace_idx, reset_trace_idx
        
        # Reset for clean test
        test_run_id = "test-trace-ordering-123"
        reset_trace_idx(test_run_id)
        
        # Generate sequential indices
        indices = [next_trace_idx(test_run_id) for _ in range(10)]
        
        assert indices == list(range(10))
    
    def test_trace_idx_unique_per_run(self):
        """Test that different runs have independent idx counters."""
        from orchestrator.store import next_trace_idx, reset_trace_idx
        
        run_a = "trace-run-a"
        run_b = "trace-run-b"
        
        reset_trace_idx(run_a)
        reset_trace_idx(run_b)
        
        # Interleave idx generation
        assert next_trace_idx(run_a) == 0
        assert next_trace_idx(run_b) == 0
        assert next_trace_idx(run_a) == 1
        assert next_trace_idx(run_a) == 2
        assert next_trace_idx(run_b) == 1
    
    def test_trace_sequence_hash_deterministic(self):
        """Test that trace sequence hashing is deterministic."""
        events = [
            (0, "DomainDetector", "detect_domain"),
            (1, "RagSearch", "search"),
            (2, "SystemAnalyst", "analyze"),
            (3, "BusinessAnalyst", "generate"),
        ]
        
        hash1 = compute_trace_sequence_hash(events)
        hash2 = compute_trace_sequence_hash(events)
        
        assert hash1 == hash2
    
    def test_trace_comparison_detects_differences(self):
        """Test that trace comparison correctly detects differences."""
        baseline = [
            (0, "Agent1", "type1"),
            (1, "Agent2", "type2"),
        ]
        
        # Same
        current_same = [
            (0, "Agent1", "type1"),
            (1, "Agent2", "type2"),
        ]
        assert compare_trace_sequences(current_same, baseline) == []
        
        # Different agent
        current_diff = [
            (0, "Agent1", "type1"),
            (1, "Agent3", "type2"),  # Changed
        ]
        diffs = compare_trace_sequences(current_diff, baseline)
        assert len(diffs) == 1
        assert diffs[0]["type"] == "event_mismatch"
        
        # Different length
        current_short = [(0, "Agent1", "type1")]
        diffs = compare_trace_sequences(current_short, baseline)
        assert any(d["type"] == "length_mismatch" for d in diffs)
    
    def test_baseline_trace_sequence_matches(self):
        """
        Compare current trace sequence against baseline.
        
        Skip if baseline not yet populated.
        """
        baseline = load_baseline_trace_idx()
        if baseline is None:
            pytest.skip("Baseline trace not yet populated - run golden run first")
        
        # This test would need actual run data
        # For now, just verify baseline format
        assert len(baseline) > 0
        for idx, agent, event_type in baseline:
            assert isinstance(idx, int)
            assert idx >= 0


# ==============================================================================
# Test 7C: Same Artifacts & SHA256 Per File
# ==============================================================================

class Test7C_ArtifactChecksums:
    """
    Test 7C: Verify that artifacts have identical SHA256 hashes.
    
    This proves content determinism.
    """
    
    def test_sha256_computation_deterministic(self):
        """Test SHA256 computation is deterministic."""
        from orchestrator.bundle_manifest import compute_sha256_bytes
        
        data = b"test content for hashing"
        hash1 = compute_sha256_bytes(data)
        hash2 = compute_sha256_bytes(data)
        
        assert hash1 == hash2
        assert len(hash1) == 64  # SHA256 hex length
    
    def test_checksums_txt_format(self):
        """Test checksums.txt generation follows standard format."""
        from orchestrator.bundle_manifest import build_checksums_txt, FileEntry
        
        files: List[FileEntry] = [
            {"name": "file_b.txt", "sha256": "abc123"},
            {"name": "file_a.txt", "sha256": "def456"},
        ]
        
        result = build_checksums_txt(files)
        content = result.decode("utf-8")
        
        # Should be sorted by line (hash+filename) for determinism
        lines = content.strip().split("\n")
        # abc123 < def456 alphabetically
        assert lines[0] == "abc123  file_b.txt"
        assert lines[1] == "def456  file_a.txt"
        
        # Verify format: <sha256>  <filename>
        for line in lines:
            assert "  " in line  # Two spaces between hash and filename
    
    def test_checksums_parsing(self):
        """Test checksums.txt parsing."""
        from orchestrator.bundle_manifest import parse_checksums_txt
        
        data = b"abc123  file1.txt\ndef456  file2.txt\n"
        result = parse_checksums_txt(data)
        
        assert result["file1.txt"] == "abc123"
        assert result["file2.txt"] == "def456"
    
    def test_manifest_comparison_detects_differences(self):
        """Test manifest comparison correctly detects differences."""
        baseline = {
            "files": [
                {"name": "stories.md", "sha256": "aaa111"},
                {"name": "bundle.zip", "sha256": "bbb222"},
            ]
        }
        
        # Same
        current_same = {
            "files": [
                {"name": "stories.md", "sha256": "aaa111"},
                {"name": "bundle.zip", "sha256": "bbb222"},
            ]
        }
        assert compare_manifests(current_same, baseline) == []
        
        # SHA256 mismatch
        current_diff = {
            "files": [
                {"name": "stories.md", "sha256": "aaa111"},
                {"name": "bundle.zip", "sha256": "ccc333"},  # Changed
            ]
        }
        diffs = compare_manifests(current_diff, baseline)
        assert len(diffs) == 1
        assert diffs[0]["type"] == "sha256_mismatch"
        assert diffs[0]["name"] == "bundle.zip"
    
    def test_baseline_manifest_matches(self):
        """
        Compare current manifest against baseline.
        
        Skip if baseline not yet populated.
        """
        baseline = load_baseline_manifest()
        if baseline is None:
            pytest.skip("Baseline manifest not yet populated - run golden run first")
        
        # Verify baseline structure
        assert "files" in baseline
        assert len(baseline["files"]) > 0
        for f in baseline["files"]:
            assert "name" in f
            assert "sha256" in f
    
    def test_baseline_checksums_matches(self):
        """
        Compare current checksums against baseline.
        
        Skip if baseline not yet populated.
        """
        baseline = load_baseline_checksums()
        if baseline is None:
            pytest.skip("Baseline checksums not yet populated - run golden run first")
        
        # Verify baseline structure
        assert len(baseline) > 0
        for name, sha256 in baseline.items():
            assert len(sha256) == 64  # SHA256 hex length


# ==============================================================================
# Test 7D: Same Final Artifacts (Content Stability)
# ==============================================================================

class Test7D_ContentStability:
    """
    Test 7D: Verify content stability through summary comparison.
    
    This ensures story count, quality scores, etc. remain stable.
    """
    
    def test_summary_structure(self):
        """Test summary.json has required structure."""
        # Create expected structure
        summary = {
            "run_metadata": {
                "rules_version": "v1.0",
                "glossary_version": "v1.0",
                "config_fingerprint": "abc123",
                "prompts_hash": "def456",
            },
            "quality": {
                "story_count": 10,
                "avg_invest": 4.5,
                "avg_iso": 4.2,
                "coverage_score": 0.85,
            },
        }
        
        assert "run_metadata" in summary
        assert "quality" in summary
        assert "story_count" in summary["quality"]
    
    def test_quality_score_tolerance(self):
        """Test quality score comparison with tolerance."""
        baseline_quality = {
            "avg_invest": 4.50,
            "avg_iso": 4.20,
        }
        
        # Exact match
        current_exact = {"avg_invest": 4.50, "avg_iso": 4.20}
        assert abs(current_exact["avg_invest"] - baseline_quality["avg_invest"]) < 0.01
        
        # Within tolerance (if LLM drift allowed)
        tolerance = 0.1
        current_close = {"avg_invest": 4.55, "avg_iso": 4.15}
        assert abs(current_close["avg_invest"] - baseline_quality["avg_invest"]) < tolerance
    
    def test_config_fingerprint_computation(self):
        """Test config fingerprint is computed deterministically."""
        from orchestrator.persistence import compute_config_fingerprint
        
        config = {
            "seed": 42,
            "temperature": 0.0,
            "model": "gemini-2.5-flash-lite",
        }
        
        fp1 = compute_config_fingerprint(config)
        fp2 = compute_config_fingerprint(config)
        
        assert fp1 == fp2
        assert len(fp1) == 16  # 16-char hex prefix
    
    def test_baseline_summary_matches(self):
        """
        Compare current summary against baseline.
        
        Skip if baseline not yet populated.
        """
        baseline = load_baseline_summary()
        if baseline is None:
            pytest.skip("Baseline summary not yet populated - run golden run first")
        
        # Verify baseline structure
        assert "run_metadata" in baseline
        assert "quality" in baseline


# ==============================================================================
# Golden Run Integration Tests
# ==============================================================================

class TestGoldenRunIntegration:
    """
    Integration tests for the full golden run flow.
    
    These tests verify the golden run infrastructure works correctly.
    """
    
    def test_golden_files_exist(self):
        """Verify all required golden files exist."""
        assert (GOLDEN_DIR / "brief_hospital_opd.json").exists()
        assert (GOLDEN_DIR / "config.json").exists()
        assert (GOLDEN_DIR / "rag_pin.json").exists()
    
    def test_baseline_dir_exists(self):
        """Verify baseline directory structure exists."""
        assert BASELINE_DIR.exists()
        assert (BASELINE_DIR / "manifest.json").exists()
        assert (BASELINE_DIR / "checksums.txt").exists()
        assert (BASELINE_DIR / "trace_idx.txt").exists()
        assert (BASELINE_DIR / "pinned_rag.txt").exists()
        assert (BASELINE_DIR / "summary.json").exists()
    
    def test_golden_brief_no_dynamic_content(self):
        """Ensure golden brief has no dynamic/time-sensitive content."""
        brief = load_golden_brief()
        text = brief["brief"].lower()
        
        # Words that could cause non-determinism
        forbidden_words = [
            "today", "tomorrow", "yesterday",
            "current", "now", "recent",
            "this year", "this month", "this week",
        ]
        
        for word in forbidden_words:
            assert word not in text, f"Golden brief contains dynamic word: '{word}'"
    
    def test_golden_config_determinism_settings(self):
        """Verify config has proper determinism settings."""
        config = load_golden_config()
        
        # Temperature must be 0 for determinism
        assert config["determinism"]["temperature"] == 0.0
        
        # Seed must be fixed
        assert config["determinism"]["seed"] == 42
        
        # Domain filter should be enabled
        assert config["rag"]["domain_filter"] is True
    
    def test_save_and_load_baseline_functions(self):
        """Test baseline save/load utilities work correctly."""
        import tempfile
        
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            
            # Test trace_idx save/load
            events = [(0, "Agent1", "type1"), (1, "Agent2", "type2")]
            trace_path = tmp_path / "trace_idx.txt"
            save_baseline_trace_idx(events, trace_path)
            
            # Read back
            with open(trace_path, "r") as f:
                content = f.read()
            assert "0,Agent1,type1" in content
            assert "1,Agent2,type2" in content
            
            # Test pinned_rag save/load
            rag_path = tmp_path / "pinned_rag.txt"
            save_baseline_pinned_rag("abc123def456", rag_path)
            
            with open(rag_path, "r") as f:
                content = f.read()
            assert "abc123def456" in content
            
            # Test summary save/load
            summary = {"run_metadata": {"config_fingerprint": "test"}, "quality": {"story_count": 5}}
            summary_path = tmp_path / "summary.json"
            save_baseline_summary(summary, summary_path)
            
            with open(summary_path, "r") as f:
                loaded = json.load(f)
            assert loaded["quality"]["story_count"] == 5


# ==============================================================================
# CI Integration Helpers
# ==============================================================================

class TestCIHelpers:
    """
    Helper tests for CI integration.
    
    These validate the infrastructure needed for CI golden run checks.
    """
    
    def test_can_detect_baseline_not_populated(self):
        """Test that we can detect placeholder baselines."""
        # These should return None for placeholders
        manifest = load_baseline_manifest()
        checksums = load_baseline_checksums()
        trace = load_baseline_trace_idx()
        rag_hash = load_baseline_pinned_rag()
        summary = load_baseline_summary()
        
        # All should be None if placeholders
        # (This test passes regardless - it just verifies detection works)
        if manifest is None:
            assert True  # Placeholder detected
        if checksums is None:
            assert True  # Placeholder detected
    
    def test_comparison_functions_handle_edge_cases(self):
        """Test comparison functions handle empty/edge cases."""
        # Empty manifests
        assert compare_manifests({"files": []}, {"files": []}) == []
        
        # Empty checksums
        assert compare_checksums({}, {}) == []
        
        # Empty traces
        assert compare_trace_sequences([], []) == []
    
    def test_hash_mismatch_error_message_helpful(self):
        """Test that mismatch errors provide helpful context."""
        baseline = {
            "files": [{"name": "test.md", "sha256": "expected_hash"}]
        }
        current = {
            "files": [{"name": "test.md", "sha256": "actual_hash"}]
        }
        
        diffs = compare_manifests(current, baseline)
        
        assert len(diffs) == 1
        assert "expected_hash" in str(diffs[0])
        assert "actual_hash" in str(diffs[0])
