from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

from rag.scripts._pipeline_common import (
    REQUIRED_FIELDS,
    canonicalize_domain,
    completeness_score,
    derive_tags,
    ensure_dirs,
    ensure_list_of_strings,
    extract_story_parts,
    is_generic_persona,
    is_low_information,
    make_content_signature,
    normalize_persona,
    normalize_whitespace,
    parse_jsonl,
    persona_allowed,
    resolve_raw_input,
    synthesize_title,
    top_templates,
    write_jsonl,
)


def _normalize_one(line_no: int, raw: dict[str, Any]) -> tuple[dict[str, Any] | None, dict[str, Any] | None, dict[str, Any] | None]:
    original_domain = str(raw.get("domain") or "").strip()
    domain = canonicalize_domain(original_domain)
    if not domain:
        return None, {
            "line": line_no,
            "reason_codes": ["invalid_domain"],
            "original_domain": original_domain,
            "record": raw,
        }, None

    raw_story = normalize_whitespace(raw.get("story") or "")
    raw_body = normalize_whitespace(raw.get("body") or "")
    raw_title = normalize_whitespace(raw.get("title") or "")
    raw_persona = normalize_whitespace(raw.get("persona") or "")

    has_story_style = "as a" in normalize_whitespace((raw_story or raw_body)).lower()
    missing_core_raw = not raw_title or not raw_persona or not raw_body
    thin = bool(has_story_style and missing_core_raw)

    record = dict(raw)
    record["body"] = normalize_whitespace(record.get("body") or record.get("story") or "")
    record["story"] = normalize_whitespace(record.get("story") or record.get("body") or "")
    record["title"] = normalize_whitespace(record.get("title") or "")
    record["persona"] = normalize_whitespace(record.get("persona") or "")
    record["journey"] = normalize_whitespace(record.get("journey") or "general")
    record["source"] = normalize_whitespace(record.get("source") or "")
    record["acceptance_criteria"] = ensure_list_of_strings(record.get("acceptance_criteria"))
    record["process_flow"] = ensure_list_of_strings(record.get("process_flow"))

    derived_fields = {
        "title": False,
        "persona": False,
        "business_objective": False,
        "tags": False,
        "acceptance_criteria": False,
    }

    persona_from_story, want_clause, sothat_clause = extract_story_parts(record.get("story") or record.get("body") or "")

    if thin and not record["persona"] and persona_from_story:
        record["persona"] = persona_from_story
        derived_fields["persona"] = True

    if thin and not record["title"]:
        generated_title = synthesize_title(want_clause)
        if generated_title:
            record["title"] = generated_title
            derived_fields["title"] = True

    if thin and not normalize_whitespace(record.get("business_objective", "")) and sothat_clause:
        record["business_objective"] = sothat_clause
        derived_fields["business_objective"] = True

    record["domain"] = domain
    record["persona"] = normalize_whitespace(record.get("persona") or "")
    record["tags"] = derive_tags(
        domain=domain,
        journey=record["journey"],
        title=record["title"],
        body=record["body"],
        existing=ensure_list_of_strings(record.get("tags")),
    )
    if not ensure_list_of_strings(raw.get("tags")):
        derived_fields["tags"] = True

    if thin and not record["acceptance_criteria"]:
        record["acceptance_criteria"] = []
        derived_fields["acceptance_criteria"] = False

    source_quality = "thin" if thin else "rich"
    schema_variant = "story_only" if thin else "canonical"
    schema_repair_variant = "story_only_repaired" if thin else "canonical"

    reason_invalid: list[str] = []
    reason_low_quality: list[str] = []

    for field in REQUIRED_FIELDS:
        value = record.get(field)
        missing = value is None or (not isinstance(value, list) and str(value).strip() == "")
        if missing:
            reason_invalid.append(f"missing_{field}")

    persona_norm = normalize_persona(record.get("persona"))
    if is_generic_persona(persona_norm):
        reason_low_quality.append("generic_persona")
    elif not persona_allowed(domain, persona_norm):
        reason_low_quality.append("persona_not_allowlisted")

    if not record.get("title"):
        reason_low_quality.append("title_generation_failed")
    if is_low_information(record):
        reason_low_quality.append("low_information")

    # Thin repaired stories can be indexed as silver unless they trigger hard quality failures.
    hard_low_quality_reasons = {
        "generic_persona",
        "persona_not_allowlisted",
        "title_generation_failed",
        "low_information",
    }
    hard_failures = sorted(set(reason_low_quality).intersection(hard_low_quality_reasons))

    normalized = {
        "schema_version": "story-corpus/v2",
        "id": normalize_whitespace(record.get("id") or ""),
        "domain": domain,
        "journey": record["journey"],
        "persona": record["persona"],
        "agent": normalize_whitespace(record.get("agent") or "ba"),
        "kind": normalize_whitespace(record.get("kind") or "story"),
        "title": record["title"],
        "body": record["body"],
        "story": record["story"],
        "business_objective": normalize_whitespace(record.get("business_objective") or ""),
        "process_flow": record["process_flow"],
        "acceptance_criteria": record["acceptance_criteria"],
        "tags": record["tags"],
        "source": record["source"],
        "source_quality": source_quality,
        "schema_variant": schema_variant,
        "schema_repair_variant": schema_repair_variant,
        "derived_fields": derived_fields,
        "content_signature": make_content_signature(
            record["title"],
            record["body"],
            record["acceptance_criteria"],
        ),
    }
    normalized["completeness_score"] = completeness_score(normalized)

    if reason_invalid:
        return None, {
            "line": line_no,
            "reason_codes": sorted(set(reason_invalid)),
            "record": normalized,
        }, None

    if hard_failures:
        low = {
            "line": line_no,
            "reason_codes": hard_failures,
            "record": normalized,
        }
        normalized["indexable"] = False
        return normalized, None, low

    normalized["indexable"] = True
    return normalized, None, None


