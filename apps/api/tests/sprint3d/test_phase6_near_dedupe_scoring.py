import json


def test_near_dedupe_keeps_highest_scored_representative(tmp_path):
    from rag.scripts.dedupe_near import run_near_dedupe

    normalized_dir = tmp_path / "normalized"
    normalized_dir.mkdir(parents=True, exist_ok=True)
    in_path = normalized_dir / "all.exact_deduped.jsonl"
    (normalized_dir / "quarantine.template_duplicates.jsonl").write_text("", encoding="utf-8")

    rows = [
        {
            "id": "NEAR-LOW",
            "domain": "hospital",
            "journey": "billing_insurance",
            "persona": "Nurse",
            "title": "Verify insurance claim",
            "business_object": "insurance claim",
            "body": "As a nurse I verify insurance claim documents and capture audit details for settlement review.",
            "acceptance_criteria": ["AC 1"],
            "process_flow": ["Open"],
            "completeness_score": 0.80,
            "quality_tier": "silver",
            "source_quality": "rich",
            "keywords": ["claim"],
        },
        {
            "id": "NEAR-BEST",
            "domain": "hospital",
            "journey": "billing_insurance",
            "persona": "Nurse",
            "title": "Verify insurance claim",
            "business_object": "insurance claim",
            "body": "As a nurse I verify insurance claim documents and capture audit details for settlement review.",
            "acceptance_criteria": ["AC 1", "AC 2", "AC 3"],
            "process_flow": ["Open", "Verify", "Approve"],
            "completeness_score": 0.99,
            "quality_tier": "gold",
            "source_quality": "rich",
            "keywords": ["claim", "insurance", "settlement"],
        },
    ]

    with in_path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")

    report = run_near_dedupe(
        normalized_dir=normalized_dir,
        candidate_threshold=0.2,
        strong_threshold=0.2,
        family_cap=3,
    )

    kept = [
        json.loads(x)
        for x in (normalized_dir / "all.near_deduped.jsonl").read_text(encoding="utf-8").splitlines()
        if x.strip()
    ]
    dups = [
        json.loads(x)
        for x in (normalized_dir / "duplicates.near.jsonl").read_text(encoding="utf-8").splitlines()
        if x.strip()
    ]

    assert report["near_duplicates"] >= 1
    assert len(kept) == 1
    assert kept[0]["id"] == "NEAR-BEST"
    assert dups[0]["duplicate_of"] == "NEAR-BEST"
