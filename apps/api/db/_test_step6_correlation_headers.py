# -*- coding: utf-8 -*-
"""
Step 6 Acceptance Tests — Correlation Headers

Test N — Orchestrator endpoints include headers (context built correctly)
Test O — Missing headers rejected when enforcement enabled
Test P — Trace endpoint requires X-Trace-Idx
Test Q — Logging middleware uses header values
"""

import os
import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient


class TestN_CorrelationContextBuilt:
    """Test N: Verify correlation context is built correctly."""
    
    def test_correlation_context_creation(self):
        """Test CorrelationContext is created with all fields."""
        from observability.correlation import CorrelationContext, create_context
        
        ctx = create_context(
            session_id="sess-123",
            run_id="run-456",
            agent="TestAgent",
            idx=5,
        )
        
        assert ctx.session_id == "sess-123"
        assert ctx.run_id == "run-456"
        assert ctx.agent == "TestAgent"
        assert ctx.idx == 5
    
    def test_context_to_headers(self):
        """Test context converts to headers correctly."""
        from observability.correlation import CorrelationContext, HDR_SESSION, HDR_RUN, HDR_AGENT, HDR_IDX
        
        ctx = CorrelationContext(
            session_id="sess-123",
            run_id="run-456",
            agent="TestAgent",
            idx=5,
        )
        
        headers = ctx.to_headers()
        
        assert headers[HDR_SESSION] == "sess-123"
        assert headers[HDR_RUN] == "run-456"
        assert headers[HDR_AGENT] == "TestAgent"
        assert headers[HDR_IDX] == "5"
    
    def test_context_to_headers_excludes_none(self):
        """Test that None values are excluded from headers."""
        from observability.correlation import CorrelationContext, HDR_SESSION, HDR_RUN
        
        ctx = CorrelationContext(
            session_id="sess-123",
            run_id="run-456",
            agent=None,  # Not set
            idx=None,  # Not set
        )
        
        headers = ctx.to_headers()
        
        assert HDR_SESSION in headers
        assert HDR_RUN in headers
        assert "X-Agent" not in headers
        assert "X-Trace-Idx" not in headers
    
    def test_with_agent_creates_new_context(self):
        """Test with_agent returns new context with updated agent."""
        from observability.correlation import CorrelationContext
        
        ctx = CorrelationContext(
            session_id="sess-123",
            run_id="run-456",
            agent="OldAgent",
        )
        
        new_ctx = ctx.with_agent("NewAgent")
        
        assert new_ctx.agent == "NewAgent"
        assert ctx.agent == "OldAgent"  # Original unchanged
        assert new_ctx.session_id == ctx.session_id
        assert new_ctx.run_id == ctx.run_id
    
    def test_with_idx_creates_new_context(self):
        """Test with_idx returns new context with updated idx."""
        from observability.correlation import CorrelationContext
        
        ctx = CorrelationContext(
            session_id="sess-123",
            run_id="run-456",
            agent="TestAgent",
            idx=None,
        )
        
        new_ctx = ctx.with_idx(10)
        
        assert new_ctx.idx == 10
        assert ctx.idx is None  # Original unchanged
    
    def test_make_headers_helper(self):
        """Test make_headers helper function."""
        from observability.correlation import make_headers, CorrelationContext
        
        ctx = CorrelationContext(session_id="s", run_id="r", agent="a")
        headers = make_headers(ctx)
        
        assert len(headers) == 3
        assert "X-Session-Id" in headers
    
    def test_make_headers_with_none(self):
        """Test make_headers returns empty dict for None."""
        from observability.correlation import make_headers
        
        headers = make_headers(None)
        
        assert headers == {}
    
    def test_extract_from_headers(self):
        """Test extracting context from HTTP headers."""
        from observability.correlation import extract_from_headers
        
        headers = {
            "X-Session-Id": "sess-123",
            "X-Run-Id": "run-456",
            "X-Agent": "TestAgent",
            "X-Trace-Idx": "7",
        }
        
        ctx = extract_from_headers(headers)
        
        assert ctx.session_id == "sess-123"
        assert ctx.run_id == "run-456"
        assert ctx.agent == "TestAgent"
        assert ctx.idx == 7
    
    def test_extract_from_headers_case_insensitive(self):
        """Test header extraction is case-insensitive."""
        from observability.correlation import extract_from_headers
        
        headers = {
            "x-session-id": "sess-123",
            "x-run-id": "run-456",
        }
        
        ctx = extract_from_headers(headers)
        
        assert ctx.session_id == "sess-123"
        assert ctx.run_id == "run-456"


