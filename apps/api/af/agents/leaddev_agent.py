# -*- coding: utf-8 -*-
from __future__ import annotations

import json
from typing import Any

from orchestrator.trace import emit_trace

import af.runtime as af_runtime

from maf.agents.leaddev_agent import build_dev_plan
from maf.agents.normalize_guard import resolve_persona_to_canonical
from maf.state.contracts import DevPlan

from .base import AgentResult, BaseAFAgent, af_mock_mode, run_with_schema, stable_json


class LeadDevAFAgent(BaseAFAgent):
    name = "leaddev_agent"

    def build_messages(
        self,
        *,
        brief: dict[str, Any],
        stories: list[dict[str, Any]],
        derived_nfrs: list[dict[str, Any]] | None,
        uiux_pack: dict[str, Any] | None,
        context_pack: dict[str, Any] | None,
        rich_quality_flags: dict[str, Any] | None = None,
        rich_capabilities: list[dict] | None = None,
    ) -> list[dict[str, str]]:
        # Build NFR block from quality flags (anti-hallucination win)
        _nfr_block = ""
        if rich_quality_flags:
            nfrs = []
            if rich_quality_flags.get("rbac"):        nfrs.append("RBAC with least-privilege enforcement")
            if rich_quality_flags.get("mfa"):         nfrs.append("MFA required for privileged accounts")
            if rich_quality_flags.get("audit_logs"):  nfrs.append("Tamper-evident audit logging on all write operations")
            if rich_quality_flags.get("rate_limits"): nfrs.append("API rate limiting and brute-force protection")
            avail = rich_quality_flags.get("availability", "business_hours")
            if avail == "24x7":    nfrs.append("99.9%+ availability with automated failover")
            elif avail == "extended": nfrs.append("Extended hours availability with defined maintenance window")
            if rich_quality_flags.get("dr"):          nfrs.append("Disaster Recovery plan with defined RPO and RTO")
            if rich_quality_flags.get("monitoring"):  nfrs.append("Real-time monitoring and alerting")
            if rich_quality_flags.get("payment_provider"): nfrs.append("PCI DSS compliant payment processing via tokenised gateway")
            if nfrs:
                _nfr_block = "\nRequired NFR Controls:\n" + "\n".join(f"  - {n}" for n in nfrs)

        # Build entity hints from capabilities
        _entity_block = ""
        if rich_capabilities:
            entity_lines = []
            for cap in rich_capabilities:
                ents = cap.get("entities", [])
                if ents:
                    entity_lines.append(f"  - {cap.get('label', cap.get('module_id'))}: {', '.join(ents[:6])}")
            if entity_lines:
                _entity_block = "\nCapability Entity Hints (for DB/API design):\n" + "\n".join(entity_lines)

        _derived_nfr_block = ""
        if derived_nfrs:
            _lines = []
            for nfr in list(derived_nfrs or [])[:12]:
                _title = str(nfr.get("title") or "Derived NFR").strip()
                _cat = str(nfr.get("category") or "quality").strip().lower()
                _lines.append(f"  - [{_cat}] {_title}")
            if _lines:
                _derived_nfr_block = (
                    "\nDerived Non-Functional Requirements:\n"
                    + "\n".join(_lines)
                    + "\nUse these in architecture, API constraints, security controls, storage, deployment, monitoring, and test planning. "
                    "Do not convert them into UI user stories."
                )

        return [
            {
                "role": "system",
                "content": (
                    "You are a Lead Developer Agent. Produce DevPlan as strict JSON.\n"
                    "When NFR controls are listed, include them in your nfr_controls array.\n"
                    "When entity hints are provided, use them as the basis for data_models and api_endpoints."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Title: {brief.get('title')}\n"
                    f"Scope: {brief.get('scope')}\n"
                    f"Domain: {(context_pack or {}).get('domain')}\n"
                    f"Story count: {len(list(stories or []))}\n"
                    f"UIUX present: {bool(uiux_pack)}\n"
                    f"{_nfr_block}"
                    f"{_derived_nfr_block}"
                    f"{_entity_block}\n"
                    "Return: a JSON object matching DevPlan schema."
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
        """Mock-mode only: deterministic DevPlan via build_dev_plan."""
        _ = messages, model_config
        payload = context_items[0] if context_items else {}
        stories = list(payload.get("stories") or [])
        derived_nfrs = list(payload.get("derived_nfrs") or [])
        uiux_pack = payload.get("uiux_pack")
        context_pack = payload.get("context_pack")
        domain_pack = payload.get("domain_pack")
        out = build_dev_plan(
            stories=stories,
            derived_nfrs=derived_nfrs,
            uiux_pack=uiux_pack,
            context_pack=context_pack,
            domain_pack=domain_pack,
        )
        return json.dumps(out, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


async def run_leaddev_agent_af(
    *,
    db: Any,
    session_id: str,
    run_id: str,
    node_id: str,
    brief: dict[str, Any] | None,
    stories: list[dict[str, Any]] | None,
    derived_nfrs: list[dict[str, Any]] | None,
    uiux_pack: dict[str, Any] | None,
    context_pack: dict[str, Any] | None,
    domain_pack: dict[str, Any] | None,
    rag_hits: list[dict[str, Any]] | None,
    rag_manifest_hash: str | None,
    # V2 rich fields
    rich_quality_flags: dict[str, Any] | None = None,
    rich_capabilities: list[dict] | None = None,
) -> AgentResult:
    brief_d = dict(brief or {})
    stories_d = list(stories or [])
    _allowed_roles = sorted({
        str(r).strip()
        for r in list((context_pack or {}).get("key_personas") or [])
        if str(r).strip()
    })
    _allowed_roles_text = ", ".join(_allowed_roles) if _allowed_roles else "(none provided)"

    def _canonicalize_roles(raw_roles: list[str]) -> tuple[list[str], int, int]:
        cleaned: list[str] = []
        seen: set[str] = set()
        mapped_count = 0
        dropped_count = 0
        _domain = str((context_pack or {}).get("domain") or (domain_pack or {}).get("domain") or "")

        for raw in list(raw_roles or []):
            role_text = str(raw or "").strip()
            if not role_text:
                continue
            resolved, was_mapped, _reason = resolve_persona_to_canonical(
                raw_role=role_text,
                allowed_roles=_allowed_roles,
                domain_id=_domain,
            )
            if was_mapped:
                mapped_count += 1
            if _allowed_roles and resolved not in _allowed_roles:
                dropped_count += 1
                continue
            key = resolved.lower()
            if key in seen:
                continue
            seen.add(key)
            cleaned.append(resolved)

        return cleaned, mapped_count, dropped_count

    if af_mock_mode():
        # Unit-test / mock path: uses _forced_response_text via BaseAFAgent.
        agent = LeadDevAFAgent(runtime_module=af_runtime)
        messages = agent.build_messages(
            brief=brief_d,
            stories=stories_d,
            derived_nfrs=list(derived_nfrs or []),
            uiux_pack=uiux_pack,
            context_pack=context_pack,
            rich_quality_flags=rich_quality_flags,
            rich_capabilities=rich_capabilities,
        )
        context_items = [
            {
                "brief": brief_d,
                "stories": stories_d,
                "derived_nfrs": list(derived_nfrs or []),
                "uiux_pack": uiux_pack,
                "context_pack": context_pack,
                "domain_pack": domain_pack,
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
            tools=[],
            middleware=[],
            model_config=model_config,
        )

    # ?? Phase E path: run_with_schema ????????????????????????????????????????????
    _schema_json = json.dumps(DevPlan.model_json_schema(), ensure_ascii=False)
    instructions = (
        "You are the Lead Developer Agent.\n"
        "Return ONLY valid JSON matching this exact JSON Schema. "
        "No prose, no markdown, no code fences.\n\n"
        "## ROLE GOVERNANCE (MANDATORY)\n"
        f"Allowed roles for this run: [{_allowed_roles_text}]\n"
        "  - Use ONLY roles from Allowed roles in api_endpoints[].authz and ui_contracts[].permissions_required.\n"
        "  - Do NOT invent new roles.\n"
        "  - FORBIDDEN authz tokens: authenticated, authenticated_user, logged_in, any_authenticated, public, anonymous, unauthenticated, guest, system.\n\n"
        "## STORY ID GOVERNANCE (MANDATORY)\n"
        "  - Use ONLY story IDs from the provided stories list.\n"
        "  - Never invent story IDs or placeholders (example forbidden: story_s5s5s5s5s5s5).\n"
        "  - For cross-cutting technical tasks that do not map to a specific story, keep task.story_ids as an empty list.\n"
        "  - Do not backfill unknown IDs into tasks, endpoints, or UI contracts.\n\n"
        "## ARCHITECTURE CONSTRAINT (MANDATORY)\n"
        "Architecture MUST be **modular monolith** (single FastAPI service, domain modules). "
        "Do NOT use microservices. deployment_notes MUST say 'modular monolith'.\n\n"
        "## DEV PLAN QUALITY RULES (MANDATORY)\n\n"
        "api_endpoints[]:\n"
        "  - MUST include .authz (list of roles allowed)\n"
        "  - MUST include .request_schema (field->type map for body/query params)\n"
        "  - MUST include .response_schema (field->type map for response)\n"
        "  - MUST include .purpose (human-readable action description)\n"
        "  - MUST include PATCH endpoints for partial updates (optimistic lock via version)\n"
        "  - MUST include DELETE endpoints (soft-delete, sets deleted_at)\n"
        "  - GET list endpoints MUST include cursor-based pagination params (page, limit, cursor, sort, filter)\n"
        "  - No endpoint without versioning prefix consideration (v1)\n"
        "  - MUST include GET /audit-logs/verify (authz roles must come from Allowed roles, params: from/to datetime, returns: integrity_status + first_broken_index)\n"
        "  - POST endpoints for payment, billing, booking, appointment, invoice, or integration resources MUST include idempotency_key in request_schema\n"
        "  - GET endpoints for sensitive/PHI resources (patient, medical, prescription, lab, billing, appointment, invoice) MUST include access_reason in request_schema\n"
        "  - For healthcare domains: prefer the closest roles from Allowed roles for prescription and audit endpoints; do not invent Pharmacist/Compliance Officer unless they are explicitly in Allowed roles\n"
        "  - Use plural kebab-case for audit resource: /audit-logs (NOT /audit_log or /audit-log)\n\n"
        "data_models[]:\n"
        "  - MUST include .fields[] with {name, type, constraints}\n"
        "  - MUST include .relations[] with {target, type, foreign_key} where applicable\n"
        "  - Minimum 5 fields per model (id, created_at, updated_at + domain fields)\n"
        "  - MUST include: deleted_at (NULLABLE, soft-delete), version (integer, optimistic lock), owner_role (row-level access)\n"
        "  - Sensitive/PII fields MUST have ENCRYPTED_PII constraint (or ENCRYPTED_PHI for healthcare domains)\n"
        "  - AuditLogs model MUST have prev_hash and row_hash fields for tamper-proof hash chaining\n"
        "  - Mandatory models: User, AuditLogs, Notification, SystemSetting (always present)\n\n"
        "tasks[]:\n"
        "  - MUST include .depends_on[] (task IDs this task blocks on)\n"
        "  - MUST include .story_ids[] (user story IDs this task implements) for feature tasks\n"
        "  - Infrastructure tasks (DB, RBAC, Encryption, Secrets, AuditInfra, Pagination, etc.) MUST have EMPTY story_ids[] - they are NFR-driven cross-cutting concerns, not traceable to individual stories\n"
        "  - Only feature-implementation tasks (API endpoints, UI integration) should list the specific story_ids[] they implement\n"
        "  - Ordering: DB -> RBAC -> Encryption -> Secrets -> AuditInfra -> API -> Pagination -> ErrorMiddleware -> APIGateway -> RateLimiting -> Cache -> Compliance -> UI -> Tests -> Docs\n"
        "  - MUST include explicit tasks for: RBAC middleware, encryption (sensitive field-level), audit immutability,\n"
        "    secrets management (vault, env injection, key rotation),\n"
        "    API gateway (CORS, versioning), rate limiting (per-user/per-role throttling, token bucket, Redis counters),\n"
        "    pagination framework (cursor-based, consistent meta envelope),\n"
        "    centralized error middleware (global exception handler, standard error envelope, correlation IDs),\n"
        "    compliance (data retention scheduler, secure archival, log export signing),\n"
        "    caching (Redis)\n\n"
        "nfr_controls[]:\n"
        "  - At least 8 categories: security, performance, audit, error_handling, data_protection, concurrency, secrets_management, compliance\n"
        "  - Each MUST have .controls[] with 3+ specific implementation controls\n"
        "  - Security MUST include: token refresh strategy, key management definition\n"
        "  - Audit MUST include: tamper-proof strategy (hash chaining), integrity verification\n"
        "  - Data protection MUST include: field-level encryption mapping, key rotation policy\n"
        "  - Concurrency MUST include: optimistic locking, resource-level locking for time-slot resources\n"
        "  - Secrets management MUST include: vault integration, env injection, automatic rotation schedule, access audit\n"
        "  - Compliance MUST include: data retention scheduler, secure archival (encrypted cold storage), log export signing (SHA-256 + RSA)\n"
        "  - FORBIDDEN vague controls: 'ensure security', 'add monitoring'\n\n"
        "architecture_notes[]:\n"
        "  - MUST define service boundary definitions appropriate to the domain\n"
        "  - MUST define domain-driven separation strategy\n"
        "  - MUST define database isolation policy (schema-per-context or database-per-service)\n"
        "  - MUST define API versioning strategy\n"
        "  - MUST define audit event taxonomy with standardized action names: "
        "{resource}.created, {resource}.updated, {resource}.deleted, {resource}.viewed, "
        "auth.login, auth.logout, rbac.permission_denied, audit.integrity_check\n"
        "  - MUST define audit log block signing strategy: daily segmentation, RSA-2048 signing via vault, "
        "public key published for verification, SHA-256 hash algorithm\n\n"
        "ui_contracts[]:\n"
        "  - MUST contain exactly one entry for every screen in uiux_pack.screens\n"
        "  - Each entry MUST set screen_name to the screen's exact name field\n"
        "  - Each entry MUST set derived_from_story_ids to the screen's derived_from_story_ids list\n"
        "  - Each entry MUST set api_calls[] to the api_endpoints this screen calls: "
        "match by the screen's journey keyword against the endpoint's resource field "
        "(e.g. journey 'patient_onboarding' -> resource 'patients', 'audit_and_compliance' -> 'audit-logs'). "
        "Include 2-6 relevant endpoints as {method, path, purpose} objects.\n"
        "  - Each entry MUST set permissions_required to the roles required to view/use this screen "
        "(derive from the authz fields of the matched api_endpoints)\n"
        "  - Each entry MUST set audit_events_emitted to 3 audit log event strings: "
        "page_view event, create/update mutation event, permission-denied event\n"
        "  - If uiux_pack is empty/missing, produce an empty ui_contracts[]\n\n"
        "error_envelope:\n"
        "  - MUST define both success_response and error_response templates\n"
        "  - error_response MUST include code, message, details[], correlation_id\n\n"
        "deployment_notes[]:\n"
        "  - At least 5 entries covering: architecture, database, auth, CI/CD, monitoring, caching, DR\n"
        "  - MUST include capacity target (e.g. 200 concurrent users)\n\n"
        f"Schema: {_schema_json}"
    )
    messages = [
        {"role": "system", "content": instructions},
        {"role": "user", "content": f"brief={stable_json(brief_d)}"},
        {"role": "user", "content": f"stories={stable_json(stories_d)}"},
        {"role": "user", "content": f"derived_nfrs={stable_json(list(derived_nfrs or []))}"},
        {"role": "user", "content": f"uiux_pack={stable_json(uiux_pack or {})}"},
        {"role": "user", "content": f"context_pack={stable_json(context_pack or {})}"},
    ]

    result = await run_with_schema(
        agent_name="leaddev_agent",
        system_instructions=instructions,
        messages=messages,
        context_items=[],
        tools=[],
        allowlist=set(),
        output_model=DevPlan,
        max_retries=2,
    )

    if result.parse_errors:
        await emit_trace(
            db=db,
            session_id=session_id,
            run_id=run_id,
            agent="af",
            type="af.schema_parse_retries",
            data={
                "node_id": node_id,
                "agent": "leaddev_agent",
                "parse_errors": result.parse_errors,
            },
            node_id=node_id,
        )

    output_value = result.value
    if output_value is not None:
        endpoint_role_maps = 0
        endpoint_role_drops = 0
        fixed_endpoints = []
        for ep in list(output_value.api_endpoints or []):
            _clean, _mapped, _dropped = _canonicalize_roles(list(ep.authz or []))
            endpoint_role_maps += _mapped
            endpoint_role_drops += _dropped
            fixed_endpoints.append(ep.model_copy(update={"authz": _clean}))

        contract_role_maps = 0
        contract_role_drops = 0
        fixed_contracts = []
        for ctr in list(output_value.ui_contracts or []):
            _clean, _mapped, _dropped = _canonicalize_roles(list(ctr.permissions_required or []))
            contract_role_maps += _mapped
            contract_role_drops += _dropped
            fixed_contracts.append(ctr.model_copy(update={"permissions_required": _clean}))

        output_value = output_value.model_copy(
            update={"api_endpoints": fixed_endpoints, "ui_contracts": fixed_contracts}
        )

        if (endpoint_role_maps + endpoint_role_drops + contract_role_maps + contract_role_drops) > 0:
            await emit_trace(
                db=db,
                session_id=session_id,
                run_id=run_id,
                agent="af",
                type="leaddev.authz_canonicalized",
                data={
                    "endpoint_role_mapped_count": endpoint_role_maps,
                    "endpoint_role_dropped_count": endpoint_role_drops,
                    "contract_role_mapped_count": contract_role_maps,
                    "contract_role_dropped_count": contract_role_drops,
                },
                node_id=node_id,
            )

    return AgentResult(
        output=output_value.model_dump() if output_value is not None else {},
        usage=result.usage,
        raw=result.raw_text,
    )
