# apps/api/tests/test_dda_api.py
"""
Integration tests for L1 DDA API endpoints.

Tests /dda/detect, /dda/prepare, and /sessions/{id}/preview-dda endpoints.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Add apps/api to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def test_dda_detect_endpoint_ok_and_shape():
    """Test POST /dda/detect returns valid DomainPack in envelope."""
    payload = {
        "title": "Hospital Management System",
        "scope": "Patients book appointments with doctors and receive lab test reports and bills.",
        "constraints": [],
        "domain_hint": None,
    }

    resp = client.post("/dda/detect", json=payload)
    assert resp.status_code == 200

    body = resp.json()
    assert body["ok"] is True
    assert body["error"] is None

    data = body["data"]
    assert "domain" in data
    assert "journey" in data
    assert "ontology_ref" in data
    assert "confidence" in data
    assert "evidence" in data
    assert "version" in data
    assert data["domain"].lower().startswith("hospital")


def test_dda_prepare_endpoint_returns_agentkit():
    """Test POST /dda/prepare returns valid AgentKit in envelope."""
    payload = {
        "title": "Hospital Management System",
        "scope": "Patients book appointments with doctors and receive lab test reports and bills.",
        "constraints": [],
        "domain_hint": None,
    }

    resp = client.post("/dda/prepare", json=payload)
    assert resp.status_code == 200

    body = resp.json()
    assert body["ok"] is True
    assert body["error"] is None

    data = body["data"]

    # Basic AgentKit shape
    assert "domain_pack" in data
    assert "agents" in data
    assert "policies" in data
    assert "version" in data

    dp = data["domain_pack"]
    assert dp["domain"].lower().startswith("hospital")
    assert isinstance(data["agents"], list)
    assert len(data["agents"]) == 4

    roles = {a["role"] for a in data["agents"]}
    assert roles == {"Patient", "Doctor", "Clerk", "Staff"}


def test_dda_ontology_endpoint_returns_data():
    """GET /dda/ontology?domain=hospital returns ontology data."""
    resp = client.get("/dda/ontology?domain=hospital")
    assert resp.status_code == 200

    body = resp.json()
    assert body["ok"] is True
    assert body["error"] is None

    data = body["data"]
    assert "version" in data
    assert "domain" in data
    assert data["domain"] == "hospital"
    assert "entities" in data
    assert "roles" in data
    assert "constraints" in data


def test_sessions_preview_dda_endpoint_shape():
    """Test POST /sessions/{id}/preview-dda returns valid preview in envelope."""
    payload = {
        "brief": {
            "title": "Hospital Management System",
            "scope": "Patients book appointments with doctors and receive lab test reports and bills.",
            "constraints": [],
            "domain_hint": None,
        }
    }

    resp = client.post("/sessions/test-session-123/preview-dda", json=payload)
    assert resp.status_code == 200

    body = resp.json()
    assert body["ok"] is True
    assert body["error"] is None

    data = body["data"]
    assert data["session_id"] == "test-session-123"
    assert data["domain"].lower().startswith("hospital")
    assert "journey" in data
    assert "ontology_ref" in data
    assert "confidence" in data
    assert "rationale" in data
    assert "roles" in data
    assert "agent_count" in data
    assert "agents" in data

    assert isinstance(data["agents"], list)
    assert len(data["agents"]) == data["agent_count"]

    # Check preview agent fields
    first_agent = data["agents"][0]
    assert "id" in first_agent
    assert "role" in first_agent
    assert "persona" in first_agent
    assert "kp_ids" in first_agent
    assert "tools" in first_agent
    assert "triggers" in first_agent


def test_dda_detect_respects_domain_hint_override():
    """domain_hint should override auto detection for /dda/detect."""
    payload = {
        "title": "Online student management system",
        "scope": "Students enroll and view grades with teachers managing classes.",
        "constraints": [],
        "domain_hint": "hospital",  # intentionally wrong to test override
    }

    resp = client.post("/dda/detect", json=payload)
    assert resp.status_code == 200

    body = resp.json()
    assert body["ok"] is True
    data = body["data"]
    # Domain should follow the override (hospital label)
    assert data["domain"].lower().startswith("hospital")