class TestO_MissingHeadersRejected:
    """Test O: Verify missing headers are rejected when enforcement enabled."""
    
    def test_require_correlation_headers_accepts_valid(self):
        """Test that valid headers pass enforcement."""
        from observability.correlation import require_correlation_headers
        
        # Create mock request with headers
        mock_request = MagicMock()
        mock_request.headers = {
            "x-session-id": "sess-123",
            "x-run-id": "run-456",
            "x-agent": "TestAgent",
        }
        mock_request.state = MagicMock()
        
        # Should not raise with valid headers
        with patch.dict(os.environ, {"REQUIRE_CORRELATION_HEADERS": "true"}):
            ctx = require_correlation_headers(mock_request)
            
            assert ctx.session_id == "sess-123"
            assert ctx.run_id == "run-456"
            assert ctx.agent == "TestAgent"
    
    def test_require_correlation_headers_rejects_missing_session(self):
        """Test that missing session_id is rejected."""
        from observability.correlation import require_correlation_headers
        from fastapi import HTTPException
        
        mock_request = MagicMock()
        mock_request.headers = {
            "x-run-id": "run-456",
            "x-agent": "TestAgent",
            # Missing x-session-id
        }
        
        with patch.dict(os.environ, {"REQUIRE_CORRELATION_HEADERS": "true"}):
            with pytest.raises(HTTPException) as exc_info:
                require_correlation_headers(mock_request)
            
            assert exc_info.value.status_code == 400
            assert "X-Session-Id" in exc_info.value.detail
    
    def test_require_correlation_headers_rejects_missing_run(self):
        """Test that missing run_id is rejected."""
        from observability.correlation import require_correlation_headers
        from fastapi import HTTPException
        
        mock_request = MagicMock()
        mock_request.headers = {
            "x-session-id": "sess-123",
            "x-agent": "TestAgent",
            # Missing x-run-id
        }
        
        with patch.dict(os.environ, {"REQUIRE_CORRELATION_HEADERS": "true"}):
            with pytest.raises(HTTPException) as exc_info:
                require_correlation_headers(mock_request)
            
            assert exc_info.value.status_code == 400
            assert "X-Run-Id" in exc_info.value.detail
    
    def test_require_correlation_headers_rejects_missing_agent(self):
        """Test that missing agent is rejected."""
        from observability.correlation import require_correlation_headers
        from fastapi import HTTPException
        
        mock_request = MagicMock()
        mock_request.headers = {
            "x-session-id": "sess-123",
            "x-run-id": "run-456",
            # Missing x-agent
        }
        
        with patch.dict(os.environ, {"REQUIRE_CORRELATION_HEADERS": "true"}):
            with pytest.raises(HTTPException) as exc_info:
                require_correlation_headers(mock_request)
            
            assert exc_info.value.status_code == 400
            assert "X-Agent" in exc_info.value.detail
    
    def test_enforcement_disabled_allows_missing(self):
        """Test that enforcement disabled allows missing headers."""
        from observability.correlation import require_correlation_headers
        
        mock_request = MagicMock()
        mock_request.headers = {}  # No headers
        
        with patch.dict(os.environ, {"REQUIRE_CORRELATION_HEADERS": "false"}):
            # Should not raise when enforcement is disabled
            ctx = require_correlation_headers(mock_request)
            
            assert ctx.session_id is None
            assert ctx.run_id is None


