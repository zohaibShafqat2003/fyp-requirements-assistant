from __future__ import annotations

import argparse
import json
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

from rag.scripts._pipeline_common import normalize_text_det, write_jsonl  # type: ignore


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rows.append(json.loads(line))
    return rows


def _fingerprint(record: dict[str, Any]) -> str:
    ac = record.get("acceptance_criteria") or []
    ac_text = " | ".join(normalize_text_det(str(x)) for x in ac)
    return normalize_text_det(f"{record.get('title', '')} || {record.get('body', '')} || {ac_text}")


def _token_jaccard(a: str, b: str) -> float:
    sa = set(x for x in a.split(" ") if x)
    sb = set(x for x in b.split(" ") if x)
    if not sa and not sb:
        return 1.0
    inter = len(sa.intersection(sb))
    union = len(sa.union(sb))
    return float(inter / union) if union else 0.0


def run_near_dedupe(normalized_dir: Path, candidate_threshold: float, strong_threshold: float) -> dict[str, Any]:
    input_path = normalized_dir / "all.exact_deduped.jsonl"
    rows = _load_jsonl(input_path)

    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)  # type: ignore
    for r in rows:
        groups[(str(r.get("domain")), str(r.get("journey")))].append(r)

    kept: list[dict[str, Any]] = []
    near_dups: list[dict[str, Any]] = []

    for key in sorted(groups.keys()):
        recs = sorted(groups[key], key=lambda r: str(r.get("id", "")))
        fps = [_fingerprint(r) for r in recs]
        dropped = [False] * len(recs)

        for i in range(len(recs)):
            if dropped[i]:
                continue
            rep = recs[i]
            kept.append(rep)
            for j in range(i + 1, len(recs)):
                if dropped[j]:  # type: ignore
                    continue
                jac = _token_jaccard(fps[i], fps[j])  # type: ignore
                if jac < candidate_threshold:
                    continue
                seq = SequenceMatcher(a=fps[i], b=fps[j]).ratio()  # type: ignore
                sim = max(jac, seq)
                if sim >= strong_threshold:
                    dropped[j] = True
                    near_dups.append(
                        {
                            "reason_codes": ["near_duplicate"],
                            "duplicate_of": rep.get("id"),
                            "similarity": round(sim, 6),  # type: ignore
                            "domain": rep.get("domain"),
                            "journey": rep.get("journey"),
                            "record": recs[j],  # type: ignore
                        }
                    )

    kept_sorted = sorted(kept, key=lambda r: (str(r.get("domain")), str(r.get("journey")), str(r.get("id"))))

    write_jsonl(normalized_dir / "all.near_deduped.jsonl", kept_sorted)
    write_jsonl(normalized_dir / "duplicates.near.jsonl", near_dups)

    # Append near duplicates into template duplicate quarantine file.
    template_path = normalized_dir / "quarantine.template_duplicates.jsonl"
    existing: list[dict[str, Any]] = []
    if template_path.exists():
        existing = _load_jsonl(template_path)
    write_jsonl(template_path, [*existing, *near_dups])

    report = {
        "input_rows": len(rows),
        "kept_rows": len(kept_sorted),
        "near_duplicates": len(near_dups),
        "candidate_threshold": candidate_threshold,
        "strong_threshold": strong_threshold,
        "near_duplicate_ratio": round(len(near_dups) / max(1, len(rows)), 6),  # type: ignore
    }

    # Keep audit metrics in one place for Phase 1 sign-off.
    audit_path = normalized_dir / "audit_report.json"
    if audit_path.exists():
        try:
            audit = json.loads(audit_path.read_text(encoding="utf-8"))
            audit["near_duplicate_ratio"] = report["near_duplicate_ratio"]
            audit_path.write_text(json.dumps(audit, indent=2), encoding="utf-8")
        except (json.JSONDecodeError, OSError):
            # Do not fail dedupe if audit report is malformed or unreadable.
            pass

    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Near duplicate dedupe for normalized corpus")
    parser.add_argument(
        "--normalized-dir",
        type=str,
        default=str(Path(__file__).resolve().parents[1] / "data" / "normalized"),
    )
    parser.add_argument("--candidate-threshold", type=float, default=0.90)
    parser.add_argument("--strong-threshold", type=float, default=0.93)
    args = parser.parse_args()

    report = run_near_dedupe(Path(args.normalized_dir), args.candidate_threshold, args.strong_threshold)
    print(json.dumps({"ok": True, **report}, indent=2))


if __name__ == "__main__":
    main()
