import json


def test_dominant_schedule_outpatient_family_is_capped(tmp_path):
    from rag.scripts.dedupe_near import run_near_dedupe

    normalized_dir = tmp_path / "normalized"
    normalized_dir.mkdir(parents=True, exist_ok=True)
    in_path = normalized_dir / "all.exact_deduped.jsonl"
    (normalized_dir / "quarantine.template_duplicates.jsonl").write_text("", encoding="utf-8")

    rows = []
    for i in range(7):
        rows.append(
            {
                "id": f"US-C3C-{i}",
                "domain": "hospital",
                "journey": "opd_consultation",
                "persona": "Nurse",
                "title": "Schedule outpatient consultation",
                "business_object": "appointment",
                "business_objective": "Reduce outpatient scheduling delays",
                "body": f"As a nurse, I handle appointment scheduling variant {i}",
                "acceptance_criteria": [f"AC {i}"],
                "completeness_score": 1.0 - (i * 0.01),
                "quality_tier": "gold",
                "source_quality": "rich",
                "keywords": ["appointment", "schedule"],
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

    kept = [json.loads(x) for x in (normalized_dir / "all.near_deduped.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    family_cap_dups = [
        json.loads(x)
        for x in (normalized_dir / "duplicates.family_cap.jsonl").read_text(encoding="utf-8").splitlines()
        if x.strip()
    ]

    assert report["max_title_family_size_before_cap"] == 7
    assert report["max_title_family_size_after_cap"] == 3
    assert report["family_cap_duplicates"] == 4
    assert len(kept) == 3
    assert len(family_cap_dups) == 4
