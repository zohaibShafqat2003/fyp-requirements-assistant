def test_specific_record_access_title_is_not_rewritten_without_opd_evidence():
    from rag.scripts.normalize_stories import _rewrite_title

    title = "Medical Record Viewing to Reduce Errors"
    evidence = (
        "As a nurse, I want to access records accurately so that errors are reduced "
        "and access logs are maintained for compliance."
    )

    out = _rewrite_title(
        domain="hospital",
        title=title,
        journey="opd_consultation",
        persona="Nurse",
        evidence_text=evidence,
    )

    assert out == title


def test_normalized_row_preserves_original_title_field():
    from rag.scripts.normalize_stories import _normalize_one

    raw = {
        "id": "US-C2-T-100",
        "domain": "hospital",
        "journey": "clinical-care",
        "persona": "Medical Staff",
        "title": "Patient Care Handling for Safety",
        "body": "As a nurse, I want to schedule an outpatient appointment so that wait time is reduced.",
        "story": "As a nurse, I want to schedule an outpatient appointment so that wait time is reduced.",
        "acceptance_criteria": ["Appointment can be booked."],
        "process_flow": ["Open booking", "Confirm slot"],
        "source": "C2_P3",
    }

    normalized, invalid, low = _normalize_one(1, raw)

    assert invalid is None
    assert normalized is not None
    assert normalized["original_title"] == "Patient Care Handling for Safety"
    assert normalized["title"] in {"Schedule appointment for opd consultation", "Schedule appointment"}
