def test_consultation_only_rows_map_to_opd_consultation():
    from rag.scripts.normalize_stories import _infer_journey

    text = (
        "Schedule outpatient consultation appointments, handle walk-in registration, "
        "and reschedule visits when provider slots change."
    )

    out = _infer_journey("hospital", "clinical-care", text)
    assert out == "opd_consultation"
