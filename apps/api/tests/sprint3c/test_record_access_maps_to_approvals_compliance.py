def test_record_access_maps_to_approvals_compliance():
    from rag.scripts.normalize_stories import _infer_journey

    text = (
        "Role-based access control is required for patient record access with audit logs, "
        "consent checks, and privacy enforcement."
    )

    out = _infer_journey("hospital", "clinical-care", text)
    assert out == "approvals_compliance"
