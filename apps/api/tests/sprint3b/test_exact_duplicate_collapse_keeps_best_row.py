import json


def test_exact_duplicate_collapse_keeps_best_row(tmp_path):
    from rag.scripts.dedupe_exact import run_exact_dedupe

    normalized_dir = tmp_path / "normalized"
    normalized_dir.mkdir(parents=True, exist_ok=True)
    path = normalized_dir / "all.normalized.jsonl"

    rows = [
        {
            "id": "US-LOW",
            "domain": "hospital",
            "journey": "opd_consultation",
            "persona": "Nurse",
            "title": "Schedule outpatient consultation",
            "body": "As a nurse, I want to schedule appointment.",
            "acceptance_criteria": ["Scheduling works."],
            "content_signature": "same-signature",
            "completeness_score": 0.82,
            "quality_tier": "silver",
            "source_quality": "thin",
            "indexable": True,
            "keywords": ["appointment"],
        },
        {
            "id": "US-HIGH",
            "domain": "hospital",
            "journey": "opd_consultation",
            "persona": "Nurse",
            "title": "Schedule outpatient consultation",
            "body": "As a nurse, I want to schedule appointment.",
            "acceptance_criteria": [
                "Scheduling works.",
                "Conflicts are blocked.",
                "Actions are logged.",
            ],
            "content_signature": "same-signature",
            "completeness_score": 0.99,
            "quality_tier": "gold",
            "source_quality": "rich",
            "indexable": True,
            "keywords": ["appointment", "schedule", "conflict"],
            "module": "appointments",
        },
    ]

    with path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")

    report = run_exact_dedupe(normalized_dir)

    kept = [json.loads(x) for x in (normalized_dir / "all.exact_deduped.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    dups = [json.loads(x) for x in (normalized_dir / "duplicates.exact.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]

    assert report["exact_duplicates"] == 1
    assert len(kept) == 1
    assert kept[0]["id"] == "US-HIGH"
    assert len(dups) == 1
    assert dups[0]["duplicate_of"] == "US-HIGH"
