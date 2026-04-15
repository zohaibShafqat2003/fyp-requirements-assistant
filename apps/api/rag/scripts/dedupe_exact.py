from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from rag.scripts._pipeline_common import normalize_text_det, write_jsonl


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rows.append(json.loads(line))
    return rows


def run_exact_dedupe(normalized_dir: Path) -> dict[str, Any]:
    input_path = normalized_dir / "all.normalized.jsonl"
    rows = _load_jsonl(input_path)

    indexable = [r for r in rows if bool(r.get("indexable"))]
    non_indexable = [r for r in rows if not bool(r.get("indexable"))]

    groups: dict[tuple[str, str, str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in indexable:
        # Phase C exact key: domain + persona + journey + normalized_title + story/content hash
        key = (
            str(r.get("domain") or "").strip().lower(),
            str(r.get("persona") or "").strip().lower(),
            str(r.get("journey") or "").strip().lower(),
            normalize_text_det(str(r.get("title") or "")),
            str(r.get("content_signature") or "").strip(),
        )
        groups[key].append(r)

    kept: list[dict[str, Any]] = []
    duplicates: list[dict[str, Any]] = []

    def score_row(record: dict[str, Any]) -> tuple[Any, ...]:
        metadata_fill = sum(
            1
            for k in ["journey", "persona", "module", "capability_group", "business_object", "keywords"]
            if bool(str(record.get(k) or "").strip())
        )
        return (
            float(record.get("completeness_score", 0.0)),
            len(record.get("acceptance_criteria") or []),
            1 if str(record.get("quality_tier") or "").lower() == "gold" else 0,
            len(normalize_text_det(str(record.get("title") or ""))),
            len(record.get("process_flow") or []),
            metadata_fill,
            1 if str(record.get("source_quality", "rich")) == "rich" else 0,
            str(record.get("id", "")),
        )

    for key in sorted(groups.keys()):
        records = groups[key]
        records_sorted = sorted(records, key=score_row, reverse=True)
        rep = records_sorted[0]
        kept.append(rep)
        for dup in records_sorted[1:]:
            duplicates.append(
                {
                    "reason_codes": ["exact_duplicate_content_signature"],
                    "duplicate_of": rep.get("id"),
                    "domain": rep.get("domain"),
                    "journey": rep.get("journey"),
                    "content_signature": rep.get("content_signature"),
                    "record": dup,
                }
            )

    kept_sorted = sorted(kept, key=lambda r: (str(r.get("domain")), str(r.get("journey")), str(r.get("id"))))

    write_jsonl(normalized_dir / "all.exact_deduped.jsonl", kept_sorted)
    write_jsonl(normalized_dir / "duplicates.exact.jsonl", duplicates)
    write_jsonl(normalized_dir / "quarantine.template_duplicates.jsonl", duplicates)

    return {
        "input_rows": len(rows),
        "indexable_rows": len(indexable),
        "non_indexable_rows": len(non_indexable),
        "exact_duplicates": len(duplicates),
        "kept_rows": len(kept_sorted),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Exact dedupe for normalized corpus")
    parser.add_argument(
        "--normalized-dir",
        type=str,
        default=str(Path(__file__).resolve().parents[1] / "data" / "normalized"),
        help="Path containing all.normalized.jsonl",
    )
    args = parser.parse_args()

    report = run_exact_dedupe(Path(args.normalized_dir))
    print(json.dumps({"ok": True, **report}, indent=2))


if __name__ == "__main__":
    main()
