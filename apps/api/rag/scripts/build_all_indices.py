from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from rag.builder import build_index_offline


DEFAULT_DOMAINS = ["hospital", "finance", "ecommerce"]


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
