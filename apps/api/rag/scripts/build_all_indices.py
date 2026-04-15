from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from rag.builder import build_index_offline


DEFAULT_DOMAINS = ["hospital", "finance", "ecommerce"]

GATE_MAX_NULL_RATE = 0.05
GATE_MAX_DUPLICATE_TITLE_RATIO = 0.10
GATE_MAX_TOP_FAMILY_DOMINANCE_RATIO = 0.05
GATE_MIN_ROWS = {
    "hospital": 300,
    "finance": 100,
    "ecommerce": 80,
}

GENERIC_TITLE_TERMS = {
    "save",
    "time",
    "reduce",
    "errors",
    "improve",
    "system",
    "patient",
    "medical",
    "information",
    "viewing",
    "generation",
    "processing",
}


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rows.append(json.loads(line))
    return rows


def _norm(text: str) -> str:
    return " ".join(str(text or "").strip().lower().split())


def _title_family(title: str) -> str:
    toks = [t for t in _norm(title).split(" ") if t and t not in GENERIC_TITLE_TERMS]
    if not toks:
        toks = [t for t in _norm(title).split(" ") if t]
    return "_".join(toks[:4])


def _family_key(row: dict[str, Any]) -> tuple[str, str, str, str, str]:
    return (
        str(row.get("domain") or "").strip().lower(),
        str(row.get("persona") or "").strip().lower(),
        str(row.get("journey") or "").strip().lower(),
        _norm(str(row.get("business_objective") or ""))[:80],
        _title_family(str(row.get("title") or "")),
    )


def _domain_quality_gates(data_root: Path) -> None:
    for domain in DEFAULT_DOMAINS:
        stories_path = data_root / domain / "stories.jsonl"
        if not stories_path.exists():
            raise RuntimeError(f"Phase 12 gates failed: missing domain file {stories_path}")

        rows = _load_jsonl(stories_path)
        if len(rows) < GATE_MIN_ROWS[domain]:
            raise RuntimeError(
                f"Phase 12 gates failed: {domain} row count {len(rows)} < minimum {GATE_MIN_ROWS[domain]}"
            )

        journey_null = sum(1 for r in rows if not str(r.get("journey") or "").strip())
        persona_null = sum(1 for r in rows if not str(r.get("persona") or "").strip())
        journey_null_rate = journey_null / max(1, len(rows))
        persona_null_rate = persona_null / max(1, len(rows))

        title_counts: dict[str, int] = {}
        for r in rows:
            t = str(r.get("title") or "").strip().lower()
            if not t:
                continue
            title_counts[t] = title_counts.get(t, 0) + 1
        duplicate_titles = sum(v - 1 for v in title_counts.values() if v > 1)
        duplicate_ratio = duplicate_titles / max(1, len(rows))

        if journey_null_rate > GATE_MAX_NULL_RATE:
            raise RuntimeError(
                f"Phase 12 gates failed: {domain} journey null rate {journey_null_rate:.3f} > {GATE_MAX_NULL_RATE:.2f}"
            )
        if persona_null_rate > GATE_MAX_NULL_RATE:
            raise RuntimeError(
                f"Phase 12 gates failed: {domain} persona null rate {persona_null_rate:.3f} > {GATE_MAX_NULL_RATE:.2f}"
            )
        if duplicate_ratio > GATE_MAX_DUPLICATE_TITLE_RATIO:
            raise RuntimeError(
                f"Phase 12 gates failed: {domain} duplicate title ratio {duplicate_ratio:.3f} > {GATE_MAX_DUPLICATE_TITLE_RATIO:.2f}"
            )

        family_counts: dict[tuple[str, str, str, str, str], int] = {}
        generic_like_count = 0
        for r in rows:
            fk = _family_key(r)
            family_counts[fk] = family_counts.get(fk, 0) + 1
            if len([t for t in _norm(str(r.get("title") or "")).split(" ") if t not in GENERIC_TITLE_TERMS]) <= 2:
                generic_like_count += 1

        top_family = max(family_counts.values()) if family_counts else 0
        top_family_ratio = top_family / max(1, len(rows))
        if top_family_ratio > GATE_MAX_TOP_FAMILY_DOMINANCE_RATIO:
            raise RuntimeError(
                f"Phase 12 gates failed: {domain} top family dominance {top_family_ratio:.3f} > {GATE_MAX_TOP_FAMILY_DOMINANCE_RATIO:.2f}"
            )

        generic_ratio = generic_like_count / max(1, len(rows))
        if generic_ratio > 0.20:
            print(
                f"Phase 12 warning: {domain} generic-title pressure high ({generic_ratio:.3f}); "
                "consider stronger title sharpening before rebuild."
            )


