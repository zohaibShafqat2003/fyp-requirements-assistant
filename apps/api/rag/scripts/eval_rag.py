from __future__ import annotations

import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean
from typing import Any

from rag.index import search_with_pinned_index
from rag.models import RagSearchFilters
import rag.index as rag_index


DEFAULT_K = 10
DEFAULT_QUERY_FILES = [
    "hospital_queries.json",
    "finance_queries.json",
    "ecommerce_queries.json",
]


def _load_build_summary(build_summary_path: Path) -> dict[str, str]:
    data = json.loads(build_summary_path.read_text(encoding="utf-8"))
    return {str(k): str(v) for k, v in (data.get("manifest_hashes") or {}).items()}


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
                    "relevant_ids": [str(x) for x in q.get("relevant_ids", [])],
                }
            )
    return entries


def _dcg_binary(hit_ids: list[str], relevant_ids: set[str], k: int) -> float:
    score = 0.0
    for i, item_id in enumerate(hit_ids[:k]):
        rel = 1.0 if item_id in relevant_ids else 0.0
        if rel > 0:
            score += rel / math.log2(i + 2)
    return score


def _mrr(hit_ids: list[str], relevant_ids: set[str]) -> float:
    for i, item_id in enumerate(hit_ids, start=1):
        if item_id in relevant_ids:
            return 1.0 / float(i)
    return 0.0


def _normalize_title(title: str) -> str:
    return " ".join("".join(ch.lower() if ch.isalnum() else " " for ch in title).split())


def _query_metrics(hit_items: list[dict[str, Any]], relevant_ids: list[str], k: int) -> dict[str, float]:
    rel_set = set(relevant_ids)
    hit_ids = [str(h.get("id", "")) for h in hit_items[:k]]

    retrieved_relevant = len([hid for hid in hit_ids if hid in rel_set])
    recall = (retrieved_relevant / max(len(rel_set), 1)) if rel_set else 0.0

    dcg = _dcg_binary(hit_ids, rel_set, k)
    ideal_len = min(len(rel_set), k)
    idcg = sum(1.0 / math.log2(i + 2) for i in range(ideal_len))
    ndcg = (dcg / idcg) if idcg > 0 else 0.0

    mrr = _mrr(hit_ids, rel_set)

    norm_titles = [_normalize_title(str(h.get("title", ""))) for h in hit_items[:k]]
    unique_titles = len(set(t for t in norm_titles if t))
    total_titles = len(norm_titles)
    redundancy_ratio = (
        (total_titles - unique_titles) / total_titles if total_titles > 0 else 0.0
    )

    grounding_ready = len([h for h in hit_items[:k] if str(h.get("content_hash", "")).strip()])
    grounding_coverage = (grounding_ready / len(hit_items[:k])) if hit_items[:k] else 0.0

    return {
        "recall_at_k": recall,
        "mrr": mrr,
        "ndcg_at_k": ndcg,
        "redundancy_ratio": redundancy_ratio,
        "grounding_coverage": grounding_coverage,
    }


def _run_mode(
    mode_name: str,
    queries: list[dict[str, Any]],
    pinned_hashes: dict[str, str],
    k: int,
    hybrid: bool,
    mmr: bool,
) -> dict[str, Any]:
    rag_index.HYBRID_ENABLED_BY_DEFAULT = hybrid
    rag_index.MMR_ENABLED_BY_DEFAULT = mmr

    details: list[dict[str, Any]] = []
    metrics_buckets: dict[str, list[float]] = {
        "recall_at_k": [],
        "mrr": [],
        "ndcg_at_k": [],
        "redundancy_ratio": [],
        "grounding_coverage": [],
    }

    manifest_hashes_observed: dict[str, str] = {}

    for q in queries:
        domain = q["domain"]
        filters = dict(q.get("filters") or {})
        rf = RagSearchFilters(
            domain=domain,
            journey=filters.get("journey"),
            persona=filters.get("persona"),
            tags=filters.get("tags"),
        )
        pinned_hash = pinned_hashes.get(domain)

        hits, _manifest, used_hash = search_with_pinned_index(
            query=q["query"],
            filters=rf,
            k=k,
            pinned_manifest_hash=pinned_hash,
        )
        manifest_hashes_observed[domain] = used_hash

        hit_items = [h.model_dump() for h in hits]
        qm = _query_metrics(hit_items, q["relevant_ids"], k)

        for metric_name, metric_value in qm.items():
            metrics_buckets[metric_name].append(metric_value)

        details.append(
            {
                "domain": domain,
                "query_id": q["id"],
                "query": q["query"],
                "filters": filters,
                "relevant_ids": q["relevant_ids"],
                "top_hit_ids": [str(h.get("id", "")) for h in hit_items[:k]],
                "top_hit_titles": [str(h.get("title", "")) for h in hit_items[:k]],
                **qm,
            }
        )

    aggregates = {
        metric_name: (mean(values) if values else 0.0)
        for metric_name, values in metrics_buckets.items()
    }

    return {
        "mode": mode_name,
        "config": {
            "hybrid_enabled": hybrid,
            "mmr_enabled": mmr,
            "k": k,
        },
        "aggregates": aggregates,
        "manifest_hashes_observed": manifest_hashes_observed,
        "queries": details,
    }


def _compute_delta(before: dict[str, float], after: dict[str, float]) -> dict[str, float]:
    keys = set(before.keys()) | set(after.keys())
    return {k: float(after.get(k, 0.0) - before.get(k, 0.0)) for k in sorted(keys)}


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate baseline vs upgraded RAG retrieval over labeled query sets"
    )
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
    parser.add_argument(
        "--k",
        type=int,
        default=DEFAULT_K,
        help="Top-k cutoff for metrics",
    )
    parser.add_argument(
        "--output",
        default=str(
            Path(__file__).resolve().parents[4]
            / "docs"
            / "rag"
            / "before_vs_after_metrics.json"
        ),
        help="Path to write evaluation output JSON",
    )
    args = parser.parse_args()

    eval_dir = Path(args.eval_dir)
    build_summary_path = Path(args.build_summary)
    output_path = Path(args.output)

    pinned_hashes = _load_build_summary(build_summary_path)
    queries = _load_eval_queries(eval_dir, args.query_files)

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

    result = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "k": args.k,
        "query_count": len(queries),
        "input": {
            "eval_dir": str(eval_dir),
            "query_files": list(args.query_files),
            "build_summary": str(build_summary_path),
            "pinned_manifest_hashes": pinned_hashes,
        },
        "baseline": baseline,
        "upgraded": upgraded,
        "delta": _compute_delta(baseline["aggregates"], upgraded["aggregates"]),
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(result, indent=2), encoding="utf-8")

    print(json.dumps({"ok": True, "output": str(output_path), "query_count": len(queries)}, indent=2))


if __name__ == "__main__":
    main()
