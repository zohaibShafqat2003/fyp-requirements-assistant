from __future__ import annotations

import argparse
import json
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "docs" / "debug" / "SPRINT2B_ROLE_VERIFY.generated.json"
SPRINT2_FIXED = ROOT / "docs" / "debug" / "SPRINT2_FIXED_RESULT.md"


def _get_json(url: str, timeout: int = 12) -> tuple[int, dict[str, Any]]:
    req = urllib.request.Request(url, headers={"Accept": "application/json"}, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return int(resp.status), json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="ignore")
        try:
            payload = json.loads(raw)
        except Exception:
            payload = {"raw": raw}
        return int(exc.code), payload
    except Exception as exc:
        return 0, {"error": str(exc)}


def _extract_first(pattern: str, text: str) -> str | None:
    m = re.search(pattern, text, flags=re.IGNORECASE)
    return m.group(1).strip() if m else None


def _fallback_ids() -> tuple[str | None, str | None]:
    if not SPRINT2_FIXED.exists():
        return None, None
    txt = SPRINT2_FIXED.read_text(encoding="utf-8", errors="ignore")
    run_id = _extract_first(r"run_id:\s*([0-9a-fA-F\-]{36})", txt)
    session_id = _extract_first(r"session_id:\s*([0-9a-fA-F\-]{36})", txt)
    return run_id, session_id


def _collect_roles_from_allowed_sources(dda_state: dict[str, Any]) -> list[str]:
    state = dda_state or {}
    roles: list[str] = []

    domain_pack = state.get("domain_pack") if isinstance(state, dict) else {}
    if isinstance(domain_pack, dict):
        for r in list(domain_pack.get("personas") or []):
            rs = str(r or "").strip()
            if rs:
                roles.append(rs)

    for r in list(state.get("rich_roles") or []):
        rs = str(r or "").strip()
        if rs:
            roles.append(rs)

    agent_kit = state.get("agent_kit") if isinstance(state, dict) else {}
    if isinstance(agent_kit, dict):
        for a in list(agent_kit.get("agents") or []):
            if isinstance(a, dict):
                rs = str(a.get("role") or "").strip()
                if rs:
                    roles.append(rs)

    dedup: list[str] = []
    seen: set[str] = set()
    for r in roles:
        k = re.sub(r"\s+", " ", r).strip().lower()
        if not k or k in seen:
            continue
        seen.add(k)
        dedup.append(r)
    return dedup


def _extract_node_state(payload: dict[str, Any]) -> dict[str, Any]:
    """Unwrap /maf/debug/state payload to the actual run state dict.

    Expected envelope:
      {"ok": true, "data": {"state": {...}}}
    """
    if not isinstance(payload, dict):
        return {}
    data = payload.get("data")
    if isinstance(data, dict) and isinstance(data.get("state"), dict):
        return data.get("state") or {}
    if isinstance(data, dict):
        return data
    return {}


def _pull_story_personas(ba_state: dict[str, Any]) -> list[str]:
    state = ba_state or {}
    out: list[str] = []

    story_set = state.get("story_set") if isinstance(state, dict) else {}
    if isinstance(story_set, dict):
        for s in list(story_set.get("stories") or []):
            if isinstance(s, dict):
                p = str(s.get("persona") or "").strip()
                if p:
                    out.append(p)

    for s in list(state.get("stories") or []):
        if isinstance(s, dict):
            p = str(s.get("persona") or "").strip()
            if p:
                out.append(p)

    return out


def _pull_uiux_roles(ui_state: dict[str, Any]) -> list[str]:
    state = ui_state or {}
    out: list[str] = []
    pack = state.get("uiux_pack") if isinstance(state, dict) else {}
    if not isinstance(pack, dict):
        return out

    for sc in list(pack.get("screens") or []):
        if isinstance(sc, dict):
            out.extend([str(r).strip() for r in list(sc.get("permissions_required") or []) if str(r).strip()])

    for ctr in list(pack.get("ui_contracts") or []):
        if isinstance(ctr, dict):
            out.extend([str(r).strip() for r in list(ctr.get("permissions_required") or []) if str(r).strip()])

    return out


def _pull_leaddev_roles(ld_state: dict[str, Any]) -> list[str]:
    state = ld_state or {}
    out: list[str] = []
    plan = state.get("dev_plan") if isinstance(state, dict) else {}
    if not isinstance(plan, dict):
        return out

    for ep in list(plan.get("api_endpoints") or []):
        if isinstance(ep, dict):
            raw = list(ep.get("authz") or ep.get("authz_roles") or [])
            out.extend([str(r).strip() for r in raw if str(r).strip()])

    return out


def _contains(roles: list[str], target: str) -> bool:
    t = re.sub(r"\s+", " ", target).strip().lower()
    return any(re.sub(r"\s+", " ", str(r)).strip().lower() == t for r in roles)


