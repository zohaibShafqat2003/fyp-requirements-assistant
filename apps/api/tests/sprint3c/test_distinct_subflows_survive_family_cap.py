import json


def test_distinct_subflows_survive_family_cap(tmp_path):
    from rag.scripts.dedupe_near import run_near_dedupe

    normalized_dir = tmp_path / "normalized"
    normalized_dir.mkdir(parents=True, exist_ok=True)
    in_path = normalized_dir / "all.exact_deduped.jsonl"
    (normalized_dir / "quarantine.template_duplicates.jsonl").write_text("", encoding="utf-8")

    rows = [
        {
            "id": "US-SF-1",
            "domain": "hospital",
            "journey": "opd_consultation",
            "persona": "Receptionist",
            "title": "Schedule outpatient consultation",
            "business_object": "appointment",
            "business_objective": "Manage outpatient appointment flow",
            "body": "Book new appointment for outpatient consultation.",
            "acceptance_criteria": ["Booking works"],
            "completeness_score": 0.99,
            "quality_tier": "gold",
            "source_quality": "rich",
        },
        {
            "id": "US-SF-2",
            "domain": "hospital",
            "journey": "opd_consultation",
            "persona": "Receptionist",
            "title": "Schedule outpatient consultation",
            "business_object": "appointment",
            "business_objective": "Manage outpatient appointment flow",
            "body": "Reschedule appointment when doctor slot changes.",
            "acceptance_criteria": ["Reschedule works"],
            "completeness_score": 0.98,
            "quality_tier": "gold",
            "source_quality": "rich",
        },
        {
            "id": "US-SF-3",
            "domain": "hospital",
            "journey": "opd_consultation",
            "persona": "Receptionist",
            "title": "Schedule outpatient consultation",
            "business_object": "appointment",
            "business_objective": "Manage outpatient appointment flow",
            "body": "Cancel appointment upon patient request.",
            "acceptance_criteria": ["Cancellation works"],
            "completeness_score": 0.97,
            "quality_tier": "gold",
            "source_quality": "rich",
        },
        {
            "id": "US-SF-4",
            "domain": "hospital",
            "journey": "opd_consultation",
            "persona": "Receptionist",
            "title": "Schedule outpatient consultation",
            "business_object": "appointment",
            "business_objective": "Manage outpatient appointment flow",
            "body": "Handle walk-in patient registration before consultation.",
            "acceptance_criteria": ["Walk-in registration works"],
            "completeness_score": 0.96,
            "quality_tier": "gold",
            "source_quality": "rich",
        },
    ]

    with in_path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")

    report = run_near_dedupe(
        normalized_dir=normalized_dir,
        candidate_threshold=1.1,
        strong_threshold=1.1,
        family_cap=2,
    )

    kept = [json.loads(x) for x in (normalized_dir / "all.near_deduped.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]

    kept_ids = {k["id"] for k in kept}
    assert {"US-SF-1", "US-SF-2"}.issubset(kept_ids)
    assert report["distinct_subflows_kept"] >= 2
    assert report["kept_rows"] >= 3
