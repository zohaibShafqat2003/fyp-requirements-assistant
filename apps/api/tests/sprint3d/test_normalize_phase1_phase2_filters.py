def test_generic_story_is_non_indexable():
    from rag.scripts.normalize_stories import _normalize_one

    raw = {
        "id": "US-3D-001",
        "domain": "hospital",
        "journey": "clinical-care",
        "persona": "Medical Staff",
        "title": "Handle patient care",
        "body": "As a staff member, I want to handle patient care and improve efficiency across the process.",
        "story": "As a staff member, I want to handle patient care and improve efficiency across the process.",
        "acceptance_criteria": ["Workflow can be followed."],
        "process_flow": ["Start process", "Complete process"],
        "source": "S3D",
    }

    normalized, invalid, low = _normalize_one(1, raw)

    assert invalid is None
    assert normalized is not None
    assert normalized["indexable"] is False
    assert low is not None
    assert "generic_story" in low["reason_codes"]


def test_missing_business_object_is_non_indexable():
    from rag.scripts.normalize_stories import _normalize_one

    raw = {
        "id": "US-3D-002",
        "domain": "hospital",
        "journey": "clinical-care",
        "persona": "Nurse",
        "title": "Verify request details",
        "body": "As a nurse, I want to verify all pending requests quickly so that service quality improves for everyone.",
        "story": "As a nurse, I want to verify all pending requests quickly so that service quality improves for everyone.",
        "acceptance_criteria": ["Pending requests can be verified."],
        "process_flow": ["Open request queue", "Verify request"],
        "source": "S3D",
    }

    normalized, invalid, low = _normalize_one(2, raw)

    assert invalid is None
    assert normalized is not None
    assert normalized["business_object"] == "patient record"
    assert normalized["indexable"] is False
    assert low is not None
    assert "low_information" in low["reason_codes"]


def test_business_object_is_extracted_and_kept_indexable_when_story_is_specific():
    from rag.scripts.normalize_stories import _normalize_one

    raw = {
        "id": "US-3D-003",
        "domain": "hospital",
        "journey": "billing",
        "persona": "Nurse",
        "title": "Verify insurance claim",
        "body": (
            "As a nurse, I want to verify insurance claim documents and cross-check patient record coverage "
            "so that invoice settlement is approved correctly with an auditable review trail."
        ),
        "story": (
            "As a nurse, I want to verify insurance claim documents and cross-check patient record coverage "
            "so that invoice settlement is approved correctly with an auditable review trail."
        ),
        "acceptance_criteria": [
            "Insurance claim is validated before settlement.",
            "Claim mismatch is flagged for manual review.",
        ],
        "process_flow": ["Open claim", "Validate claim", "Approve settlement"],
        "source": "S3D",
    }

    normalized, invalid, low = _normalize_one(3, raw)

    assert invalid is None
    assert normalized is not None
    assert normalized["business_object"] == "insurance claim"
    assert normalized["indexable"] is True
    assert low is None