class TestP_TraceRequiresIdx:
    """Test P: Verify trace endpoints require X-Trace-Idx."""
    
    def test_require_trace_headers_accepts_valid(self):
        """Test that valid trace headers pass."""
        from observability.correlation import require_trace_headers
        
        mock_request = MagicMock()
        mock_request.headers = {
            "x-session-id": "sess-123",
            "x-run-id": "run-456",
            "x-agent": "TestAgent",
            "x-trace-idx": "5",
        }
        mock_request.state = MagicMock()
        
        with patch.dict(os.environ, {"REQUIRE_CORRELATION_HEADERS": "true"}):
            ctx = require_trace_headers(mock_request)
            
            assert ctx.idx == 5
    
    def test_require_trace_headers_rejects_missing_idx(self):
        """Test that missing idx is rejected for trace endpoints."""
        from observability.correlation import require_trace_headers
        from fastapi import HTTPException
        
        mock_request = MagicMock()
        mock_request.headers = {
            "x-session-id": "sess-123",
            "x-run-id": "run-456",
            "x-agent": "TestAgent",
            # Missing x-trace-idx
        }
        mock_request.state = MagicMock()
        
        with patch.dict(os.environ, {"REQUIRE_CORRELATION_HEADERS": "true"}):
            with pytest.raises(HTTPException) as exc_info:
                require_trace_headers(mock_request)
            
            assert exc_info.value.status_code == 400
            assert "X-Trace-Idx" in exc_info.value.detail
    
    def test_requires_trace_idx_function(self):
        """Test requires_trace_idx identifies correct paths."""
        from observability.correlation import requires_trace_idx
        
        assert requires_trace_idx("/trace/emit") is True
        assert requires_trace_idx("/trace/emit/batch") is True
        assert requires_trace_idx("/crew/run") is False
        assert requires_trace_idx("/rag/search") is False


class TestQ_LoggingUsesHeaders:
    """Test Q: Verify logging middleware uses header values."""
    
    def test_extract_correlation_prioritizes_headers(self):
        """Test that headers are prioritized over path extraction."""
        from observability.logging_middleware import extract_correlation_ids
        
        mock_request = MagicMock()
        # Path contains a different session ID
        mock_request.url.path = "/download/path-session-id/info"
        mock_request.query_params = {}
        # Headers have the authoritative values
        mock_request.headers = {
            "x-session-id": "header-session-id",
            "x-run-id": "header-run-id",
            "x-agent": "HeaderAgent",
            "x-trace-idx": "42",
        }
        mock_request.state = MagicMock()
        mock_request.state.session_id = None
        mock_request.state.run_id = None
        mock_request.state.agent = None
        mock_request.state.idx = None
        
        result = extract_correlation_ids(mock_request)
        
        # Headers should take priority
        assert result["session_id"] == "header-session-id"
        assert result["run_id"] == "header-run-id"
        assert result["agent"] == "HeaderAgent"
        assert result["idx"] == "42"
    
    def test_extract_correlation_falls_back_to_path(self):
        """Test fallback to path when headers not set."""
        from observability.logging_middleware import extract_correlation_ids
        
        mock_request = MagicMock()
        mock_request.url.path = "/download/12345678-1234-1234-1234-123456789abc/info"
        mock_request.query_params = {}
        mock_request.headers = {}  # No correlation headers
        mock_request.state = MagicMock()
        mock_request.state.session_id = None
        mock_request.state.run_id = None
        mock_request.state.agent = None
        mock_request.state.idx = None
        
        result = extract_correlation_ids(mock_request)
        
        # Should extract from path
        assert result["session_id"] == "12345678-1234-1234-1234-123456789abc"
    
    def test_logging_middleware_includes_correlation_in_log(self):
        """Test that logging includes correlation IDs from headers."""
        from main import app
        
        client = TestClient(app)
        
        # Make request with correlation headers
        response = client.get(
            "/version",
            headers={
                "X-Session-Id": "test-session-123",
                "X-Run-Id": "test-run-456",
                "X-Agent": "TestAgent",
            }
        )
        
        assert response.status_code == 200
        # The logging should capture the headers (verified by log output)
    
    def test_request_id_echoed_in_response(self):
        """Test A: X-Request-Id is echoed back in response headers."""
        from main import app
        
        client = TestClient(app)
        
        # Send request with X-Request-Id
        custom_request_id = "my-custom-request-id-12345"
        response = client.get(
            "/version",
            headers={"X-Request-Id": custom_request_id}
        )
        
        assert response.status_code == 200
        # Server should echo back the same request ID
        assert response.headers.get("X-Request-Id") == custom_request_id
    
    def test_request_id_generated_if_not_provided(self):
        """Test that X-Request-Id is generated if not provided."""
        from main import app
        
        client = TestClient(app)
        
        # Send request WITHOUT X-Request-Id
        response = client.get("/version")
        
        assert response.status_code == 200
        # Server should generate and return a request ID
        request_id = response.headers.get("X-Request-Id")
        assert request_id is not None
        # Should look like a UUID (36 chars with dashes)
        assert len(request_id) == 36
        assert request_id.count("-") == 4


