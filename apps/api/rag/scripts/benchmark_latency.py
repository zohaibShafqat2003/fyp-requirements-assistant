from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean
from time import perf_counter
from typing import Any

from rag.index import search_with_pinned_index
from rag.models import RagSearchFilters
import rag.index as rag_index

DEFAULT_QUERY_FILES = [
    "hospital_queries.json",
    "finance_queries.json",
    "ecommerce_queries.json",
]


def _pctl(sorted_values: list[float], pct: float) -> float:
    if not sorted_values:
        return 0.0
    if len(sorted_values) == 1:
        return float(sorted_values[0])
    rank = (len(sorted_values) - 1) * pct
    lo = int(rank)
    hi = min(lo + 1, len(sorted_values) - 1)
    frac = rank - lo
    return float(sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * frac)


def _load_eval_queries(eval_dir: Path, query_files: list[str]) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for filename in query_files:
        payload = json.loads((eval_dir / filename).read_text(encoding="utf-8"))
        domain = str(payload["domain"])
        for q in payload.get("queries", []):
            entries.append(
                {
                    "domain": domain,
                    "id": str(q["id"]),
                    "query": str(q["query"]),
                    "filters": dict(q.get("filters") or {}),
                }
            )
    return entries


def _load_build_summary(path: Path) -> dict[str, str]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return {str(k): str(v) for k, v in (data.get("manifest_hashes") or {}).items()}


def _run_mode(
    *,
    mode_name: str,
    queries: list[dict[str, Any]],
    pinned_hashes: dict[str, str],
    k: int,
    hybrid: bool,
    mmr: bool,
) -> dict[str, Any]:
    rag_index.HYBRID_ENABLED_BY_DEFAULT = hybrid
    rag_index.MMR_ENABLED_BY_DEFAULT = mmr

    per_domain_lat: dict[str, list[float]] = {}
    all_lat: list[float] = []

    # Warm each domain once so loader/model cold-start costs do not dominate p95.
    warmup_done: set[str] = set()
    for q in queries:
        domain = str(q["domain"])
        if domain in warmup_done:
            continue
        filters = dict(q.get("filters") or {})
        rf = RagSearchFilters(
            domain=domain,
            journey=filters.get("journey"),
            persona=filters.get("persona"),
            tags=filters.get("tags"),
        )
        search_with_pinned_index(
            query=q["query"],
            filters=rf,
            k=k,
            pinned_manifest_hash=pinned_hashes.get(domain),
        )
        warmup_done.add(domain)

    for q in queries:
        domain = str(q["domain"])
        filters = dict(q.get("filters") or {})
        rf = RagSearchFilters(
            domain=domain,
            journey=filters.get("journey"),
            persona=filters.get("persona"),
            tags=filters.get("tags"),
        )

        t0 = perf_counter()
        search_with_pinned_index(
            query=q["query"],
            filters=rf,
            k=k,
            pinned_manifest_hash=pinned_hashes.get(domain),
        )
        latency_ms = (perf_counter() - t0) * 1000.0

        per_domain_lat.setdefault(domain, []).append(latency_ms)
        all_lat.append(latency_ms)

    def _stats(values: list[float]) -> dict[str, float]:
        vs = sorted(values)
        return {
            "count": float(len(vs)),
            "mean_ms": round(mean(vs), 3) if vs else 0.0,
            "p50_ms": round(_pctl(vs, 0.50), 3),
            "p95_ms": round(_pctl(vs, 0.95), 3),
            "p99_ms": round(_pctl(vs, 0.99), 3),
            "max_ms": round(vs[-1], 3) if vs else 0.0,
        }

    return {
        "mode": mode_name,
        "config": {
            "hybrid_enabled": hybrid,
            "mmr_enabled": mmr,
            "k": k,
        },
        "overall": _stats(all_lat),
        "by_domain": {d: _stats(v) for d, v in sorted(per_domain_lat.items())},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark retrieval latency and report p95")
    parser.add_argument(
        "--eval-dir",
        default=str(Path(__file__).resolve().parents[1] / "eval"),
        help="Directory containing *_queries.json files",
    )
    parser.add_argument(
        "--query-files",
        nargs="+",
        default=DEFAULT_QUERY_FILES,
        help="Eval query files under --eval-dir",
    )
    parser.add_argument(
        "--build-summary",
        default=str(
            Path(__file__).resolve().parents[1] / "build" / "build_all_indices_20260319-Phase2B.json"
        ),
        help="Build summary JSON containing pinned manifest hashes",
    )
    parser.add_argument("--k", type=int, default=10)
    parser.add_argument(
        "--output",
        default=str(Path(__file__).resolve().parents[4] / "docs" / "rag" / "latency_p95_report.json"),
        help="Output JSON report path",
    )
    args = parser.parse_args()

    eval_dir = Path(args.eval_dir)
    build_summary = Path(args.build_summary)
    output = Path(args.output)

    pinned_hashes = _load_build_summary(build_summary)
    queries = _load_eval_queries(eval_dir, list(args.query_files))

    baseline = _run_mode(
        mode_name="baseline_dense_only",
        queries=queries,
        pinned_hashes=pinned_hashes,
        k=args.k,
        hybrid=False,
        mmr=False,
    )
    upgraded = _run_mode(
        mode_name="upgraded_hybrid_mmr",
        queries=queries,
        pinned_hashes=pinned_hashes,
        k=args.k,
        hybrid=True,
        mmr=True,
    )

    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "query_count": len(queries),
        "k": int(args.k),
        "input": {
            "eval_dir": str(eval_dir),
            "query_files": list(args.query_files),
            "build_summary": str(build_summary),
            "pinned_manifest_hashes": pinned_hashes,
        },
        "baseline": baseline,
        "upgraded": upgraded,
        "delta_p95_ms": round(
            float(upgraded["overall"]["p95_ms"]) - float(baseline["overall"]["p95_ms"]), 3
        ),
    }

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(json.dumps({"ok": True, "output": str(output), "query_count": len(queries)}, indent=2))


if __name__ == "__main__":
    main()