def run_normalize(input_path: Path, output_dir: Path) -> dict[str, Any]:
    rows = parse_jsonl(input_path)

    normalized_rows: list[dict[str, Any]] = []
    quarantine_schema: list[dict[str, Any]] = []
    quarantine_invalid: list[dict[str, Any]] = []
    quarantine_low_quality: list[dict[str, Any]] = []

    for line_no, obj, err in rows:
        if err or obj is None:
            quarantine_schema.append({"line": line_no, "reason_codes": [err or "schema_error"]})
            continue
        normalized, invalid, low = _normalize_one(line_no, obj)
        if invalid:
            quarantine_invalid.append(invalid)
            continue
        if normalized:
            normalized_rows.append(normalized)
        if low:
            quarantine_low_quality.append(low)

    normalized_path = output_dir / "all.normalized.jsonl"
    invalid_path = output_dir / "quarantine.invalid.jsonl"
    low_path = output_dir / "quarantine.low_quality.jsonl"
    schema_path = output_dir / "quarantine.schema.jsonl"

    write_jsonl(normalized_path, normalized_rows)
    write_jsonl(invalid_path, quarantine_invalid)
    write_jsonl(low_path, quarantine_low_quality)
    write_jsonl(schema_path, quarantine_schema)

    domain_before = Counter(str((obj or {}).get("domain") or "").strip().lower() for _, obj, _ in rows if obj)
    domain_after = Counter(r["domain"] for r in normalized_rows)
    persona_by_domain: dict[str, Counter] = {}
    for r in normalized_rows:
        persona_by_domain.setdefault(r["domain"], Counter())[r["persona"].lower() or "<empty>"] += 1

    signatures = [r["content_signature"] for r in normalized_rows if r.get("indexable")]
    signature_counts = Counter(signatures)
    exact_dups = sum(v - 1 for v in signature_counts.values() if v > 1)
    exact_dup_ratio = (exact_dups / max(1, len(signatures)))

    report = {
        "input": str(input_path),
        "rows_total": len(rows),
        "rows_normalized": len(normalized_rows),
        "rows_indexable": sum(1 for r in normalized_rows if r.get("indexable")),
        "quarantine_invalid": len(quarantine_invalid),
        "quarantine_low_quality": len(quarantine_low_quality),
        "quarantine_schema": len(quarantine_schema),
        "missing_field_counts": {
            field: sum(1 for q in quarantine_invalid if f"missing_{field}" in q.get("reason_codes", []))
            for field in REQUIRED_FIELDS
        },
        "empty_persona_count": sum(1 for r in normalized_rows if not r.get("persona")),
        "persona_distribution_per_domain": {
            d: [{"persona": p, "count": c} for p, c in counter.most_common(20)]
            for d, counter in persona_by_domain.items()
        },
        "exact_duplicate_ratio": round(exact_dup_ratio, 6),
        "near_duplicate_ratio": None,
        "domain_distribution_before": dict(sorted(domain_before.items())),
        "domain_distribution_after": dict(sorted(domain_after.items())),
        "top_repeated_title_templates": top_templates(normalized_rows, "title", top_n=20),
        "top_repeated_body_templates": top_templates(normalized_rows, "body", top_n=20),
        "top_repeated_process_flow_templates": top_templates(normalized_rows, "process_flow", top_n=20),
        "top_repeated_acceptance_templates": top_templates(normalized_rows, "acceptance_criteria", top_n=20),
    }

    (output_dir / "audit_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Normalize mixed story corpus into canonical schema")
    parser.add_argument("--input", type=str, default=None, help="Path to raw JSONL")
    parser.add_argument(
        "--output-dir",
        type=str,
        default=str(Path(__file__).resolve().parents[1] / "data" / "normalized"),
        help="Output directory for normalized artifacts",
    )
    args = parser.parse_args()

    ensure_dirs()
    input_path = resolve_raw_input(args.input)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    report = run_normalize(input_path, output_dir)
    print(json.dumps({"ok": True, "rows_normalized": report["rows_normalized"], "output_dir": str(output_dir)}, indent=2))


if __name__ == "__main__":
    main()
