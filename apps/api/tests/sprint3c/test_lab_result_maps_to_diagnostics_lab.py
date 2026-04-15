def test_lab_result_maps_to_diagnostics_lab():
    from rag.scripts.normalize_stories import _infer_journey

    text = (
        "Generate diagnostic lab reports for each specimen sample and publish critical value "
        "results for clinician review."
    )

    out = _infer_journey("hospital", "clinical-care", text)
    assert out == "diagnostics_lab"
