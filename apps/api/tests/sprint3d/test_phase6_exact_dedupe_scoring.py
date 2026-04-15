import json


def test_exact_dedupe_keeps_best_scored_row(tmp_path):
    from rag.scripts.dedupe_exact import run_exact_dedupe

    normalized_dir = tmp_path / "normalized"
    normalized_dir.mkdir(parents=True, exist_ok=True)
    in_path = normalized_dir / "all.normalized.jsonl"

    # Same exact key: domain/persona/journey/title/content_signature.
    base = {
        "domain": "hospital",
        "persona": "nurse",
        "journey": "billing_insurance",
        "title": "Verify insurance claim",
        "content_signature": "same-signature",
        "indexable": True,
        "business_object": "insurance claim",
        "source_quality": "rich",
    }

    rows = [
        {
            **base,
            "id": "ROW-LOW",
            "completeness_score": 0.85,
            "quality_tier": "silver",
            "acceptance_criteria": ["AC 1"],
            "process_flow": ["Open"],
            "keywords": ["claim"],
        },
        {
            **base,
            "id": "ROW-BEST",
            "completeness_score": 0.99,
            "quality_tier": "gold",
            "acceptance_criteria": ["AC 1", "AC 2", "AC 3"],
            "process_flow": ["Open", "Verify", "Approve"],
            "keywords": ["claim", "insurance"],
        },
    ]

    with in_path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")

    report = run_exact_dedupe(normalized_dir)

    kept = [
        json.loads(x)
        for x in (normalized_dir / "all.exact_deduped.jsonl").read_text(encoding="utf-8").splitlines()
        if x.strip()
    ]
    dups = [
        json.loads(x)
        for x in (normalized_dir / "duplicates.exact.jsonl").read_text(encoding="utf-8").splitlines()
        if x.strip()
    ]

    assert report["exact_duplicates"] == 1
    assert len(kept) == 1
    assert kept[0]["id"] == "ROW-BEST"
    assert dups[0]["duplicate_of"] == "ROW-BEST"
