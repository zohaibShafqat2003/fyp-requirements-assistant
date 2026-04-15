def test_generic_title_rewrites_when_evidence_is_strong():
    from rag.scripts.normalize_stories import _rewrite_title

    title = "Patient Care Handling for Safety"
    evidence = (
        "As a receptionist, I want to schedule outpatient consultation appointments "
        "and reschedule bookings so that patient wait time is reduced."
    )

    out = _rewrite_title(
        domain="hospital",
        title=title,
        journey="opd_consultation",
        persona="Receptionist",
        evidence_text=evidence,
    )

    assert out == "Schedule appointment for opd consultation"


def test_generic_title_not_rewritten_when_target_conflicts_with_original_object():
    from rag.scripts.normalize_stories import _rewrite_title

    title = "Medical Information Processing for Compliance"
    evidence = (
        "As a hospital admin, I want to authorize record access and maintain audit logs "
        "so that regulatory compliance can be proven."
    )

    out = _rewrite_title(
        domain="hospital",
        title=title,
        journey="opd_consultation",
        persona="Hospital Admin",
        evidence_text=evidence,
    )

    assert out == title
