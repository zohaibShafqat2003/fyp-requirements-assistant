def test_generic_story_template_is_non_indexable():
    from rag.scripts.normalize_stories import _normalize_one

    raw = {
        "id": "US-3D-P5-001",
        "domain": "hospital",
        "journey": "clinical-care",
        "persona": "Medical Staff",
        "title": "Handle patient care",
        "body": "As a staff member, I want to perform operations on patient record so that workflow stays efficient.",
        "story": "As a staff member, I want to perform operations on patient record so that workflow stays efficient.",
        "acceptance_criteria": ["Operation is completed"],
        "process_flow": ["Open", "Complete"],
        "source": "S3D",
    }

    normalized, invalid, low = _normalize_one(1, raw)

    assert invalid is None
    assert normalized is not None
    assert normalized["indexable"] is False
    assert low is not None
    assert "generic_story" in low["reason_codes"]


def test_story_missing_outcome_is_non_indexable():
    from rag.scripts.normalize_stories import _normalize_one

    raw = {
        "id": "US-3D-P5-002",
        "domain": "hospital",
        "journey": "billing",
        "persona": "Nurse",
        "title": "Verify insurance claim",
        "body": "As a nurse, I want to verify insurance claim documents and update patient record entries.",
        "story": "As a nurse, I want to verify insurance claim documents and update patient record entries.",
        "acceptance_criteria": ["Claim is verified", "Record is updated"],
        "process_flow": ["Open claim", "Verify", "Update record"],
        "source": "S3D",
    }

    normalized, invalid, low = _normalize_one(2, raw)

    assert invalid is None
    assert normalized is not None
    assert normalized["indexable"] is False
    assert low is not None
    assert "missing_outcome" in low["reason_codes"]


def test_role_action_object_outcome_story_stays_indexable():
    from rag.scripts.normalize_stories import _normalize_one

    raw = {
        "id": "US-3D-P5-003",
        "domain": "hospital",
        "journey": "billing",
        "persona": "Nurse",
        "title": "Verify insurance claim",
        "body": (
            "As a nurse, I want to verify insurance claim documents and update patient record entries "
            "so that billing settlement is approved correctly and compliance checks are traceable."
        ),
        "story": (
            "As a nurse, I want to verify insurance claim documents and update patient record entries "
            "so that billing settlement is approved correctly and compliance checks are traceable."
        ),
        "acceptance_criteria": ["Claim is verified", "Audit trail is captured"],
        "process_flow": ["Open claim", "Verify", "Update record", "Submit settlement"],
        "source": "S3D",
    }

    normalized, invalid, low = _normalize_one(3, raw)

    assert invalid is None
    assert normalized is not None
    assert low is None
    assert normalized["indexable"] is True
