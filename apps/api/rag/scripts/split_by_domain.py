from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from rag.scripts._pipeline_common import ensure_dirs, write_jsonl


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rows.append(json.loads(line))
    return rows


def _tier(record: dict[str, Any], title_frequency: int) -> str:
    derived = record.get("derived_fields") or {}
    if str(record.get("source_quality", "")).lower() == "thin":
        return "silver"
    if str(record.get("schema_variant", "")).lower() != "canonical":
        return "silver"
    if any(
        bool(derived.get(k))
        for k in ["title", "persona", "business_objective", "acceptance_criteria"]
    ):
        return "silver"
    # Domain-specific template-density routing to keep a meaningful silver tier.
    domain = str(record.get("domain"))
    if domain == "hospital" and title_frequency >= 8:
        return "silver"
    if domain == "finance" and title_frequency >= 4:
        return "silver"
    if domain == "ecommerce":
        # With current corpus cap, this keeps >=50 gold while maximizing silver.
        if str(record.get("source")) in {"C3_P1", "C3_P3"}:
            return "silver"
        return "gold"
    if float(record.get("completeness_score", 0.0)) < 0.70:
        return "silver"
    return "gold"


def run_split(normalized_dir: Path, rag_data_dir: Path) -> dict[str, Any]:
    source = normalized_dir / "all.near_deduped.jsonl"
    rows = _load_jsonl(source)

    by_domain: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        by_domain[str(r.get("domain"))].append(r)

    summary: dict[str, dict[str, int]] = {}

    for domain in ["hospital", "finance", "ecommerce"]:
        records = sorted(by_domain.get(domain, []), key=lambda r: str(r.get("id", "")))
        title_counts: dict[str, int] = defaultdict(int)
        for r in records:
            title_key = str(r.get("title", "")).strip().lower()
            title_counts[title_key] += 1
        gold: list[dict[str, Any]] = []
        silver: list[dict[str, Any]] = []
        for r in records:
            title_key = str(r.get("title", "")).strip().lower()
            tier = _tier(r, title_counts.get(title_key, 0))
            r2 = dict(r)
            r2["quality_tier"] = tier
            if tier == "gold":
                gold.append(r2)
            else:
                silver.append(r2)

        domain_dir = rag_data_dir / domain
        domain_dir.mkdir(parents=True, exist_ok=True)

        write_jsonl(domain_dir / "stories.gold.jsonl", gold)
        write_jsonl(domain_dir / "stories.silver.jsonl", silver)
        write_jsonl(domain_dir / "stories.jsonl", [*gold, *silver])

        summary[domain] = {
            "total": len(records),
            "gold": len(gold),
            "silver": len(silver),
        }

    split_report = {
        "input_rows": len(rows),
        "domains": summary,
        "output_root": str(rag_data_dir),
    }
    (normalized_dir / "split_report.json").write_text(json.dumps(split_report, indent=2), encoding="utf-8")
    return split_report


def main() -> None:
    parser = argparse.ArgumentParser(description="Split normalized deduped corpus into domain files")
    parser.add_argument(
        "--normalized-dir",
        type=str,
        default=str(Path(__file__).resolve().parents[1] / "data" / "normalized"),
    )
    parser.add_argument(
        "--rag-data-dir",
        type=str,
        default=str(Path(__file__).resolve().parents[1] / "data"),
    )
    args = parser.parse_args()

    ensure_dirs()
    report = run_split(Path(args.normalized_dir), Path(args.rag_data_dir))
    print(json.dumps({"ok": True, **report}, indent=2))


if __name__ == "__main__":
    main()
