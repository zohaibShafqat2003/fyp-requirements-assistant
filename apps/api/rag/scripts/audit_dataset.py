from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

from rag.scripts._pipeline_common import (
    REQUIRED_FIELDS,
    canonicalize_domain,
    ensure_dirs,
    parse_jsonl,
    resolve_raw_input,
    top_templates,
)


def _shape_signature(record: dict[str, Any]) -> str:
    keys = sorted(record.keys())
    return ",".join(keys)


def run_audit(input_path: Path, output_path: Path) -> dict[str, Any]:
    rows = parse_jsonl(input_path)

    good: list[dict[str, Any]] = []
    schema_errors: list[dict[str, Any]] = []
    for line_no, obj, err in rows:
        if err or obj is None:
            schema_errors.append({"line": line_no, "error": err})
            continue
        good.append(obj)

    shape_counts = Counter(_shape_signature(r) for r in good)
    missing_field_counts = {field: 0 for field in REQUIRED_FIELDS}
    domain_before = Counter()
    domain_after = Counter()
    persona_dist_by_domain: dict[str, Counter] = {}
    empty_persona_count = 0

    for r in good:
        domain_raw = str(r.get("domain") or "").strip().lower()
        if domain_raw:
            domain_before[domain_raw] += 1
        domain_canon = canonicalize_domain(domain_raw)
        if domain_canon:
            domain_after[domain_canon] += 1

        for field in REQUIRED_FIELDS:
            val = r.get(field)
            if field == "acceptance_criteria":
                missing = val is None
            else:
                missing = val is None or str(val).strip() == ""
            if missing:
                missing_field_counts[field] += 1

        persona = str(r.get("persona") or "").strip().lower()
        if not persona:
            empty_persona_count += 1
        if domain_canon:
            persona_dist_by_domain.setdefault(domain_canon, Counter())[persona or "<empty>"] += 1

    report = {
        "input": str(input_path),
        "total_rows": len(rows),
        "parsed_rows": len(good),
        "schema_error_rows": len(schema_errors),
        "schema_errors": schema_errors[:200],
        "shape_distribution_top": [
            {"shape": shape, "count": count}
            for shape, count in shape_counts.most_common(20)
        ],
        "missing_field_counts": missing_field_counts,
        "empty_persona_count": empty_persona_count,
        "persona_distribution_per_domain": {
            d: [{"persona": p, "count": c} for p, c in counter.most_common(20)]
            for d, counter in persona_dist_by_domain.items()
        },
        "domain_distribution_before": dict(sorted(domain_before.items())),
        "domain_distribution_after": dict(sorted(domain_after.items())),
        "top_repeated_title_templates": top_templates(good, "title", top_n=20),
        "top_repeated_body_templates": top_templates(good, "body", top_n=20),
        "top_repeated_process_flow_templates": top_templates(good, "process_flow", top_n=20),
        "top_repeated_acceptance_templates": top_templates(good, "acceptance_criteria", top_n=20),
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit raw story corpus for Phase 1")
    parser.add_argument("--input", type=str, default=None, help="Path to raw JSONL file")
    parser.add_argument(
        "--output",
        type=str,
        default=str(Path(__file__).resolve().parents[1] / "data" / "normalized" / "audit_report.json"),
        help="Path to write audit report JSON",
    )
    args = parser.parse_args()

    ensure_dirs()
    input_path = resolve_raw_input(args.input)
    output_path = Path(args.output)

    report = run_audit(input_path, output_path)
    print(json.dumps({"ok": True, "rows": report["parsed_rows"], "output": str(output_path)}, indent=2))


if __name__ == "__main__":
    main()
