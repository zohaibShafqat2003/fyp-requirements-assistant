from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from rag.scripts.operational_verify import run_verify


CANONICAL_DOMAINS = {"hospital", "finance", "ecommerce"}
DOMAIN_ALIASES = {
    "healthcare": "hospital",
    "hospital management": "hospital",
    "banking": "finance",
    "financial services": "finance",
    "e-commerce": "ecommerce",
    "ecommerce": "ecommerce",
}


def _norm(value: Any) -> str:
    return str(value or "").strip().lower()


def _canonical_domain(value: Any) -> str | None:
    raw = _norm(value)
    if not raw:
        return None
    if raw in CANONICAL_DOMAINS:
        return raw
    if raw in DOMAIN_ALIASES:
        return DOMAIN_ALIASES[raw]
    # Loose matching for demo logs.
    if "hosp" in raw or "clinic" in raw:
        return "hospital"
    if "finan" in raw or "bank" in raw:
        return "finance"
    if "commerce" in raw or "shop" in raw or "retail" in raw:
        return "ecommerce"
    return None


def _iter_jsonl(path: Path) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                out.append(obj)
    return out


def _pick_latest_trace(trace_dir: Path) -> Path:
    files = sorted(trace_dir.glob("*.trace.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not files:
        raise FileNotFoundError(f"No trace files found under {trace_dir}")
    return files[0]


def _extract_hits(data: dict[str, Any]) -> list[dict[str, Any]]:
    candidates = [
        data.get("hits"),
        data.get("preview"),
        data.get("rag_hits"),
        data.get("top_hits"),
    ]
    for c in candidates:
        if isinstance(c, list):
            return [h for h in c if isinstance(h, dict)]
    return []


def build_live_domain_consistency(*, trace_file: Path, expected_domain: str | None = None) -> dict[str, Any]:
    events = _iter_jsonl(trace_file)

    inferred_expected = _canonical_domain(expected_domain)
    checked_references = 0
    mismatches: list[dict[str, Any]] = []

    used_domain_consistency_payload = False

    for e in events:
        etype = _norm(e.get("type"))
        data = e.get("data") if isinstance(e.get("data"), dict) else {}

        if inferred_expected is None and etype == "domain_detected":
            inferred_expected = _canonical_domain(data.get("domain"))

        # Prefer explicit domain consistency payload if emitted by validator.
        dc_direct = data.get("domain_consistency")
        rg = data.get("rag_grounding") if isinstance(data.get("rag_grounding"), dict) else None
        dc_nested = rg.get("domain_consistency") if isinstance(rg, dict) else None
        dc = dc_direct if isinstance(dc_direct, dict) else dc_nested if isinstance(dc_nested, dict) else None
        if isinstance(dc, dict):
            used_domain_consistency_payload = True
            checked_references += int(dc.get("checked_references") or 0)
            for mm in list(dc.get("mismatches") or []):
                if isinstance(mm, dict):
                    mismatches.append(mm)
            continue

        # Fallback: infer from RAG hit domains if present in traces.
        hits = _extract_hits(data)
        if not hits or inferred_expected is None:
            continue

        for h in hits:
            ev_domain = _canonical_domain(h.get("domain") or h.get("evidence_domain") or h.get("source_domain"))
            if ev_domain is None:
                continue
            checked_references += 1
            if ev_domain != inferred_expected:
                mismatches.append(
                    {
                        "event_type": etype,
                        "evidence_id": h.get("id") or h.get("evidence_id"),
                        "expected_domain": inferred_expected,
                        "evidence_domain": ev_domain,
                    }
                )

    return {
        "sample_source": str(trace_file),
        "expected_domain": inferred_expected,
        "checked_references": checked_references,
        "mismatch_count": len(mismatches),
        "mismatches": mismatches[:200],
        "events_total": len(events),
        "used_domain_consistency_payload": used_domain_consistency_payload,
        "pass": bool(checked_references > 0 and len(mismatches) == 0),
    }


def _load_or_generate_live_manifest_hashes(*, path: Path | None, build_summary_path: Path, default_output: Path) -> Path:
    if path is not None and path.exists():
        return path

    build = json.loads(build_summary_path.read_text(encoding="utf-8"))
    hashes = dict(build.get("manifest_hashes") or {})
    default_output.parent.mkdir(parents=True, exist_ok=True)
    default_output.write_text(json.dumps(hashes, indent=2), encoding="utf-8")
    return default_output


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Read live trace logs, generate domain-consistency evidence, and run operational verification"
    )
    parser.add_argument(
        "--workspace-root",
        default=str(Path(__file__).resolve().parents[4]),
        help="Workspace root path",
    )
    parser.add_argument(
        "--trace-file",
        default=None,
        help="Specific trace .jsonl file to analyze (default: latest in trace dir)",
    )
    parser.add_argument(
        "--trace-dir",
        default=str(Path(__file__).resolve().parents[2] / "data" / "traces"),
        help="Trace directory used when --trace-file is omitted",
    )
    parser.add_argument(
        "--expected-domain",
        default=None,
        help="Optional expected canonical domain override (hospital|finance|ecommerce)",
    )
    parser.add_argument(
        "--build-summary",
        default=str(Path(__file__).resolve().parents[1] / "build" / "build_all_indices_20260319-Phase2B.json"),
    )
    parser.add_argument(
        "--golden-pins",
        default=str(Path(__file__).resolve().parents[4] / "docs" / "rag" / "golden_run_pins_20260320.json"),
    )
    parser.add_argument(
        "--audit-report",
        default=str(Path(__file__).resolve().parents[1] / "data" / "normalized" / "audit_report.json"),
    )
    parser.add_argument(
        "--latency-report",
        default=str(Path(__file__).resolve().parents[4] / "docs" / "rag" / "latency_p95_report.json"),
    )
    parser.add_argument(
        "--quality-report",
        default=None,
        help="Optional quality report with rag_grounding section",
    )
    parser.add_argument(
        "--live-manifest-hashes",
        default=None,
        help="Optional path to live manifest hashes JSON; if missing, generated from build summary",
    )
    parser.add_argument(
        "--out-domain-consistency",
        default=str(Path(__file__).resolve().parents[4] / "docs" / "rag" / "live_domain_consistency.from_logs.json"),
        help="Output JSON for extracted domain consistency evidence",
    )
    parser.add_argument(
        "--out-evidence-summary",
        default=str(Path(__file__).resolve().parents[4] / "docs" / "rag" / "operational_evidence_summary.json"),
        help="Output JSON for operational verifier summary",
    )
    parser.add_argument("--p95-budget-ms", type=float, default=25.0)
    args = parser.parse_args()

    workspace_root = Path(args.workspace_root)
    trace_file = Path(args.trace_file) if args.trace_file else _pick_latest_trace(Path(args.trace_dir))
    build_summary = Path(args.build_summary)

    live_dc = build_live_domain_consistency(trace_file=trace_file, expected_domain=args.expected_domain)

    out_dc = Path(args.out_domain_consistency)
    out_dc.parent.mkdir(parents=True, exist_ok=True)
    out_dc.write_text(json.dumps(live_dc, indent=2), encoding="utf-8")

    generated_live_manifest_path = workspace_root / "docs" / "rag" / "live_manifest_hashes.from_build.json"
    live_manifest_path = _load_or_generate_live_manifest_hashes(
        path=Path(args.live_manifest_hashes) if args.live_manifest_hashes else None,
        build_summary_path=build_summary,
        default_output=generated_live_manifest_path,
    )

    report = run_verify(
        workspace_root=workspace_root,
        build_summary_path=build_summary,
        golden_pin_path=Path(args.golden_pins),
        audit_report_path=Path(args.audit_report),
        latency_report_path=Path(args.latency_report),
        quality_report_path=Path(args.quality_report) if args.quality_report else None,
        p95_budget_ms=float(args.p95_budget_ms),
        live_manifest_hashes_path=live_manifest_path,
        live_domain_consistency_path=out_dc,
        output_path=Path(args.out_evidence_summary),
    )

    print(
        json.dumps(
            {
                "ok": True,
                "trace_file": str(trace_file),
                "domain_consistency_output": str(out_dc),
                "live_manifest_hashes_used": str(live_manifest_path),
                "evidence_summary_output": str(args.out_evidence_summary),
                "domain_consistency_checked": live_dc["checked_references"],
                "domain_consistency_mismatches": live_dc["mismatch_count"],
                "recommendation": report["summary"]["recommendation"],
                "required_pass": report["summary"]["required_pass"],
                "required_fail": report["summary"]["required_fail"],
                "required_unknown": report["summary"]["required_unknown"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
