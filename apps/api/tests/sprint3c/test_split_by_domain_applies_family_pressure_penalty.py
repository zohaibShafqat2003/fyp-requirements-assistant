import json


def test_split_by_domain_applies_family_pressure_penalty(tmp_path):
    from rag.scripts.split_by_domain import run_split

    normalized_dir = tmp_path / "normalized"
    rag_data_dir = tmp_path / "data"
    normalized_dir.mkdir(parents=True, exist_ok=True)

    src = normalized_dir / "all.near_deduped.jsonl"

    hospital_rows = []
    for i in range(6):
        hospital_rows.append(
            {
                "id": f"H-{i}",
                "domain": "hospital",
                "journey": "opd_consultation",
                "persona": "Nurse",
                "title": "Schedule outpatient consultation",
                "original_title": "Patient Care Handling for Safety",
                "body": "As a nurse, I want to schedule an appointment.",
                "business_object": "appointment",
                "business_objective": "Manage outpatient appointment flow",
                "source_quality": "rich",
                "schema_variant": "canonical",
                "completeness_score": 0.95,
                "derived_fields": {"title": True, "journey": True, "persona": True},
            }
        )

    finance_rows = [
        {
            "id": "F-1",
            "domain": "finance",
            "journey": "payment_processing",
            "persona": "Customer",
            "title": "Process payment",
            "body": "As a customer, I want to process a payment.",
            "source_quality": "rich",
            "schema_variant": "canonical",
            "completeness_score": 0.95,
            "derived_fields": {},
        }
    ]
    ecommerce_rows = [
        {
            "id": "E-1",
            "domain": "ecommerce",
            "journey": "cart_checkout",
            "persona": "Customer",
            "title": "Checkout cart",
            "body": "As a customer, I want to checkout cart.",
            "source_quality": "rich",
            "schema_variant": "canonical",
            "completeness_score": 0.95,
            "derived_fields": {},
        }
    ]

    with src.open("w", encoding="utf-8") as f:
        for row in [*hospital_rows, *finance_rows, *ecommerce_rows]:
            f.write(json.dumps(row) + "\n")

    report = run_split(normalized_dir=normalized_dir, rag_data_dir=rag_data_dir)
    assert report["domains"]["hospital"]["total"] == 6

    out_rows = [
        json.loads(x)
        for x in (rag_data_dir / "hospital" / "stories.jsonl").read_text(encoding="utf-8").splitlines()
        if x.strip()
    ]

    assert all("ranking_penalty" in r for r in out_rows)
    assert all("family_frequency" in r for r in out_rows)
    assert all("quality_pressure_reasons" in r for r in out_rows)
    assert all(r["quality_tier"] == "silver" for r in out_rows)
    assert all(r["ranking_penalty"] > 0 for r in out_rows)
