from __future__ import annotations

import argparse
import json
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

from rag.scripts._pipeline_common import normalize_text_det, write_jsonl  # type: ignore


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

_SUBFLOW_PATTERNS: list[tuple[str, list[str]]] = [
    ("new_appointment", ["new appointment", "book appointment", "appointment booking"]),
    ("reschedule", ["reschedule", "rebook"]),
    ("cancel", ["cancel", "cancellation"]),
    ("walk_in", ["walk-in", "walk in"]),
    ("assign_doctor", ["assign doctor", "doctor assignment"]),
    ("collect_payment", ["collect payment", "advance payment", "copay", "co-pay"]),
    ("confirm_booking", ["confirm booking", "booking confirmation", "confirm appointment"]),
    ("record_visit", ["record visit", "visit details", "consultation notes"]),
]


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


def _title_family(title: str) -> str:
    toks = [t for t in normalize_text_det(title).split(" ") if t and t not in _GENERIC_TITLE_TOKENS]
    if not toks:
        toks = [t for t in normalize_text_det(title).split(" ") if t]
    return "_".join(toks[:4])


def normalize_title(title: str) -> str:
    # Canonicalized family stem to avoid splitting trivially different punctuation/case variants.
    return _title_family(title)


def _family_key(record: dict[str, Any]) -> tuple[str, str, str, str]:
    business_object = normalize_text_det(str(record.get("business_object") or ""))[:80]
    if not business_object:
        business_object = normalize_text_det(str(record.get("business_objective") or ""))[:80]
    return (
        str(record.get("domain") or "").strip().lower(),
        str(record.get("journey") or "").strip().lower(),
        business_object,
        normalize_title(str(record.get("title") or "")),
    )


def _detect_subflow(record: dict[str, Any]) -> str:
    hay = normalize_text_det(
        " ".join(
            [
                str(record.get("title") or ""),
                str(record.get("body") or ""),
                " ".join(str(x) for x in (record.get("process_flow") or [])),
                " ".join(str(x) for x in (record.get("acceptance_criteria") or [])),
            ]
        )
    )
    for label, hints in _SUBFLOW_PATTERNS:
        if any(h in hay for h in hints):
            return label
    return "general"


def _title_specificity_score(title: str) -> int:
    toks = [t for t in normalize_text_det(title).split(" ") if t]
    if not toks:
        return 0
    generic_hits = sum(1 for t in toks if t in _GENERIC_TITLE_TOKENS)
    return max(0, len(toks) - generic_hits)


def run_near_dedupe(
    normalized_dir: Path,
    candidate_threshold: float,
    strong_threshold: float,
    family_cap: int,
) -> dict[str, Any]:
    input_path = normalized_dir / "all.exact_deduped.jsonl"
    rows = _load_jsonl(input_path)

    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)  # type: ignore
    for r in rows:
        groups[(str(r.get("domain")), str(r.get("journey")))].append(r)

    kept: list[dict[str, Any]] = []
    near_dups: list[dict[str, Any]] = []

    def score_row(record: dict[str, Any]) -> tuple[Any, ...]:
        return (
            float(record.get("completeness_score", 0.0)),
            len(record.get("acceptance_criteria") or []),
            1 if str(record.get("quality_tier") or "").lower() == "gold" else 0,
            _title_specificity_score(str(record.get("title") or "")),
            len(normalize_text_det(str(record.get("title") or ""))),
            len(record.get("process_flow") or []),
            sum(
                1
                for k in ["journey", "persona", "module", "capability_group", "business_object", "keywords"]
                if bool(str(record.get(k) or "").strip())
            ),
            1 if str(record.get("source_quality", "rich")) == "rich" else 0,
            str(record.get("id", "")),
        )

    for key in sorted(groups.keys()):
        recs = sorted(groups[key], key=score_row, reverse=True)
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

    # Phase C family cap: keep max N representatives per near-duplicate family.
    family_groups: dict[tuple[str, str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in kept:
        family_groups[_family_key(r)].append(r)

    kept_capped: list[dict[str, Any]] = []
    family_cap_dups: list[dict[str, Any]] = []
    family_capped = 0
    kept_distinct_subflows = 0
    max_family_size_before = 0
    max_family_size_after = 0
    for fkey in sorted(family_groups.keys()):
        ranked = sorted(family_groups[fkey], key=score_row, reverse=True)
        max_family_size_before = max(max_family_size_before, len(ranked))
        keep_n = max(1, int(family_cap))
        keep_part = list(ranked[:keep_n])
        kept_subflows = {_detect_subflow(r) for r in keep_part}

        drop_part: list[dict[str, Any]] = []
        for candidate in ranked[keep_n:]:
            subflow = _detect_subflow(candidate)
            if subflow != "general" and subflow not in kept_subflows:
                keep_part.append(candidate)
                kept_subflows.add(subflow)
                kept_distinct_subflows += 1
            else:
                drop_part.append(candidate)

        kept_capped.extend(keep_part)
        max_family_size_after = max(max_family_size_after, len(keep_part))
        family_capped += len(drop_part)
        rep = keep_part[0]
        for dup in drop_part:
            event = {
                "reason_codes": ["near_duplicate_family_cap"],
                "duplicate_of": rep.get("id"),
                "similarity": 1.0,
                "domain": rep.get("domain"),
                "journey": rep.get("journey"),
                "family_key": list(fkey),
                "record": dup,
            }
            near_dups.append(event)
            family_cap_dups.append(event)

    kept_sorted = sorted(kept_capped, key=lambda r: (str(r.get("domain")), str(r.get("journey")), str(r.get("id"))))

    write_jsonl(normalized_dir / "all.near_deduped.jsonl", kept_sorted)
    write_jsonl(normalized_dir / "duplicates.near.jsonl", near_dups)
    write_jsonl(normalized_dir / "duplicates.family_cap.jsonl", family_cap_dups)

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
        "family_capped": family_capped,
        "family_cap_duplicates": len(family_cap_dups),
        "distinct_subflows_kept": kept_distinct_subflows,
        "max_title_family_size_before_cap": max_family_size_before,
        "max_title_family_size_after_cap": max_family_size_after,
        "family_cap": int(max(1, family_cap)),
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
    parser.add_argument("--family-cap", type=int, default=3)
    args = parser.parse_args()

    report = run_near_dedupe(
        Path(args.normalized_dir),
        args.candidate_threshold,
        args.strong_threshold,
        args.family_cap,
    )
    print(json.dumps({"ok": True, **report}, indent=2))


if __name__ == "__main__":
    main()
