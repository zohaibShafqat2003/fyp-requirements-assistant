# -*- coding: utf-8 -*-
from __future__ import annotations

import json
from typing import Any

from orchestrator.trace import emit_trace

import af.runtime as af_runtime

from maf.agents.system_analyst import build_context_pack, _roles_from_agent_kit, canonicalize_journeys
from maf.agents._schema_guard import ContextPackMaf

from af.tools.rag_tools import tool_rag_search

from .base import AgentResult, BaseAFAgent, af_mock_mode, run_with_schema, stable_json


def _expand_journeys_from_context(
    af_journeys: list[str],
    brief: dict[str, Any] | None,
    domain_pack: dict[str, Any] | None,
    agent_kit: dict[str, Any] | None,
) -> list[str]:
    """Post-process: merge AF-generated journeys with deterministic expansion.

    The LLM only sees domain_pack.journey (single value) and brief scope, so it
    tends to produce 1-2 journeys.  We union that with role+constraint expansion
    from the deterministic layer to guarantee comprehensive coverage.
    """
    journeys: list[str] = list(af_journeys or [])

    # Expand from roles (same logic as deterministic system_analyst)
    roles = _roles_from_agent_kit(agent_kit)
    role_lower = {r.lower() for r in roles}
    for r in role_lower:
        if "patient" in r:
            journeys.extend(["patient_onboarding", "appointment_management"])
        if "doctor" in r or "physician" in r or "clinician" in r:
            journeys.extend(["clinical_recording", "prescription_management"])
        if "admin" in r or "clerk" in r or "staff" in r or "operator" in r:
            journeys.extend(["reporting_analytics", "record_management"])
        if "vendor" in r or "third" in r:
            journeys.append("third_party_integration")
        if "regulator" in r or "auditor" in r:
            journeys.append("audit_and_compliance")
        if "nurse" in r:
            journeys.append("patient_monitoring")

    constraints = list((brief or {}).get("constraints") or [])
    scope = str((brief or {}).get("scope") or "")
    constraint_text = " ".join(str(c).lower() for c in constraints)
    scope_lower = scope.lower()

    if "audit" in constraint_text or "tamper" in constraint_text:
        journeys.append("audit_and_compliance")
    if "encrypt" in constraint_text or "pii" in constraint_text or "privacy" in constraint_text:
        journeys.append("identity_and_access_management")
    if "retain" in constraint_text or "archiv" in constraint_text:
        journeys.append("data_retention_and_archival")
    if "region" in constraint_text or "residency" in constraint_text:
        journeys.append("multi_region_deployment")
    if "offline" in constraint_text or "sync" in constraint_text:
        journeys.append("offline_sync_and_reconciliation")
    if "multi-language" in constraint_text or "locale" in constraint_text:
        journeys.append("localization")
    if "authenticat" in constraint_text or "authoris" in constraint_text or "authoriz" in constraint_text:
        journeys.append("identity_and_access_management")
    if "concurrent" in constraint_text or "availability" in constraint_text or "fault" in constraint_text:
        journeys.append("scalability_and_resilience")
    if "api" in constraint_text or "integration" in constraint_text:
        journeys.append("third_party_integration")
    if "notification" in scope_lower or "communication" in scope_lower:
        journeys.append("notifications_and_alerts")
    if "transaction" in scope_lower:
        journeys.append("transaction_processing")
    if "search" in scope_lower or "filter" in scope_lower:
        journeys.append("search_and_filtering")
    if "report" in scope_lower or "analytics" in scope_lower:
        journeys.append("reporting_analytics")
    if "record" in scope_lower:
        journeys.append("record_management")

    journeys = sorted(set(journeys))

    # Canonicalize all names to snake_case + apply synonym map + deduplicate
    journeys = canonicalize_journeys(journeys)

    # Enforce minimum of 6
    if len(journeys) < 6:
        fallbacks = [
            "core_workflow", "record_management", "reporting_analytics",
            "identity_and_access_management", "notifications_and_alerts",
            "data_retention_and_archival",
        ]
        for fb in fallbacks:
            if fb not in journeys:
                journeys.append(fb)
            if len(journeys) >= 6:
                break
        journeys = sorted(set(journeys))

    return journeys


