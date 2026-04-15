import json


def test_near_duplicate_family_is_capped(tmp_path):
    from rag.scripts.dedupe_near import run_near_dedupe

    normalized_dir = tmp_path / "normalized"
    normalized_dir.mkdir(parents=True, exist_ok=True)
    path = normalized_dir / "all.exact_deduped.jsonl"
    (normalized_dir / "quarantine.template_duplicates.jsonl").write_text("", encoding="utf-8")

    rows = []
    for i in range(5):
        rows.append(
            {
                "id": f"US-{i}",
                "domain": "hospital",
                "journey": "opd_consultation",
                "persona": "Nurse",
                "title": "Schedule outpatient consultation",
                "business_objective": "Reduce time spent scheduling appointments",
                "body": f"As a nurse, I want to schedule appointment variant {i}",
                "acceptance_criteria": [f"AC {i}"],
                "content_signature": f"sig-{i}",
                "completeness_score": 1.0 - (i * 0.01),
                "quality_tier": "gold",
                "source_quality": "rich",
                "keywords": ["appointment", "schedule"],
            }
        )

    with path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")

    report = run_near_dedupe(
        normalized_dir=normalized_dir,
        candidate_threshold=1.1,
        strong_threshold=1.1,
        family_cap=3,
    )

    kept = [json.loads(x) for x in (normalized_dir / "all.near_deduped.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    dups = [json.loads(x) for x in (normalized_dir / "duplicates.near.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]

    assert report["family_capped"] == 2
    assert report["kept_rows"] == 3
    assert len(kept) == 3
    capped = [d for d in dups if "near_duplicate_family_cap" in (d.get("reason_codes") or [])]
    assert len(capped) == 2
