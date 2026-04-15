from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
import re
from typing import Any

from rag.scripts._pipeline_common import ensure_dirs, write_jsonl


_GENERIC_TITLE_TOKENS = {
    "to",
    "for",
    "the",
    "and",
    "a",
    "an",
    "save",
    "time",
    "reduce",
    "errors",
    "improve",
    "patient",
    "system",
}


def _normalize_title_stem(title: str, max_terms: int = 5) -> str:
    toks = [t for t in re.findall(r"[a-z0-9]+", str(title).lower()) if t and t not in _GENERIC_TITLE_TOKENS]
    if not toks:
        toks = [t for t in re.findall(r"[a-z0-9]+", str(title).lower()) if t]
    return "_".join(toks[:max_terms])


def _family_key(record: dict[str, Any]) -> tuple[str, str, str, str]:
    domain = str(record.get("domain") or "").strip().lower()
    journey = str(record.get("journey") or "").strip().lower()
    business_object = str(record.get("business_object") or "").strip().lower()
    if not business_object:
        business_object = str(record.get("business_objective") or "").strip().lower()[:80]
    title_stem = _normalize_title_stem(str(record.get("title") or ""))
    return (domain, journey, business_object, title_stem)


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rows.append(json.loads(line))
    return rows


def _tier(
    record: dict[str, Any],
    title_frequency: int,
    family_frequency: int,
    duplicate_group_count: int,
) -> tuple[str, float, list[str]]:
    derived = record.get("derived_fields") or {}
    reasons: list[str] = []
    ranking_penalty = 0.0

    title_rewritten = bool(derived.get("title"))
    journey_inferred = bool(derived.get("journey"))
    persona_alias_mapped = bool(derived.get("persona"))

    if family_frequency >= 6:
        ranking_penalty += 0.18
        reasons.append("family_frequency_high")
    elif family_frequency >= 4:
        ranking_penalty += 0.10
        reasons.append("family_frequency_medium")

    if duplicate_group_count > 0:
        ranking_penalty += min(0.08, duplicate_group_count * 0.02)
        reasons.append("semantic_duplicate_group")
    if title_rewritten:
        ranking_penalty += 0.06
        reasons.append("title_rewritten")
    if journey_inferred:
        ranking_penalty += 0.04
        reasons.append("journey_inferred")
    if persona_alias_mapped:
        ranking_penalty += 0.02
        reasons.append("persona_alias_mapped")

    ranking_penalty = round(min(0.35, ranking_penalty), 6)

    if str(record.get("source_quality", "")).lower() == "thin":
        return "silver", ranking_penalty, [*reasons, "source_quality_thin"]
    if str(record.get("schema_variant", "")).lower() != "canonical":
        return "silver", ranking_penalty, [*reasons, "schema_variant_non_canonical"]
    if any(
        bool(derived.get(k))
        for k in ["title", "persona", "business_objective", "acceptance_criteria"]
    ):
        return "silver", ranking_penalty, [*reasons, "derived_core_fields"]
    # Domain-specific template-density routing to keep a meaningful silver tier.
    domain = str(record.get("domain"))
    if domain == "hospital" and title_frequency >= 8:
        return "silver", ranking_penalty, [*reasons, "title_frequency_hospital_high"]
    if domain == "finance" and title_frequency >= 4:
        return "silver", ranking_penalty, [*reasons, "title_frequency_finance_high"]
    if family_frequency >= 5:
        return "silver", ranking_penalty, [*reasons, "family_frequency_demote"]
    if domain == "ecommerce":
        # With current corpus cap, this keeps >=50 gold while maximizing silver.
        if str(record.get("source")) in {"C3_P1", "C3_P3"}:
            return "silver", ranking_penalty, [*reasons, "ecommerce_source_policy"]
        return "gold", ranking_penalty, reasons
    if float(record.get("completeness_score", 0.0)) < 0.70:
        return "silver", ranking_penalty, [*reasons, "low_completeness"]
    return "gold", ranking_penalty, reasons


def run_split(normalized_dir: Path, rag_data_dir: Path) -> dict[str, Any]:
    source = normalized_dir / "all.near_deduped.jsonl"
    rows = _load_jsonl(source)

    supported_domains = {"hospital", "finance", "ecommerce"}
    missing_domain = [r for r in rows if not str(r.get("domain") or "").strip()]
    unsupported_domain = [r for r in rows if str(r.get("domain") or "").strip() not in supported_domains]
    if missing_domain:
        raise RuntimeError(f"Split failed: {len(missing_domain)} rows have missing domain labels")
    if unsupported_domain:
        samples = [str(r.get("domain")) for r in unsupported_domain[:5]]
        raise RuntimeError(
            "Split failed: unsupported domain labels found: "
            + ", ".join(samples)
        )

    by_domain: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        by_domain[str(r.get("domain"))].append(r)

    summary: dict[str, dict[str, int]] = {}

    for domain in ["hospital", "finance", "ecommerce"]:
        records = sorted(by_domain.get(domain, []), key=lambda r: str(r.get("id", "")))
        if len(records) == 0:
            raise RuntimeError(f"Split failed: domain '{domain}' has zero rows after split")
        title_counts: dict[str, int] = defaultdict(int)
        family_counts: dict[tuple[str, str, str, str], int] = defaultdict(int)
        duplicate_groups: dict[str, int] = defaultdict(int)
        for r in records:
            title_key = str(r.get("title", "")).strip().lower()
            title_counts[title_key] += 1
            family_counts[_family_key(r)] += 1
            duplicate_groups[str(r.get("duplicate_of") or "")] += 1
        gold: list[dict[str, Any]] = []
        silver: list[dict[str, Any]] = []
        for r in records:
            title_key = str(r.get("title", "")).strip().lower()
            family_key = _family_key(r)
            duplicate_group_count = duplicate_groups.get(str(r.get("duplicate_of") or ""), 0)
            tier, ranking_penalty, pressure_reasons = _tier(
                r,
                title_counts.get(title_key, 0),
                family_counts.get(family_key, 0),
                duplicate_group_count,
            )
            r2 = dict(r)
            r2["quality_tier"] = tier
            r2["ranking_penalty"] = ranking_penalty
            r2["family_frequency"] = family_counts.get(family_key, 0)
            r2["title_stem"] = family_key[-1]
            r2["quality_pressure_reasons"] = pressure_reasons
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
        "missing_domain_rows": len(missing_domain),
        "unsupported_domain_rows": len(unsupported_domain),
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