class SystemAnalystAFAgent(BaseAFAgent):
    name = "system_analyst"

    def build_messages(
        self, *, brief: dict[str, Any], domain_pack: dict[str, Any] | None
    ) -> list[dict[str, str]]:
        constraints = brief.get("constraints")
        return [
            {
                "role": "system",
                "content": "You are a System Analyst. Produce structured system analysis as strict JSON.",
            },
            {
                "role": "user",
                "content": (
                    f"Title: {brief.get('title')}\n"
                    f"Scope: {brief.get('scope')}\n"
                    f"Constraints: {constraints}\n"
                    f"Domain: {(domain_pack or {}).get('domain')}\n"
                    f"Journey: {(domain_pack or {}).get('journey')}"
                ),
            },
        ]

    def _forced_response_text(
        self,
        *,
        messages: list[dict[str, str]],
        context_items: list[dict[str, Any]],
        model_config: dict[str, Any],
    ) -> str | None:
        """Mock-mode only: deterministic ContextPackMaf via build_context_pack."""
        _ = messages, model_config
        payload = context_items[0] if context_items else {}
        out = build_context_pack(
            brief=payload.get("brief"),
            domain_pack=payload.get("domain_pack"),
            agent_kit=payload.get("agent_kit"),
            rag_hits=list(payload.get("rag_hits") or []),
            rag_manifest_hash=payload.get("rag_manifest_hash"),
        )
        return json.dumps(out, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


async def run_system_analyst_agent_af(
    *,
    db: Any,
    session_id: str,
    run_id: str,
    node_id: str,
    brief: dict[str, Any] | None,
    domain_pack: dict[str, Any] | None,
    agent_kit: dict[str, Any] | None,
    rag_hits: list[dict[str, Any]],
    rag_manifest_hash: str | None,
) -> AgentResult:
    brief_d = dict(brief or {})

    if af_mock_mode():
        # Unit-test / mock path: uses _forced_response_text via BaseAFAgent.
        agent = SystemAnalystAFAgent(runtime_module=af_runtime)
        messages = agent.build_messages(brief=brief_d, domain_pack=domain_pack)
        context_items = [
            {
                "brief": brief_d,
                "domain_pack": domain_pack,
                "agent_kit": agent_kit,
                "rag_hits": list(rag_hits or []),
                "rag_manifest_hash": rag_manifest_hash,
            }
        ]
        model_config = dict(
            (brief_d.get("run_config") if isinstance(brief_d.get("run_config"), dict) else {}) or {}
        )
        return await agent.run(
            db=db,
            session_id=session_id,
            run_id=run_id,
            node_id=node_id,
            messages=messages,
            context_items=context_items,
            tools=[tool_rag_search],
            middleware=[],
            model_config=model_config,
        )

    # ?? Phase E path: run_with_schema ????????????????????????????????????????
    _schema_json = json.dumps(ContextPackMaf.model_json_schema(), ensure_ascii=False)

    # Extract roles from agent_kit so the LLM knows the full persona set
    roles = _roles_from_agent_kit(agent_kit)
    roles_hint = (
        f"Roles/personas available: {', '.join(roles)}"
        if roles else "No role kit provided."
    )

    instructions = (
        "You are a System Analyst.\n"
        "Return ONLY valid JSON matching this exact JSON Schema. "
        "No prose, no markdown, no code fences.\n"
        "For 'core_journeys': identify ALL distinct end-to-end user journeys needed for the system "
        "(minimum 6). Each role typically has multiple journeys. Do NOT copy only the DDA hint - "
        "expand to cover every role's primary workflows.\n"
        f"Schema: {_schema_json}"
    )
    messages = [
        {"role": "system", "content": instructions},
        {"role": "user", "content": f"brief={stable_json(brief_d)}"},
        {"role": "user", "content": f"domain_pack={stable_json(domain_pack or {})}"},
        {"role": "user", "content": f"agent_kit_roles={roles_hint}"},
        {"role": "user", "content": f"rag_hits={stable_json(rag_hits or [])}"},
    ]

    result = await run_with_schema(
        agent_name="system_analyst",
        system_instructions=instructions,
        messages=messages,
        context_items=[],
        tools=[tool_rag_search],
        allowlist={"tool_rag_search"},
        output_model=ContextPackMaf,
        max_retries=2,
        fail_on_schema_error=False,
    )

    # Emit per-attempt parse-error traces (backwards compat with phaseD retry test).
    for i, err in enumerate(result.parse_errors):
        await emit_trace(
            db=db,
            session_id=session_id,
            run_id=run_id,
            agent="af",
            type="af.schema_invalid",
            data={
                "node_id": node_id,
                "attempt": i + 1,
                "error": err[:1200],
                "output_type": "str",
            },
            node_id=node_id,
        )

    if result.value is None:
        await emit_trace(
            db=db,
            session_id=session_id,
            run_id=run_id,
            agent="af",
            type="af.retry_exhausted",
            data={
                "node_id": node_id,
                "error": (result.parse_errors[-1] if result.parse_errors else "unknown")[:1200],
            },
            node_id=node_id,
        )
        raise RuntimeError(
            f"AF SystemAnalyst failed schema validation after retries: {result.parse_errors}"
        )

    # ?? Post-process: merge LLM journeys with deterministic expansion ?????????
    # The LLM may only return 1-2 journeys (it sees domain_pack.journey as the hint).
    # Union with role+constraint-derived journeys to guarantee comprehensive coverage.
    output = result.value.model_dump()
    expanded = _expand_journeys_from_context(
        af_journeys=list(output.get("core_journeys") or []),
        brief=brief_d,
        domain_pack=domain_pack,
        agent_kit=agent_kit,
    )
    output["core_journeys"] = expanded

    return AgentResult(
        output=output,
        usage=result.usage,
        raw=result.raw_text,
    )


