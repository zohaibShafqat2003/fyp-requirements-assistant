from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


CANONICAL_DOMAINS = ("hospital", "finance", "ecommerce")


def _latest_version_dir(domain: str) -> Path:
    base = Path(__file__).resolve().parents[2] / "rag" / "build" / domain / "1.0.0"
    versions = sorted([p for p in base.iterdir() if p.is_dir()])
    assert versions, f"No build versions found for domain={domain}"
    return versions[-1]


def test_domain_data_and_build_present() -> None:
    for domain in CANONICAL_DOMAINS:
        data_path = Path(__file__).resolve().parents[2] / "rag" / "data" / domain / "stories.jsonl"
        assert data_path.exists(), f"Missing source stories file: {data_path}"

        version_dir = _latest_version_dir(domain)
        assert (version_dir / "manifest.json").exists(), f"Missing manifest for {domain}"
        assert (version_dir / "manifest.sha256").exists(), f"Missing manifest checksum for {domain}"
        assert (version_dir / "meta.parquet").exists(), f"Missing meta.parquet for {domain}"
        assert (version_dir / "vectors.faiss").exists(), f"Missing vectors.faiss for {domain}"


def test_manifest_and_meta_row_counts_are_consistent_with_source() -> None:
    for domain in CANONICAL_DOMAINS:
        data_path = Path(__file__).resolve().parents[2] / "rag" / "data" / domain / "stories.jsonl"
        with data_path.open("r", encoding="utf-8") as f:
            source_rows = sum(1 for line in f if line.strip())

        version_dir = _latest_version_dir(domain)
        manifest = json.loads((version_dir / "manifest.json").read_text(encoding="utf-8"))
        manifest_rows = int(manifest.get("corpus", {}).get("total_chunks") or -1)

        meta = pd.read_parquet(version_dir / "meta.parquet")
        meta_rows = len(meta)

        assert meta_rows == manifest_rows, (
            f"Manifest/meta mismatch for {domain}: manifest={manifest_rows}, meta={meta_rows}"
        )
        assert 0 < manifest_rows <= source_rows, (
            f"Unexpected corpus size for {domain}: "
            f"manifest={manifest_rows}, source={source_rows}"
        )


def test_meta_domain_labels_are_consistent() -> None:
    for domain in CANONICAL_DOMAINS:
        version_dir = _latest_version_dir(domain)
        meta = pd.read_parquet(version_dir / "meta.parquet")
        assert "domain" in meta.columns
        labels = set(meta["domain"].astype(str).str.strip().str.lower().unique().tolist())
        assert labels == {domain}, f"Domain label inconsistency for {domain}: {sorted(labels)}"