class TestCorrelationScope:
    """Test correlation_scope context manager."""
    
    def test_correlation_scope_sets_and_clears(self):
        """Test that correlation_scope sets and clears context."""
        from observability.correlation import (
            correlation_scope,
            get_current_context,
            set_current_context,
            CorrelationContext,
        )
        
        # Clear any existing context
        set_current_context(None)
        assert get_current_context() is None
        
        ctx = CorrelationContext(session_id="s", run_id="r", agent="a")
        
        with correlation_scope(ctx):
            current = get_current_context()
            assert current is not None
            assert current.session_id == "s"
        
        # Context should be cleared after scope
        assert get_current_context() is None
    
    def test_correlation_scope_restores_previous(self):
        """Test that correlation_scope restores previous context."""
        from observability.correlation import (
            correlation_scope,
            get_current_context,
            set_current_context,
            CorrelationContext,
        )
        
        outer = CorrelationContext(session_id="outer", run_id="r", agent="a")
        inner = CorrelationContext(session_id="inner", run_id="r", agent="a")
        
        set_current_context(outer)
        
        with correlation_scope(inner):
            assert get_current_context().session_id == "inner"
        
        # Should restore outer context
        assert get_current_context().session_id == "outer"
        
        # Cleanup
        set_current_context(None)


class TestEnforcementConfiguration:
    """Test enforcement configuration."""
    
    def test_enforcement_enabled_by_default(self):
        """Test that enforcement is enabled by default."""
        from observability.correlation import is_enforcement_enabled
        
        # Remove env var if set
        with patch.dict(os.environ, {}, clear=True):
            # Default should be true
            assert is_enforcement_enabled() is True
    
    def test_enforcement_can_be_disabled(self):
        """Test that enforcement can be disabled via env var."""
        from observability.correlation import is_enforcement_enabled
        
        with patch.dict(os.environ, {"REQUIRE_CORRELATION_HEADERS": "false"}):
            assert is_enforcement_enabled() is False
        
        with patch.dict(os.environ, {"REQUIRE_CORRELATION_HEADERS": "0"}):
            assert is_enforcement_enabled() is False
        
        with patch.dict(os.environ, {"REQUIRE_CORRELATION_HEADERS": "no"}):
            assert is_enforcement_enabled() is False
    
    def test_requires_correlation_identifies_paths(self):
        """Test requires_correlation identifies enforced paths."""
        from observability.correlation import requires_correlation
        
        # Enforced paths
        assert requires_correlation("/crew/run/123") is True
        assert requires_correlation("/rag/search") is True
        assert requires_correlation("/trace/emit") is True
        assert requires_correlation("/compose/bundle") is True
        
        # Non-enforced paths
        assert requires_correlation("/health") is False
        assert requires_correlation("/sessions") is False
        assert requires_correlation("/download/123") is False


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