def _violations(allowed: list[str], ba: list[str], uiux: list[str], leaddev: list[str]) -> list[dict[str, Any]]:
    v: list[dict[str, Any]] = []

    has_hospital_admin = _contains(allowed, "Hospital Admin")
    has_receptionist = _contains(allowed, "Receptionist")

    checks = [
        ("Business_Analyze", ba),
        ("UIUX_Design", uiux),
        ("LeadDev_Plan", leaddev),
    ]

    for stage, arr in checks:
        if has_hospital_admin and _contains(arr, "Admin"):
            v.append(
                {
                    "stage": stage,
                    "type": "canonical_drift",
                    "message": "Hospital Admin present in allowed roles but Admin found downstream",
                    "role": "Admin",
                    "expected": "Hospital Admin",
                }
            )
        if has_receptionist and _contains(arr, "Clerk"):
            v.append(
                {
                    "stage": stage,
                    "type": "canonical_drift",
                    "message": "Receptionist present in allowed roles but Clerk found downstream",
                    "role": "Clerk",
                    "expected": "Receptionist",
                }
            )
    return v


def main() -> int:
    parser = argparse.ArgumentParser(description="Sprint2B role propagation verifier")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--session-id", default=None)
    args = parser.parse_args()

    run_id = str(args.run_id).strip() if args.run_id else None
    session_id = str(args.session_id).strip() if args.session_id else None
    if not run_id or not session_id:
        frun, fsess = _fallback_ids()
        run_id = run_id or frun
        session_id = session_id or fsess

    if not run_id or not session_id:
        print("Missing run_id/session_id. Provide via args or docs/debug/SPRINT2_FIXED_RESULT.md")
        return 2

    base_url = str(args.base_url).rstrip("/")

    endpoints = {
        "DDA_Prepare": f"{base_url}/maf/debug/state/{run_id}/DDA_Prepare",
        "System_Analyze": f"{base_url}/maf/debug/state/{run_id}/System_Analyze",
        "Business_Analyze": f"{base_url}/maf/debug/state/{run_id}/Business_Analyze",
        "UIUX_Design": f"{base_url}/maf/debug/state/{run_id}/UIUX_Design",
        "LeadDev_Plan": f"{base_url}/maf/debug/state/{run_id}/LeadDev_Plan",
        "Validate": f"{base_url}/maf/debug/state/{run_id}/Validate",
        "Gap_Apply": f"{base_url}/maf/debug/state/{run_id}/Gap_Apply",
        "download_info": f"{base_url}/download/{session_id}/info",
    }

    responses: dict[str, dict[str, Any]] = {}
    statuses: dict[str, int] = {}
    for name, url in endpoints.items():
        code, payload = _get_json(url)
        statuses[name] = code
        responses[name] = payload

    dda_state = _extract_node_state(responses.get("DDA_Prepare", {}))
    sa_state = _extract_node_state(responses.get("System_Analyze", {}))
    ba_state = _extract_node_state(responses.get("Business_Analyze", {}))
    ui_state = _extract_node_state(responses.get("UIUX_Design", {}))
    ld_state = _extract_node_state(responses.get("LeadDev_Plan", {}))

    allowed_roles = _collect_roles_from_allowed_sources(dda_state)

    sa_personas = []
    cp = sa_state.get("context_pack") if isinstance(sa_state, dict) else {}
    if isinstance(cp, dict):
        sa_personas = [str(r).strip() for r in list(cp.get("key_personas") or []) if str(r).strip()]

    ba_personas = _pull_story_personas(ba_state)
    uiux_roles = _pull_uiux_roles(ui_state)
    leaddev_roles = _pull_leaddev_roles(ld_state)

    violations = _violations(allowed_roles, ba_personas, uiux_roles, leaddev_roles)
    evidence_warnings: list[str] = []
    if not allowed_roles:
        evidence_warnings.append("No allowed roles extracted from DDA state")
    if not (ba_personas or uiux_roles or leaddev_roles or sa_personas):
        evidence_warnings.append("No downstream role usage extracted from stage states")

    verdict = "PASS" if (not violations and not evidence_warnings) else "FAIL"

    report = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "base_url": base_url,
        "run_id": run_id,
        "session_id": session_id,
        "endpoint_status": statuses,
        "allowed_roles": allowed_roles,
        "stage_roles": {
            "System_Analyze.key_personas": sorted(set(sa_personas)),
            "Business_Analyze.personas": sorted(set(ba_personas)),
            "UIUX_Design.permissions": sorted(set(uiux_roles)),
            "LeadDev_Plan.authz": sorted(set(leaddev_roles)),
        },
        "violations": violations,
        "evidence_warnings": evidence_warnings,
        "role_verification_verdict": verdict,
        "recommendation": "approve next sprint" if verdict == "PASS" else "block and fix role drift",
        "role_test_prompt_file": "docs/debug/SPRINT2B_ROLE_TEST_PROMPT.md",
    }

    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(f"updated {OUT}")
    print(f"role_verdict={verdict}")
    print(f"violations={len(violations)}")
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
