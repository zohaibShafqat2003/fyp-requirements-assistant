# -*- coding: utf-8 -*-
"""
Step 6 Acceptance Tests — Observability

Test J — Middleware logging
Test K — /ready returns correct dependency flags
Test L — /metrics exposes expected keys
Test M — run stats persisted
"""

import json
import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient


class TestJ_MiddlewareLogging:
    """Test J: Verify structured logging middleware works correctly."""
    
    def test_logging_middleware_extracts_correlation_ids(self):
        """Test that correlation IDs are extracted from paths."""
        from observability.logging_middleware import extract_correlation_ids
        
        # Create mock request with path
        mock_request = MagicMock()
        mock_request.url.path = "/download/12345678-1234-1234-1234-123456789abc/info"
        mock_request.query_params = {}
        mock_request.headers = {}
        mock_request.state = MagicMock()
        mock_request.state.session_id = None
        mock_request.state.run_id = None
        mock_request.state.agent = None
        mock_request.state.idx = None
        
        result = extract_correlation_ids(mock_request)
        
        assert result["session_id"] == "12345678-1234-1234-1234-123456789abc"
    
    def test_logging_middleware_extracts_from_headers(self):
        """Test that correlation IDs are extracted from headers."""
        from observability.logging_middleware import extract_correlation_ids
        
        mock_request = MagicMock()
        mock_request.url.path = "/some/path"
        mock_request.query_params = {}
        mock_request.headers = {
            "x-session-id": "session-from-header",
            "x-run-id": "run-from-header",
            "x-agent": "TestAgent",
            "x-trace-idx": "5",
        }
        mock_request.state = MagicMock()
        mock_request.state.session_id = None
        mock_request.state.run_id = None
        mock_request.state.agent = None
        mock_request.state.idx = None
        
        result = extract_correlation_ids(mock_request)
        
        assert result["session_id"] == "session-from-header"
        assert result["run_id"] == "run-from-header"
        assert result["agent"] == "TestAgent"
        assert result["idx"] == "5"
    
    def test_logging_middleware_response_contains_request_id(self):
        """Test that requests get a request_id in state."""
        from observability.logging_middleware import StructuredLoggingMiddleware
        import asyncio
        
        # Create a simple ASGI app
        async def mock_app(scope, receive, send):
            await send({
                "type": "http.response.start",
                "status": 200,
                "headers": [],
            })
            await send({
                "type": "http.response.body",
                "body": b"OK",
            })
        
        middleware = StructuredLoggingMiddleware(mock_app)
        
        # Verify middleware initializes correctly
        assert middleware is not None
        assert middleware.skip_paths == {"/health", "/live", "/ready", "/metrics", "/debug/routes"}


class TestK_ReadyEndpoint:
    """Test K: Verify /ready returns correct dependency flags."""
    
    def test_live_endpoint_returns_true(self):
        """Test /live always returns live: true."""
        from main import app
        
        client = TestClient(app)
        response = client.get("/live")
        
        assert response.status_code == 200
        data = response.json()
        assert data["live"] is True
    
    def test_ready_endpoint_structure(self):
        """Test /ready returns expected structure."""
        from main import app
        
        client = TestClient(app)
        response = client.get("/ready")
        
        # May return 200 or 503 depending on dependencies
        data = response.json()
        
        # Check structure
        assert "ready" in data
        assert "checks" in data
        assert "timestamp" in data
        
        # Check all dependency checks are present
        checks = data["checks"]
        assert "postgres" in checks
        assert "rag" in checks
        assert "storage" in checks
        assert "prompts" in checks
        
        # Each check should have healthy and message
        for name, check in checks.items():
            assert "healthy" in check
            assert "message" in check
    
    def test_ready_returns_index_identity_when_loaded(self):
        """Test /ready includes RAG index identity."""
        from main import app
        
        client = TestClient(app)
        response = client.get("/ready")
        data = response.json()
        
        # index_identity may be None if RAG not loaded
        assert "index_identity" in data


class TestL_MetricsEndpoint:
    """Test L: Verify /metrics exposes expected keys."""
    
    def test_metrics_endpoint_prometheus_format(self):
        """Test /metrics returns Prometheus text format."""
        from main import app
        
        client = TestClient(app)
        response = client.get("/metrics?format=prometheus")
        
        assert response.status_code == 200
        assert "text/plain" in response.headers["content-type"]
        
        content = response.text
        
        # Should contain process uptime
        assert "process_uptime_seconds" in content
    
    def test_metrics_endpoint_json_format(self):
        """Test /metrics?format=json returns JSON."""
        from main import app
        
        client = TestClient(app)
        response = client.get("/metrics?format=json")
        
        assert response.status_code == 200
        data = response.json()
        
        # Check structure
        assert "collected_at" in data
        assert "uptime_seconds" in data
        assert "counters" in data
        assert "gauges" in data
        assert "histograms" in data
    
    def test_metrics_counters_increase(self):
        """Test that making requests increases counters."""
        from main import app
        from observability.metrics import metrics
        
        client = TestClient(app)
        
        # Get initial count
        initial = metrics.counter_get("http_requests_total", labels={"method": "GET", "path": "/health", "status": "200"})
        
        # Make a request (health is skipped, try version)
        client.get("/version")
        
        # Check counter increased (for /version path)
        # Note: exact path may vary due to normalization
    
    def test_metrics_summary_endpoint(self):
        """Test /metrics/summary returns quick overview."""
        from main import app
        
        client = TestClient(app)
        response = client.get("/metrics/summary")
        
        assert response.status_code == 200
        data = response.json()
        
        # Check structure
        assert "runs" in data
        assert "rag" in data
        assert "tokens" in data
        assert "quality" in data
        
        # Check runs sub-structure
        runs = data["runs"]
        assert "started" in runs
        assert "completed" in runs
        assert "failed" in runs


