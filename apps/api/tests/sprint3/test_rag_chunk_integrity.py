from __future__ import annotations

from pathlib import Path

import pandas as pd


CANONICAL_DOMAINS = ("hospital", "finance", "ecommerce")


def _latest_version_dir(domain: str) -> Path:
    base = Path(__file__).resolve().parents[2] / "rag" / "build" / domain / "1.0.0"
    versions = sorted([p for p in base.iterdir() if p.is_dir()])
    assert versions, f"No build versions found for domain={domain}"
    return versions[-1]


def test_one_story_per_chunk_identity() -> None:
    for domain in CANONICAL_DOMAINS:
        meta = pd.read_parquet(_latest_version_dir(domain) / "meta.parquet")

        assert "chunk_id" in meta.columns
        assert "domain" in meta.columns

        # One row per chunk identity.
        assert meta["chunk_id"].nunique() == len(meta), f"Duplicate chunk_id detected for {domain}"

        # Stable chunk_id format from builder: <domain>#<story_id>
        prefix = f"{domain}#"
        bad = meta[~meta["chunk_id"].astype(str).str.startswith(prefix)]
        assert bad.empty, f"Unexpected chunk_id prefix rows for {domain}: {len(bad)}"


def test_required_metadata_columns_present() -> None:
    required = {"chunk_id", "title", "domain", "journey", "persona", "content_hash"}
    for domain in CANONICAL_DOMAINS:
        meta = pd.read_parquet(_latest_version_dir(domain) / "meta.parquet")
        missing = sorted(required - set(meta.columns))
        assert not missing, f"Missing metadata columns for {domain}: {missing}"


def test_minimum_information_quality() -> None:
    for domain in CANONICAL_DOMAINS:
        data_path = Path(__file__).resolve().parents[2] / "rag" / "data" / domain / "stories.jsonl"
        # Low-information guard for Step 7: avoid tiny fragments.
        with data_path.open("r", encoding="utf-8") as f:
            tiny = 0
            total = 0
            for line in f:
                if not line.strip():
                    continue
                total += 1
                body = line
                # Fast check without full JSON parsing: fields are compact JSONL and body text present.
                # Parse only when needed for clarity.
                import json

                obj = json.loads(line)
                words = len(str(obj.get("body") or "").split())
                if words < 12:
                    tiny += 1

        assert tiny == 0, f"Low-information rows (<12 words) found for {domain}: {tiny}/{total}"
