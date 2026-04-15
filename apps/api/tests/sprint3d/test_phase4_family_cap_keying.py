import json


def test_family_cap_scopes_by_business_object(tmp_path):
    from rag.scripts.dedupe_near import run_near_dedupe

    normalized_dir = tmp_path / "normalized"
    normalized_dir.mkdir(parents=True, exist_ok=True)
    in_path = normalized_dir / "all.exact_deduped.jsonl"
    (normalized_dir / "quarantine.template_duplicates.jsonl").write_text("", encoding="utf-8")

    rows = []
    for i in range(5):
        rows.append(
            {
                "id": f"US-3D-F4-A-{i}",
                "domain": "hospital",
                "journey": "opd_consultation",
                "persona": "Receptionist",
                "title": "Schedule outpatient consultation",
                "business_object": "appointment",
                "business_objective": "Reduce scheduling delay",
                "body": f"As a receptionist I schedule appointment variant {i}",
                "acceptance_criteria": [f"AC-A-{i}", f"AC-A2-{i}"],
                "process_flow": ["Open booking", "Reserve slot"],
                "completeness_score": 0.99 - (i * 0.01),
                "quality_tier": "gold",
                "source_quality": "rich",
            }
        )

    for i in range(5):
        rows.append(
            {
                "id": f"US-3D-F4-B-{i}",
                "domain": "hospital",
                "journey": "opd_consultation",
                "persona": "Receptionist",
                "title": "Schedule outpatient consultation",
                "business_object": "patient record",
                "business_objective": "Reduce intake delay",
                "body": f"As a receptionist I update patient record variant {i}",
                "acceptance_criteria": [f"AC-B-{i}", f"AC-B2-{i}"],
                "process_flow": ["Open intake", "Update profile"],
                "completeness_score": 0.985 - (i * 0.01),
                "quality_tier": "gold",
                "source_quality": "rich",
            }
        )

    with in_path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")

    report = run_near_dedupe(
        normalized_dir=normalized_dir,
        candidate_threshold=1.1,
        strong_threshold=1.1,
        family_cap=3,
    )

    kept = [
        json.loads(x)
        for x in (normalized_dir / "all.near_deduped.jsonl").read_text(encoding="utf-8").splitlines()
        if x.strip()
    ]

    kept_appointment = [r for r in kept if r.get("business_object") == "appointment"]
    kept_patient_record = [r for r in kept if r.get("business_object") == "patient record"]

    assert len(kept_appointment) == 3
    assert len(kept_patient_record) == 3
    assert report["family_cap_duplicates"] == 4
    assert report["max_title_family_size_before_cap"] == 5
