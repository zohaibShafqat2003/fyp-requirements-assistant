# apps/api/tests/test_validate_api.py
"""
Integration tests for L4 validation API endpoints.

Tests POST /validate/requirements endpoint.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Add apps/api to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest
from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


# -----------------------------
# Endpoint shape tests
# -----------------------------


def test_validate_requirements_endpoint_exists():
    """Test POST /validate/requirements endpoint is accessible."""
    payload = {
        "stories": [
            {
                "id": "story-001",
                "title": "Test story",
                "story": "As a user, I want to test the endpoint so that I can verify it works.",
                "ac": ["Endpoint responds"]
            }
        ]
    }

    resp = client.post("/validate/requirements", json=payload)
    assert resp.status_code == 200


def test_validate_requirements_returns_envelope():
    """Test endpoint returns standard envelope structure."""
    payload = {
        "stories": [
            {
                "id": "story-001",
                "title": "Test story",
                "story": "As a user, I want to test the endpoint.",
                "ac": []
            }
        ]
    }

    resp = client.post("/validate/requirements", json=payload)
    body = resp.json()

    assert "ok" in body
    assert body["ok"] is True
    assert "data" in body


def test_validate_requirements_returns_quality_report():
    """Test endpoint returns quality report structure."""
    payload = {
        "stories": [
            {
                "id": "story-001",
                "title": "Test story",
                "story": "As a user, I want to test the endpoint.",
                "ac": []
            }
        ]
    }

    resp = client.post("/validate/requirements", json=payload)
    body = resp.json()

    data = body["data"]
    assert "quality" in data

    quality = data["quality"]
    assert "story_scores" in quality
    assert "global_summary" in quality
    assert "ambiguity_findings" in quality
    assert "recommendations" in quality


def test_validate_requirements_validates_payload():
    """Test endpoint validates required fields."""
    # Missing required 'stories' field
    payload = {}

    resp = client.post("/validate/requirements", json=payload)
    assert resp.status_code == 422  # Validation error


def test_validate_requirements_validates_story_fields():
    """Test endpoint validates story required fields."""
    payload = {
        "stories": [
            {
                # Missing required fields: id, title, story
                "ac": []
            }
        ]
    }

    resp = client.post("/validate/requirements", json=payload)
    assert resp.status_code == 422


def test_validate_requirements_empty_stories_list():
    """Test endpoint rejects empty stories list."""
    payload = {"stories": []}

    resp = client.post("/validate/requirements", json=payload)
    assert resp.status_code == 422


# -----------------------------
# Functional tests
# -----------------------------


def test_validate_requirements_high_quality_story():
    """Test endpoint correctly scores high-quality story."""
    payload = {
        "stories": [
            {
                "id": "story-001",
                "title": "Patient books appointment",
                "story": "As a Patient, I want to book an appointment online so that I can schedule my healthcare visit conveniently.",
                "persona": "Patient",
                "journey": "appointment",
                "objective": "Simplify booking process",
                "ac": [
                    "Patient can view available slots within 2 seconds.",
                    "Patient receives confirmation email within 5 seconds.",
                    "System must handle at least 100 concurrent users."
                ],
                "tags": ["performance", "ux"]
            }
        ]
    }

    resp = client.post("/validate/requirements", json=payload)
    body = resp.json()

    quality = body["data"]["quality"]
    story_score = quality["story_scores"][0]

    assert story_score["story_id"] == "story-001"
    assert story_score["invest"]["total_invest"] >= 4.3
    assert story_score["iso"]["total_iso"] >= 3.5

    global_summary = quality["global_summary"]
    assert global_summary["status"] in ["pass", "warn"]
    assert global_summary["thresholds_met"] is True


def test_validate_requirements_low_quality_story():
    """Test endpoint correctly scores low-quality story."""
    payload = {
        "stories": [
            {
                "id": "story-002",
                "title": "Do something",
                "story": "User wants something.",
                "ac": []
            }
        ]
    }

    resp = client.post("/validate/requirements", json=payload)
    body = resp.json()

    quality = body["data"]["quality"]
    story_score = quality["story_scores"][0]

    assert story_score["invest"]["total_invest"] < 4.3
    assert len(story_score["notes"]) > 0

    global_summary = quality["global_summary"]
    assert global_summary["status"] in ["warn", "fail"]
    assert global_summary["thresholds_met"] is False


def test_validate_requirements_detects_ambiguity():
    """Test endpoint detects ambiguous terms."""
    payload = {
        "stories": [
            {
                "id": "story-003",
                "title": "Fast and secure system",
                "story": "As a user, I want a fast response from a secure system so that I can work efficiently.",
                "ac": ["System should be quick and reliable"]
            }
        ]
    }

    resp = client.post("/validate/requirements", json=payload)
    body = resp.json()

    quality = body["data"]["quality"]
    ambiguity_findings = quality["ambiguity_findings"]

    assert len(ambiguity_findings) > 0

    # Check for expected ambiguous terms
    found_terms = [f["term"] for f in ambiguity_findings]
    assert "fast" in found_terms
    assert "secure" in found_terms
    assert "quick" in found_terms
    assert "reliable" in found_terms

    # Check that suggestions are provided
    for finding in ambiguity_findings:
        assert finding["story_id"] == "story-003"
        assert len(finding["suggestion"]) > 0


def test_validate_requirements_provides_recommendations():
    """Test endpoint provides actionable recommendations."""
    payload = {
        "stories": [
            {
                "id": "story-004",
                "title": "Vague requirement",
                "story": "Make the system better and faster.",
                "ac": []
            }
        ]
    }

    resp = client.post("/validate/requirements", json=payload)
    body = resp.json()

    quality = body["data"]["quality"]
    recommendations = quality["recommendations"]

    assert len(recommendations) > 0
    assert isinstance(recommendations[0], str)


def test_validate_requirements_multiple_stories():
    """Test endpoint handles multiple stories correctly."""
    payload = {
        "stories": [
            {
                "id": "story-001",
                "title": "Good story",
                "story": "As a Patient, I want to book an appointment so that I can schedule my visit.",
                "persona": "Patient",
                "journey": "appointment",
                "objective": "Booking",
                "ac": ["Patient views slots within 2 seconds", "Patient receives confirmation within 5 seconds"],
                "tags": ["ux"]
            },
            {
                "id": "story-002",
                "title": "Poor story",
                "story": "Do something.",
                "ac": []
            },
            {
                "id": "story-003",
                "title": "Average story",
                "story": "As a user, I want to see data so that I can make decisions.",
                "ac": ["Data loads within 3 seconds"]
            }
        ]
    }

    resp = client.post("/validate/requirements", json=payload)
    body = resp.json()

    quality = body["data"]["quality"]
    story_scores = quality["story_scores"]

    assert len(story_scores) == 3
    assert story_scores[0]["story_id"] == "story-001"
    assert story_scores[1]["story_id"] == "story-002"
    assert story_scores[2]["story_id"] == "story-003"

    # Global summary should aggregate all stories
    global_summary = quality["global_summary"]
    assert "avg_invest" in global_summary
    assert "avg_iso" in global_summary


def test_validate_requirements_with_domain_hint():
    """Test endpoint accepts optional domain parameter."""
    payload = {
        "stories": [
            {
                "id": "story-001",
                "title": "Test story",
                "story": "As a user, I want to test domain hints.",
                "ac": []
            }
        ],
        "domain": "hospital",
        "ontology_ref": "hospital-v1"
    }

    resp = client.post("/validate/requirements", json=payload)
    assert resp.status_code == 200

    body = resp.json()
    assert body["ok"] is True


def test_validate_requirements_invest_scores_structure():
    """Test INVEST scores have correct structure."""
    payload = {
        "stories": [
            {
                "id": "story-001",
                "title": "Test story",
                "story": "As a user, I want to validate INVEST structure.",
                "ac": []
            }
        ]
    }

    resp = client.post("/validate/requirements", json=payload)
    body = resp.json()

    story_score = body["data"]["quality"]["story_scores"][0]
    invest = story_score["invest"]

    assert "independent" in invest
    assert "negotiable" in invest
    assert "valuable" in invest
    assert "estimable" in invest
    assert "small" in invest
    assert "testable" in invest
    assert "total_invest" in invest

    # All scores should be floats between 0 and 1 (except total)
    assert 0.0 <= invest["independent"] <= 1.0
    assert 0.0 <= invest["negotiable"] <= 1.0
    assert 0.0 <= invest["valuable"] <= 1.0
    assert 0.0 <= invest["estimable"] <= 1.0
    assert 0.0 <= invest["small"] <= 1.0
    assert 0.0 <= invest["testable"] <= 1.0
    assert 0.0 <= invest["total_invest"] <= 6.0


def test_validate_requirements_iso_scores_structure():
    """Test ISO scores have correct structure."""
    payload = {
        "stories": [
            {
                "id": "story-001",
                "title": "Test story",
                "story": "As a user, I want to validate ISO structure.",
                "ac": []
            }
        ]
    }

    resp = client.post("/validate/requirements", json=payload)
    body = resp.json()

    story_score = body["data"]["quality"]["story_scores"][0]
    iso = story_score["iso"]

    assert "necessary" in iso
    assert "unambiguous" in iso
    assert "verifiable" in iso
    assert "achievable" in iso
    assert "traceable" in iso
    assert "total_iso" in iso

    # All scores should be floats between 0 and 1 (except total)
    assert 0.0 <= iso["necessary"] <= 1.0
    assert 0.0 <= iso["unambiguous"] <= 1.0
    assert 0.0 <= iso["verifiable"] <= 1.0
    assert 0.0 <= iso["achievable"] <= 1.0
    assert 0.0 <= iso["traceable"] <= 1.0
    assert 0.0 <= iso["total_iso"] <= 5.0


def test_validate_requirements_global_summary_structure():
    """Test global summary has correct structure."""
    payload = {
        "stories": [
            {
                "id": "story-001",
                "title": "Test story",
                "story": "As a user, I want to validate global summary.",
                "ac": []
            }
        ]
    }

    resp = client.post("/validate/requirements", json=payload)
    body = resp.json()

    global_summary = body["data"]["quality"]["global_summary"]

    assert "avg_invest" in global_summary
    assert "avg_iso" in global_summary
    assert "status" in global_summary
    assert "thresholds_met" in global_summary

    assert isinstance(global_summary["avg_invest"], (int, float))
    assert isinstance(global_summary["avg_iso"], (int, float))
    assert global_summary["status"] in ["pass", "warn", "fail"]
    assert isinstance(global_summary["thresholds_met"], bool)


# -----------------------------
# Determinism tests
# -----------------------------


def test_validate_requirements_determinism():
    """Test endpoint returns identical results for identical input."""
    payload = {
        "stories": [
            {
                "id": "story-det-1",
                "title": "Determinism test",
                "story": "As a user, I want consistent results so that the system is reliable.",
                "persona": "User",
                "journey": "testing",
                "objective": "Consistency",
                "ac": ["Results must match within 100 ms", "At least 99% consistency"],
                "tags": ["test", "reliability"]
            }
        ]
    }

    resp1 = client.post("/validate/requirements", json=payload)
    resp2 = client.post("/validate/requirements", json=payload)

    body1 = resp1.json()
    body2 = resp2.json()

    # Compare quality scores
    scores1 = body1["data"]["quality"]["story_scores"][0]
    scores2 = body2["data"]["quality"]["story_scores"][0]

    assert scores1["invest"] == scores2["invest"]
    assert scores1["iso"] == scores2["iso"]

    # Compare global summaries
    summary1 = body1["data"]["quality"]["global_summary"]
    summary2 = body2["data"]["quality"]["global_summary"]

    assert summary1["avg_invest"] == summary2["avg_invest"]
    assert summary1["avg_iso"] == summary2["avg_iso"]
    assert summary1["status"] == summary2["status"]
    assert summary1["thresholds_met"] == summary2["thresholds_met"]

    # Compare ambiguity findings
    findings1 = body1["data"]["quality"]["ambiguity_findings"]
    findings2 = body2["data"]["quality"]["ambiguity_findings"]

    assert len(findings1) == len(findings2)


# -----------------------------
# Edge cases
# -----------------------------


def test_validate_requirements_minimal_story():
    """Test endpoint handles minimal valid story."""
    payload = {
        "stories": [
            {
                "id": "min",
                "title": "Min",
                "story": "As a user, I want minimal story.",
            }
        ]
    }

    resp = client.post("/validate/requirements", json=payload)
    assert resp.status_code == 200

    body = resp.json()
    assert body["ok"] is True


def test_validate_requirements_story_with_all_fields():
    """Test endpoint handles story with all optional fields."""
    payload = {
        "stories": [
            {
                "id": "story-full",
                "title": "Full story",
                "story": "As a Patient, I want to test all fields so that coverage is complete.",
                "persona": "Patient",
                "journey": "testing",
                "objective": "Complete coverage",
                "ac": ["Field 1 works", "Field 2 works"],
                "tags": ["test", "coverage", "full"]
            }
        ]
    }

    resp = client.post("/validate/requirements", json=payload)
    assert resp.status_code == 200

    body = resp.json()
    assert body["ok"] is True
    assert len(body["data"]["quality"]["story_scores"]) == 1


def test_validate_requirements_long_story():
    """Test endpoint handles very long story."""
    long_text = "This is a very long story. " * 100

    payload = {
        "stories": [
            {
                "id": "story-long",
                "title": "Long story",
                "story": long_text,
                "ac": []
            }
        ]
    }

    resp = client.post("/validate/requirements", json=payload)
    assert resp.status_code == 200

    body = resp.json()
    story_score = body["data"]["quality"]["story_scores"][0]

    # Long story should have lower "small" score
    assert story_score["invest"]["small"] < 1.0