def _validate_phase1_gates(data_root: Path) -> None:
    normalized = data_root / "normalized"
    required_files = [
        normalized / "all.normalized.jsonl",
        normalized / "audit_report.json",
        normalized / "duplicates.exact.jsonl",
        normalized / "duplicates.near.jsonl",
        normalized / "quarantine.invalid.jsonl",
        normalized / "quarantine.low_quality.jsonl",
        normalized / "quarantine.schema.jsonl",
        normalized / "quarantine.template_duplicates.jsonl",
        data_root / "hospital" / "stories.jsonl",
        data_root / "finance" / "stories.jsonl",
        data_root / "ecommerce" / "stories.jsonl",
    ]

    missing = [str(p) for p in required_files if not p.exists()]
    if missing:
        raise RuntimeError(
            "Phase 1 gates failed: required pipeline outputs are missing: "
            + ", ".join(missing)
        )

    audit = json.loads((normalized / "audit_report.json").read_text(encoding="utf-8"))
    mfc = dict(audit.get("missing_field_counts") or {})
    missing_required = {k: int(v) for k, v in mfc.items() if int(v) != 0}
    if missing_required:
        raise RuntimeError(
            f"Phase 1 gates failed: missing required fields detected: {missing_required}"
        )

    empty_persona = int(audit.get("empty_persona_count") or 0)
    if empty_persona != 0:
        raise RuntimeError(
            f"Phase 1 gates failed: empty_persona_count must be 0, got {empty_persona}"
        )

    domain_after = set((audit.get("domain_distribution_after") or {}).keys())
    if domain_after != {"hospital", "finance", "ecommerce"}:
        raise RuntimeError(
            "Phase 1 gates failed: canonical domain labels are not exactly "
            f"hospital/finance/ecommerce, got {sorted(domain_after)}"
        )

    near_ratio = float(audit.get("near_duplicate_ratio") or 0.0)
    if near_ratio > 0.15:
        raise RuntimeError(
            f"Phase 1 gates failed: near_duplicate_ratio must be <= 0.15, got {near_ratio:.6f}"
        )

    _domain_quality_gates(data_root)


def run_build_all(
    domains: list[str],
    build_root: Path,
    index_version: str | None,
) -> dict[str, Any]:
    version = index_version or datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")

    results: dict[str, Any] = {
        "index_version": version,
        "build_root": str(build_root),
        "domains": {},
        "manifest_hashes": {},
    }

    for domain in domains:
        manifest_hash = build_index_offline(
            domain=domain,
            index_version=version,
            build_dir=build_root,
        )
        results["domains"][domain] = {
            "manifest_hash": manifest_hash,
        }
        results["manifest_hashes"][domain] = manifest_hash

    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Build FAISS indexes for all domains")
    parser.add_argument(
        "--domains",
        nargs="+",
        default=DEFAULT_DOMAINS,
        help="Domain list to build (default: hospital finance ecommerce)",
    )
    parser.add_argument(
        "--index-version",
        default=None,
        help="Immutable index version used for all requested domains",
    )
    parser.add_argument(
        "--build-root",
        default=str(Path(__file__).resolve().parents[1] / "build"),
        help="Root build directory",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Optional path to write build summary JSON",
    )
    parser.add_argument(
        "--skip-phase1-gates",
        action="store_true",
        help="Skip Phase 1 pre-build gate checks (not recommended)",
    )
    args = parser.parse_args()

    build_root = Path(args.build_root)
    build_root.mkdir(parents=True, exist_ok=True)

    if not args.skip_phase1_gates:
        data_root = Path(__file__).resolve().parents[1] / "data"
        _validate_phase1_gates(data_root)

    summary = run_build_all(
        domains=[d.strip().lower() for d in args.domains],
        build_root=build_root,
        index_version=args.index_version,
    )

    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