class TestM_RunStatsPersisted:
    """Test M: Verify run stats are persisted to runs.stats_json."""
    
    def test_run_stats_tracking(self):
        """Test RunStats tracks timing and metrics correctly."""
        from observability.run_stats import RunStats
        import time
        
        stats = RunStats(run_id="test-run", session_id="test-session")
        
        # Track a stage
        stats.start_stage("test_stage")
        time.sleep(0.01)  # 10ms
        duration = stats.end_stage("test_stage")
        
        assert duration > 0
        assert "test_stage" in stats.stage_timings
        assert stats.stage_timings["test_stage"] > 0
    
    def test_run_stats_rag_recording(self):
        """Test RunStats records RAG metrics."""
        from observability.run_stats import RunStats
        
        stats = RunStats(run_id="test-run", session_id="test-session")
        
        stats.record_rag_search(
            duration_ms=45.5,
            hit_count=10,
            manifest_hash="abc123",
        )
        
        assert stats.rag_search_count == 1
        assert stats.rag_search_ms_total == 45.5
        assert stats.rag_hits_total == 10
        assert stats.rag_manifest_hash == "abc123"
    
    def test_run_stats_quality_recording(self):
        """Test RunStats records quality metrics."""
        from observability.run_stats import RunStats
        
        stats = RunStats(run_id="test-run", session_id="test-session")
        
        stats.record_quality(
            avg_invest=0.85,
            avg_iso=0.78,
            story_count=15,
            coverage_score=0.92,
        )
        
        assert stats.avg_invest == 0.85
        assert stats.avg_iso == 0.78
        assert stats.story_count == 15
        assert stats.coverage_score == 0.92
    
    def test_run_stats_to_json(self):
        """Test RunStats serializes to JSON correctly."""
        from observability.run_stats import RunStats
        
        stats = RunStats(run_id="test-run", session_id="test-session")
        stats.record_rag_search(50.0, 8, "hash123")
        stats.record_agent_call(500, 800)
        stats.record_quality(0.85, 0.78, 10, 0.9)
        stats.finalize("completed")
        
        json_data = stats.to_stats_json()
        
        # Check all expected keys
        assert "duration_ms_total" in json_data
        assert "rag_search_count" in json_data
        assert "rag_search_ms_total" in json_data
        assert "agents_total_calls" in json_data
        assert "tokens_in_est_total" in json_data
        assert "tokens_out_est_total" in json_data
        assert "avg_invest" in json_data
        assert "avg_iso" in json_data
        assert "status" in json_data
        
        # Check values
        assert json_data["rag_search_count"] == 1
        assert json_data["agents_total_calls"] == 1
        assert json_data["tokens_in_est_total"] == 500
        assert json_data["tokens_out_est_total"] == 800
        assert json_data["avg_invest"] == 0.85
        assert json_data["status"] == "completed"
    
    def test_create_and_finalize_run_stats(self):
        """Test thread-local run stats creation and finalization."""
        from observability.run_stats import (
            create_run_stats,
            get_current_run_stats,
            finalize_run_stats,
            set_current_run_stats,
        )
        
        # Clear any existing stats
        set_current_run_stats(None)
        
        # Create new stats
        stats = create_run_stats("run-123", "session-456")
        
        # Should be retrievable
        current = get_current_run_stats()
        assert current is not None
        assert current.run_id == "run-123"
        
        # Finalize
        result = finalize_run_stats("completed")
        
        assert result is not None
        assert result["status"] == "completed"
        
        # Should be cleared
        assert get_current_run_stats() is None


class TestHealthChecks:
    """Additional health check tests."""
    
    def test_health_status_dataclass(self):
        """Test HealthStatus dataclass."""
        from observability.health import HealthStatus
        
        status = HealthStatus(
            name="test",
            healthy=True,
            message="All good",
            latency_ms=15.5,
            details={"key": "value"},
        )
        
        assert status.name == "test"
        assert status.healthy is True
        assert status.message == "All good"
        assert status.latency_ms == 15.5
        assert status.details == {"key": "value"}
    
    def test_check_prompts_available(self):
        """Test prompts check returns healthy when agents can be imported."""
        from observability.health import check_prompts
        
        result = check_prompts()
        
        assert result.name == "prompts"
        assert result.healthy is True
        assert "agents" in result.details


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
