def test_billing_claim_maps_to_billing_insurance():
    from rag.scripts.normalize_stories import _infer_journey

    text = (
        "Process hospital billing invoice, insurance claim verification, and payment settlement "
        "with preauth checks."
    )

    out = _infer_journey("hospital", "clinical-care", text)
    assert out == "billing_insurance"
