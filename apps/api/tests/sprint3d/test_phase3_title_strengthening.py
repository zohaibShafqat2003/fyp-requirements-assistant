def test_improve_title_rewrites_generic_title_to_action_plus_business_object():
    from rag.scripts.normalize_stories import _normalize_one

    raw = {
        "id": "US-3D-P3-001",
        "domain": "hospital",
        "journey": "clinical-care",
        "persona": "Nurse",
        "title": "Handle patient care",
        "body": (
            "As a nurse, I want to record patient record updates and verify insurance claim status "
            "so that billing and treatment workflows stay accurate and auditable."
        ),
        "story": (
            "As a nurse, I want to record patient record updates and verify insurance claim status "
            "so that billing and treatment workflows stay accurate and auditable."
        ),
        "acceptance_criteria": [
            "Patient record updates are persisted.",
            "Insurance claim verification status is visible.",
        ],
        "process_flow": ["Open record", "Update entry", "Verify claim status"],
        "source": "S3D",
    }

    normalized, invalid, low = _normalize_one(1, raw)

    assert invalid is None
    assert normalized is not None
    assert low is None
    assert normalized["business_object"] in {"patient record", "insurance claim"}
    assert normalized["title"] in {"Record patient record", "Verify insurance claim", "Record insurance claim"}


def test_improve_title_preserves_specific_title():
    from rag.scripts.normalize_stories import _normalize_one

    raw = {
        "id": "US-3D-P3-002",
        "domain": "hospital",
        "journey": "billing",
        "persona": "Nurse",
        "title": "Verify insurance claim",
        "body": (
            "As a nurse, I want to verify insurance claim documents with invoice linkage "
            "so that settlement is approved correctly and exceptions are flagged."
        ),
        "story": (
            "As a nurse, I want to verify insurance claim documents with invoice linkage "
            "so that settlement is approved correctly and exceptions are flagged."
        ),
        "acceptance_criteria": [
            "Claim documents are validated.",
            "Invoice linkage is recorded.",
        ],
        "process_flow": ["Open claim", "Verify coverage", "Submit settlement"],
        "source": "S3D",
    }

    normalized, invalid, low = _normalize_one(2, raw)

    assert invalid is None
    assert normalized is not None
    assert low is None
    assert normalized["title"] == "Verify insurance claim"
