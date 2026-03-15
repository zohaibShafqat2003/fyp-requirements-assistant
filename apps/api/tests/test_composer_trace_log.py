# -*- coding: utf-8 -*-
"""
Tests for trace_log.py (trace.jsonl generation)
"""

import json
from composer.trace_log import build_trace_jsonl


def test_build_trace_jsonl_basic():
    """Test basic JSONL generation from trace records."""
    records = [
        {
            "idx": 0,
            "ts": "2025-12-15T12:00:00.000Z",
            "agent": "Orchestrator",
            "type": "run_started",
            "data": {"run_id": "test-123"},
        },
        {
            "idx": 1,
            "ts": "2025-12-15T12:00:01.000Z",
            "agent": "DDA",
            "type": "domain_detected",
            "data": {"domain": "hospital", "confidence": 0.95},
        },
        {
            "idx": 2,
            "ts": "2025-12-15T12:00:02.000Z",
            "agent": "Composer",
            "type": "composer_done",
            "data": {"artifact_count": 8},
        },
    ]

    result = build_trace_jsonl(records)
    
    # Should return bytes
    assert isinstance(result, bytes)
    
    # Decode and split by lines
    text = result.decode("utf-8")
    lines = text.strip().split("\n")
    
    # Should have 3 lines (one per record)
    assert len(lines) == 3
    
    # Each line should be valid JSON
    parsed = [json.loads(line) for line in lines]
    
    # Verify content
    assert parsed[0]["agent"] == "Orchestrator"
    assert parsed[0]["type"] == "run_started"
    assert parsed[1]["agent"] == "DDA"
    assert parsed[1]["data"]["domain"] == "hospital"
    assert parsed[2]["agent"] == "Composer"
    assert parsed[2]["data"]["artifact_count"] == 8


def test_build_trace_jsonl_empty():
    """Test JSONL generation with empty records."""
    records = []
    result = build_trace_jsonl(records)
    
    # Should return empty bytes
    assert result == b""


def test_build_trace_jsonl_unicode():
    """Test JSONL generation with Unicode characters."""
    records = [
        {
            "idx": 0,
            "ts": "2025-12-15T12:00:00.000Z",
            "agent": "SystemAnalyst",
            "type": "persona_created",
            "data": {"name": "Dr. José García", "description": "Médico 🩺"},
        },
    ]

    result = build_trace_jsonl(records)
    text = result.decode("utf-8")
    parsed = json.loads(text)
    
    # Unicode should be preserved
    assert "José García" in parsed["data"]["name"]
    assert "🩺" in parsed["data"]["description"]


def test_build_trace_jsonl_deterministic():
    """Test that JSONL generation is deterministic."""
    records = [
        {"idx": 0, "ts": "2025-12-15T12:00:00Z", "agent": "A", "type": "event1", "data": {}},
        {"idx": 1, "ts": "2025-12-15T12:00:01Z", "agent": "B", "type": "event2", "data": {}},
    ]

    result1 = build_trace_jsonl(records)
    result2 = build_trace_jsonl(records)
    
    # Should produce identical output
    assert result1 == result2
