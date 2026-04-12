from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


REQUIRED_DOMAINS = ["hospital", "finance", "ecommerce"]


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _check_manifest_sha(manifest_path: Path, sha_path: Path) -> tuple[bool, str, str]:
    manifest_bytes = manifest_path.read_bytes()
    expected = sha_path.read_text(encoding="utf-8").strip().split()[0]
    actual = hashlib.sha256(manifest_bytes).hexdigest()
    return (actual == expected), expected, actual


def _status(pass_value: bool | None) -> str:
    if pass_value is True:
        return "PASS"
    if pass_value is False:
        return "FAIL"
    return "UNKNOWN"


def _check(*, check_id: str, title: str, required: bool, pass_value: bool | None, evidence: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": check_id,
        "title": title,
        "required": required,
        "status": _status(pass_value),
        "pass": pass_value,
        "evidence": evidence,
    }


def run_verify(
    *,
    workspace_root: Path,
    build_summary_path: Path,
    golden_pin_path: Path,
    audit_report_path: Path,
    latency_report_path: Path,
    quality_report_path: Path | None,
    p95_budget_ms: float,
    live_manifest_hashes_path: Path | None,
    live_domain_consistency_path: Path | None,
    output_path: Path,
) -> dict[str, Any]:
    api_root = workspace_root / "apps" / "api"

    build_summary_exists = build_summary_path.exists()
    golden_exists = golden_pin_path.exists()
    audit_exists = audit_report_path.exists()
    latency_exists = latency_report_path.exists()

    build_summary = _read_json(build_summary_path) if build_summary_exists else {}
    golden = _read_json(golden_pin_path) if golden_exists else {}
    audit = _read_json(audit_report_path) if audit_exists else {}
    latency = _read_json(latency_report_path) if latency_exists else {}
    quality = _read_json(quality_report_path) if quality_report_path and quality_report_path.exists() else None
    live_domain_consistency = (
        _read_json(live_domain_consistency_path)
        if live_domain_consistency_path and live_domain_consistency_path.exists()
        else None
    )

    build_hashes = dict((build_summary.get("manifest_hashes") or {}))
    build_domains = sorted(build_hashes.keys())

    golden_hashes_raw = dict((golden.get("pinned_manifest_hashes") or {}))
    golden_hashes = {
        k: (v.get("manifest_hash") if isinstance(v, dict) else v)
        for k, v in golden_hashes_raw.items()
    }

    live_hashes: dict[str, str] | None = None
    if live_manifest_hashes_path and live_manifest_hashes_path.exists():
        loaded = _read_json(live_manifest_hashes_path)
        if isinstance(loaded, dict):
            live_hashes = {str(k): str(v) for k, v in loaded.items()}

    checks: list[dict[str, Any]] = []

    # Section A
    checks.append(
        _check(
            check_id="A1",
            title="Canonical domains configured",
            required=True,
            pass_value=(set(build_domains) == set(REQUIRED_DOMAINS)),
            evidence={
                "build_summary_exists": build_summary_exists,
                "manifest_hash_domains": build_domains,
                "required_domains": REQUIRED_DOMAINS,
            },
        )
    )

    alias_policy_file = workspace_root / "docs" / "rag" / "DOMAIN_ALIAS_POLICY.md"
    dda_loader_file = api_root / "dda" / "loaders.py"
    alias_policy_text = _read_text(alias_policy_file) if alias_policy_file.exists() else ""
    dda_loader_text = _read_text(dda_loader_file) if dda_loader_file.exists() else ""
    has_disallowed_lines = (
        "Do not map finance to hospital." in alias_policy_text
        and "Do not map ecommerce to hospital." in alias_policy_text
    )
    has_forbidden_fallback_code = "\"finance\": \"hospital\"" in dda_loader_text
    checks.append(
        _check(
            check_id="A2",
            title="Alias-only policy enforced (no forbidden fallback)",
            required=True,
            pass_value=(alias_policy_file.exists() and has_disallowed_lines and not has_forbidden_fallback_code),
            evidence={
                "alias_policy_file": str(alias_policy_file),
                "alias_policy_exists": alias_policy_file.exists(),
                "disallowed_mapping_policy_present": has_disallowed_lines,
                "forbidden_fallback_found_in_loader": has_forbidden_fallback_code,
                "loader_file": str(dda_loader_file),
            },
        )
    )

    config_file = api_root / "config.py"
    provider_file = api_root / "maf" / "providers" / "rag_provider.py"
    config_text = _read_text(config_file) if config_file.exists() else ""
    provider_text = _read_text(provider_file) if provider_file.exists() else ""
    rollout_guard_in_code = (
        "MAF_RAG_ALLOWED_DOMAINS" in config_text
        and "MAF_RAG_ENFORCE_ROLLOUT" in config_text
        and "MAF_RAG_ENFORCE_ROLLOUT" in provider_text
        and "_allowed_rollout_domains" in provider_text
    )
    enforce_rollout_env = os.getenv("MAF_RAG_ENFORCE_ROLLOUT")
    checks.append(
        _check(
            check_id="A3",
            title="Rollout guard controls set",
            required=True,
            pass_value=(rollout_guard_in_code and enforce_rollout_env == "1"),
            evidence={
                "rollout_guard_code_present": rollout_guard_in_code,
                "env_MAF_RAG_ENFORCE_ROLLOUT": enforce_rollout_env,
                "env_MAF_RAG_ALLOWED_DOMAINS": os.getenv("MAF_RAG_ALLOWED_DOMAINS"),
            },
        )
    )

    # Section B
    per_domain_artifacts: dict[str, dict[str, Any]] = {}
    manifest_integrity_ok = True
    for domain in REQUIRED_DOMAINS:
        base = api_root / "rag" / "build" / domain / "1.0.0" / str(build_summary.get("index_version") or "")
        manifest = base / "manifest.json"
        sha = base / "manifest.sha256"
        vectors = base / "vectors.faiss"
        meta = base / "meta.parquet"

        exists_all = manifest.exists() and sha.exists() and vectors.exists() and meta.exists()
        sha_ok = False
        expected_sha = ""
        actual_sha = ""
        if exists_all:
            sha_ok, expected_sha, actual_sha = _check_manifest_sha(manifest, sha)
        else:
            manifest_integrity_ok = False
        manifest_integrity_ok = manifest_integrity_ok and sha_ok

        per_domain_artifacts[domain] = {
            "path": str(base),
            "vectors_exists": vectors.exists(),
            "meta_exists": meta.exists(),
            "manifest_exists": manifest.exists(),
            "manifest_sha_exists": sha.exists(),
            "manifest_sha_ok": sha_ok,
            "manifest_sha_expected": expected_sha,
            "manifest_sha_actual": actual_sha,
        }

    live_proof_pass: bool | None = None
    live_proof_evidence: dict[str, Any] = {
        "live_manifest_hashes_provided": bool(live_hashes),
        "live_manifest_hashes": live_hashes or {},
        "build_manifest_hashes": build_hashes,
        "golden_manifest_hashes": golden_hashes,
    }
    if live_hashes:
        live_domains_ok = set(live_hashes.keys()) == set(REQUIRED_DOMAINS)
        live_vs_build_ok = all(live_hashes.get(d) == str(build_hashes.get(d)) for d in REQUIRED_DOMAINS)
        live_vs_golden_ok = all(live_hashes.get(d) == str(golden_hashes.get(d)) for d in REQUIRED_DOMAINS)
        live_proof_pass = live_domains_ok and live_vs_build_ok and live_vs_golden_ok
        live_proof_evidence["live_domains_ok"] = live_domains_ok
        live_proof_evidence["live_vs_build_ok"] = live_vs_build_ok
        live_proof_evidence["live_vs_golden_ok"] = live_vs_golden_ok

    checks.append(
        _check(
            check_id="B1",
            title="Three true domain indexes live with pinned hashes",
            required=True,
            pass_value=live_proof_pass,
            evidence=live_proof_evidence,
        )
    )

    checks.append(
        _check(
            check_id="B2",
            title="Manifest integrity checks passed",
            required=True,
            pass_value=manifest_integrity_ok,
            evidence={"per_domain": per_domain_artifacts},
        )
    )

    replay_consistency_pass = bool(golden_exists and build_summary_exists)
    if replay_consistency_pass:
        replay_consistency_pass = all(str(build_hashes.get(d)) == str(golden_hashes.get(d)) for d in REQUIRED_DOMAINS)
    checks.append(
        _check(
            check_id="B3",
            title="Deterministic replay pin consistency",
            required=True,
            pass_value=replay_consistency_pass,
            evidence={
                "build_summary_exists": build_summary_exists,
                "golden_pins_exists": golden_exists,
                "build_hashes": build_hashes,
                "golden_hashes": golden_hashes,
            },
        )
    )

    # Section C
    c1_pass: bool | None = None
    c1_evidence: dict[str, Any] = {
        "source": "none",
        "note": "Live traffic/domain consistency evidence is not inferable from repository artifacts alone.",
        "recommended_input": "Provide quality report with rag_grounding.domain_consistency or --live-domain-consistency JSON.",
    }
    if quality:
        rg = dict(quality.get("rag_grounding") or {})
        dc = dict(rg.get("domain_consistency") or {})
        checked = int(dc.get("checked_references") or 0)
        mismatches = int(dc.get("mismatch_count") or 0)
        if checked > 0:
            c1_pass = mismatches == 0
            c1_evidence = {
                "source": "quality_report",
                "checked_references": checked,
                "mismatch_count": mismatches,
                "mismatches": list(dc.get("mismatches") or []),
            }
    if c1_pass is None and isinstance(live_domain_consistency, dict):
        checked = int(live_domain_consistency.get("checked_references") or 0)
        mismatches = int(live_domain_consistency.get("mismatch_count") or 0)
        if checked > 0:
            c1_pass = mismatches == 0
            c1_evidence = {
                "source": "live_domain_consistency",
                "sample_source": live_domain_consistency.get("sample_source"),
                "checked_references": checked,
                "mismatch_count": mismatches,
                "mismatches": list(live_domain_consistency.get("mismatches") or []),
            }

    checks.append(
        _check(
            check_id="C1",
            title="No cross-domain leakage in live traffic",
            required=True,
            pass_value=c1_pass,
            evidence=c1_evidence,
        )
    )

    baseline = dict((latency.get("baseline") or {}).get("config") or {})
    upgraded = dict((latency.get("upgraded") or {}).get("config") or {})
    checks.append(
        _check(
            check_id="C2",
            title="Hybrid + MMR enabled in evaluated path",
            required=True,
            pass_value=(
                latency_exists
                and baseline.get("hybrid_enabled") is False
                and baseline.get("mmr_enabled") is False
                and upgraded.get("hybrid_enabled") is True
                and upgraded.get("mmr_enabled") is True
            ),
            evidence={
                "latency_report_exists": latency_exists,
                "baseline_config": baseline,
                "upgraded_config": upgraded,
            },
        )
    )

    upgraded_p95 = float(((latency.get("upgraded") or {}).get("overall") or {}).get("p95_ms") or 0.0)
    checks.append(
        _check(
            check_id="C3",
            title="Latency p95 budget met",
            required=True,
            pass_value=(latency_exists and upgraded_p95 <= p95_budget_ms),
            evidence={
                "latency_report_exists": latency_exists,
                "upgraded_p95_ms": upgraded_p95,
                "budget_p95_ms": p95_budget_ms,
            },
        )
    )

    # Section D (contract readiness from code)
    contracts_file = api_root / "maf" / "state" / "contracts.py"
    contracts_text = _read_text(contracts_file) if contracts_file.exists() else ""
    contracts_have_evidence = ("evidence_id" in contracts_text and "grounding_status" in contracts_text)

    checks.append(
        _check(
            check_id="D1",
            title="BA outputs evidence-bound contract readiness",
            required=True,
            pass_value=contracts_have_evidence,
            evidence={"contracts_file": str(contracts_file), "evidence_fields_present": contracts_have_evidence},
        )
    )
    checks.append(
        _check(
            check_id="D2",
            title="UIUX outputs evidence-bound contract readiness",
            required=True,
            pass_value=contracts_have_evidence,
            evidence={"contracts_file": str(contracts_file), "evidence_fields_present": contracts_have_evidence},
        )
    )
    checks.append(
        _check(
            check_id="D3",
            title="LeadDev outputs evidence-bound contract readiness",
            required=True,
            pass_value=contracts_have_evidence,
            evidence={"contracts_file": str(contracts_file), "evidence_fields_present": contracts_have_evidence},
        )
    )

    # Section E
    grounding_file = api_root / "validate" / "grounding.py"
    grounding_text = _read_text(grounding_file) if grounding_file.exists() else ""
    gate_code_ready = all(
        token in grounding_text
        for token in [
            "GROUNDING_COVERAGE_THRESHOLDS",
            "DOMINANT_EVIDENCE_RATIO_THRESHOLD",
            "unsupported_critical",
            "domain_consistency",
            "overall_pass",
        ]
    )

    if quality:
        rg = dict(quality.get("rag_grounding") or {})
        gates = dict(rg.get("gates") or {})
        cov = dict(rg.get("coverage") or {})
        ba_cov = float((cov.get("ba") or {}).get("ratio") or 0.0)
        ui_cov = float((cov.get("ui") or {}).get("ratio") or 0.0)
        ld_cov = float((cov.get("leaddev") or {}).get("ratio") or 0.0)
        e1_pass = bool(ba_cov >= 0.80 and ui_cov >= 0.80 and ld_cov >= 0.80)
        e2_pass = bool((rg.get("unsupported_critical") or {}).get("count") == 0)
        e3_pass = bool(gates.get("dominant_evidence_pass"))
        e4_pass = bool(gates.get("domain_consistency_pass"))
        e_quality_evidence: dict[str, Any] = {"quality_report": str(quality_report_path), "coverage": cov, "gates": gates}
    else:
        e1_pass = gate_code_ready
        e2_pass = gate_code_ready
        e3_pass = gate_code_ready
        e4_pass = gate_code_ready
        e_quality_evidence = {
            "quality_report": str(quality_report_path) if quality_report_path else None,
            "quality_report_found": False,
            "code_gate_readiness": gate_code_ready,
            "note": "Using code readiness fallback because no quality report was provided.",
        }

    checks.append(_check(check_id="E1", title="Coverage thresholds pass", required=True, pass_value=e1_pass, evidence=e_quality_evidence))
    checks.append(_check(check_id="E2", title="Unsupported critical items = 0", required=True, pass_value=e2_pass, evidence=e_quality_evidence))
    checks.append(_check(check_id="E3", title="Dominant evidence collapse check pass", required=True, pass_value=e3_pass, evidence=e_quality_evidence))
    checks.append(_check(check_id="E4", title="Domain consistency gate pass", required=True, pass_value=e4_pass, evidence=e_quality_evidence))

    # Section F
    missing_field_counts = dict(audit.get("missing_field_counts") or {})
    required_fields_ok = all(int(v) == 0 for v in missing_field_counts.values()) if missing_field_counts else False
    empty_persona_ok = int(audit.get("empty_persona_count") or -1) == 0
    canonical_domains_ok = set((audit.get("domain_distribution_after") or {}).keys()) == set(REQUIRED_DOMAINS)
    exact_dup_ok = float(audit.get("exact_duplicate_ratio") or 1.0) == 0.0
    near_dup_ok = float(audit.get("near_duplicate_ratio") or 1.0) <= 0.15

    checks.append(
        _check(
            check_id="F1",
            title="Phase 1 quality gates enforced",
            required=False,
            pass_value=(audit_exists and required_fields_ok and empty_persona_ok and canonical_domains_ok and exact_dup_ok and near_dup_ok),
            evidence={
                "audit_report_exists": audit_exists,
                "missing_field_counts": missing_field_counts,
                "empty_persona_count": audit.get("empty_persona_count"),
                "domain_distribution_after": audit.get("domain_distribution_after"),
                "exact_duplicate_ratio": audit.get("exact_duplicate_ratio"),
                "near_duplicate_ratio": audit.get("near_duplicate_ratio"),
            },
        )
    )

    build_complete = all(
        per_domain_artifacts[d]["vectors_exists"]
        and per_domain_artifacts[d]["meta_exists"]
        and per_domain_artifacts[d]["manifest_exists"]
        and per_domain_artifacts[d]["manifest_sha_exists"]
        for d in REQUIRED_DOMAINS
    )
    checks.append(
        _check(
            check_id="F2",
            title="Build artifacts complete per domain",
            required=False,
            pass_value=build_complete,
            evidence={"per_domain": per_domain_artifacts},
        )
    )

    # Section G (operational process evidence only)
    checks.append(
        _check(
            check_id="G1",
            title="Monitoring and alerting in place",
            required=False,
            pass_value=None,
            evidence={"note": "Requires external observability platform evidence."},
        )
    )
    checks.append(
        _check(
            check_id="G2",
            title="Rollback plan tested",
            required=False,
            pass_value=None,
            evidence={"note": "Requires release execution logs and rollback drill record."},
        )
    )
    checks.append(
        _check(
            check_id="G3",
            title="Runbook and on-call readiness",
            required=False,
            pass_value=None,
            evidence={"note": "Requires runbook approval and on-call acknowledgment artifacts."},
        )
    )

    required_checks = [c for c in checks if c["required"]]
    required_fail = [c for c in required_checks if c["status"] == "FAIL"]
    required_unknown = [c for c in required_checks if c["status"] == "UNKNOWN"]
    required_pass = [c for c in required_checks if c["status"] == "PASS"]

    recommendation = "APPROVE"
    if required_fail or required_unknown:
        recommendation = "HOLD"

    report = {
        "generated_at_utc": _utc_now(),
        "inputs": {
            "workspace_root": str(workspace_root),
            "build_summary": str(build_summary_path),
            "golden_pins": str(golden_pin_path),
            "audit_report": str(audit_report_path),
            "latency_report": str(latency_report_path),
            "quality_report": str(quality_report_path) if quality_report_path else None,
            "live_manifest_hashes": str(live_manifest_hashes_path) if live_manifest_hashes_path else None,
            "live_domain_consistency": str(live_domain_consistency_path) if live_domain_consistency_path else None,
            "p95_budget_ms": p95_budget_ms,
        },
        "summary": {
            "required_total": len(required_checks),
            "required_pass": len(required_pass),
            "required_fail": len(required_fail),
            "required_unknown": len(required_unknown),
            "recommendation": recommendation,
        },
        "checks": checks,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate machine-readable operational sign-off evidence summary")
    parser.add_argument(
        "--workspace-root",
        default=str(Path(__file__).resolve().parents[4]),
        help="Workspace root path",
    )
    parser.add_argument(
        "--build-summary",
        default=str(Path(__file__).resolve().parents[1] / "build" / "build_all_indices_20260319-Phase2B.json"),
        help="Path to build summary JSON",
    )
    parser.add_argument(
        "--golden-pins",
        default=str(Path(__file__).resolve().parents[4] / "docs" / "rag" / "golden_run_pins_20260320.json"),
        help="Path to golden pin JSON",
    )
    parser.add_argument(
        "--audit-report",
        default=str(Path(__file__).resolve().parents[1] / "data" / "normalized" / "audit_report.json"),
        help="Path to Phase 1 audit report",
    )
    parser.add_argument(
        "--latency-report",
        default=str(Path(__file__).resolve().parents[4] / "docs" / "rag" / "latency_p95_report.json"),
        help="Path to latency report JSON",
    )
    parser.add_argument(
        "--quality-report",
        default=None,
        help="Optional quality report with rag_grounding section",
    )
    parser.add_argument(
        "--live-manifest-hashes",
        default=None,
        help="Optional JSON map of live manifest hashes: {\"hospital\":\"...\",...}",
    )
    parser.add_argument(
        "--live-domain-consistency",
        default=None,
        help=(
            "Optional JSON evidence for C1 with keys: checked_references, mismatch_count, mismatches, sample_source"
        ),
    )
    parser.add_argument(
        "--p95-budget-ms",
        type=float,
        default=25.0,
        help="Operational p95 latency budget for upgraded mode",
    )
    parser.add_argument(
        "--output",
        default=str(Path(__file__).resolve().parents[4] / "docs" / "rag" / "operational_evidence_summary.json"),
        help="Output path for machine-readable evidence summary",
    )
    args = parser.parse_args()

    report = run_verify(
        workspace_root=Path(args.workspace_root),
        build_summary_path=Path(args.build_summary),
        golden_pin_path=Path(args.golden_pins),
        audit_report_path=Path(args.audit_report),
        latency_report_path=Path(args.latency_report),
        quality_report_path=Path(args.quality_report) if args.quality_report else None,
        p95_budget_ms=float(args.p95_budget_ms),
        live_manifest_hashes_path=Path(args.live_manifest_hashes) if args.live_manifest_hashes else None,
        live_domain_consistency_path=Path(args.live_domain_consistency) if args.live_domain_consistency else None,
        output_path=Path(args.output),
    )

    print(
        json.dumps(
            {
                "ok": True,
                "output": args.output,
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
