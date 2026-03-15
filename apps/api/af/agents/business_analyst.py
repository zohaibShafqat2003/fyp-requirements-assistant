# -*- coding: utf-8 -*-
from __future__ import annotations

import json
import os
from typing import Any

from pydantic import BaseModel, Field

from orchestrator.trace import emit_trace

import af.runtime as af_runtime

from maf.agents.business_analyst import generate_stories
from maf.agents.system_analyst import canonicalize_journeys

from .base import AgentResult, BaseAFAgent, af_mock_mode, run_with_schema, stable_json


class StorySchema(BaseModel):
    """Per-story shape Gemini must produce - mirrors StoryForValidation."""

    id: str = Field(..., description="Stable story ID, e.g. story_a1b2c3d4")
    title: str = Field(..., min_length=3)
    story: str = Field(
        ...,
        description='User story in format: As a <persona>, I want <goal>, so that <value>.',
    )
    # journey MUST be a canonical snake_case ID from context_pack.core_journeys
    journey: str = Field(..., min_length=1, description="Canonical snake_case journey ID from context_pack.core_journeys")
    persona: str = Field(..., min_length=1, description="User persona (from context_pack.key_personas)")
    objective: str | None = None
    flow: list[str] = Field(
        default_factory=list,
        description="Step-by-step happy-path workflow (2-5 bullet actions).",
    )
    ac: list[str] = Field(default_factory=list, min_length=1, description="Acceptance criteria lines (min 1)")
    tags: list[str] = Field(default_factory=list)
    # Phase 1 - traceability fields
    entities: list[str] = Field(default_factory=list,
        description="Domain entities this story reads or writes (e.g. Patient, Appointment, AuditLog)")
    trace_hints: dict = Field(default_factory=dict,
        description="Hints for downstream agents: {screen_hints, api_hints, entity_hints, nfr_hint_ids}")


class StoriesBundle(BaseModel):
    """Pydantic wrapper: AF business analyst must return {\"stories\": [...]}"""

    stories: list[StorySchema]


class BusinessAnalystAFAgent(BaseAFAgent):
    name = "business_analyst"

    def build_messages(
        self,
        *,
        brief: dict[str, Any],
        context_pack: dict[str, Any] | None,
        domain_pack: dict[str, Any] | None,
        rich_roles: list[str] | None = None,
        rich_capabilities: list[dict] | None = None,
        max_stories: int | None = None,
        primary_objective: str | None = None,
    ) -> list[dict[str, str]]:
        _ = domain_pack
        _cp = context_pack or {}
        _core_journeys: list[str] = list(_cp.get("core_journeys") or [])

        # V2: augment personas from rich_roles when available
        _personas: list[str] = list(_cp.get("key_personas") or [])
        if rich_roles:
            _personas = sorted(set(_personas + rich_roles))

        _target = max_stories or max(len(_core_journeys) * 2, 12)

        # V2: build capability context block
        _cap_block = ""
        if rich_capabilities:
            lines = []
            for cap in rich_capabilities:
                flows = cap.get("selected_flows", []) + cap.get("custom_flows", [])
                entities = cap.get("entities", [])
                lines.append(
                    f"  - {cap.get('label', cap.get('module_id'))}: "
                    f"flows={flows[:5]}, entities={entities[:5]}"
                )
            _cap_block = "\nSelected Capabilities:\n" + "\n".join(lines)

        _objective_block = f"\nPrimary Objective: {primary_objective}" if primary_objective else ""

        return [
            {
                "role": "system",
                "content": (
                    "You are a Business Analyst. Produce user stories as strict JSON list.\n"
                    "COVERAGE CONTRACT:\n"
                    f"  - Generate exactly {_target} stories.\n"
                    f"  - Spread across ALL {max(len(_core_journeys), 6)} journeys (max 3 per journey).\n"
                    "  - Use ONLY the canonical journey IDs listed below.\n"
                    "  - NEVER anchor to domain_pack.journey alone ('labs' etc.).\n"
                    "  - Every story must have non-empty 'journey' and 'persona' fields.\n"
                    "  - When roles are provided, use them as the primary persona source.\n"
                    "  - When capabilities are provided, ensure each major capability has coverage."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Title: {brief.get('title')}\n"
                    f"Scope: {brief.get('scope')}\n"
                    f"Domain: {_cp.get('domain')}\n"
                    f"{_objective_block}"
                    f"Canonical journey IDs ({len(_core_journeys)}): {_core_journeys}\n"
                    f"Allowed personas ({len(_personas)}): {_personas}\n"
                    f"Target story count: {_target}\n"
                    f"{_cap_block}\n"
                    "Return: a JSON array of stories, each with id/title/story/journey/persona/objective/flow/ac/tags."
                    " Also include 'entities' (list of domain entity names) and 'trace_hints' "
                    "({\"screen_hints\": [...], \"api_hints\": [...], \"entity_hints\": [...], \"nfr_hint_ids\": []})."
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
        """Mock-mode only: deterministic stories list via generate_stories."""
        _ = messages, model_config
        payload = context_items[0] if context_items else {}
        context_pack = payload.get("context_pack")
        agent_kit = payload.get("agent_kit")
        rag_hits = list(payload.get("rag_hits") or [])
        rag_hit_ids = [str(h.get("id")) for h in rag_hits if h.get("id")]
        out = generate_stories(
            context_pack=context_pack,
            agent_kit=agent_kit,
            rag_hit_ids=rag_hit_ids,
        )
        # Return JSON list directly (maf/runner.py checks isinstance(af_out.output, list)).
        return json.dumps(out, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


async def run_business_analyst_agent_af(
    *,
    db: Any,
    session_id: str,
    run_id: str,
    node_id: str,
    brief: dict[str, Any] | None,
    context_pack: dict[str, Any] | None,
    domain_pack: dict[str, Any] | None,
    agent_kit: dict[str, Any] | None,
    rag_hits: list[dict[str, Any]] | None,
    rag_manifest_hash: str | None,
    # V2 rich fields (optional, backward-compat)
    rich_roles: list[str] | None = None,
    rich_capabilities: list[dict] | None = None,
    max_stories: int | None = None,
    primary_objective: str | None = None,
) -> AgentResult:
    brief_d = dict(brief or {})

    if af_mock_mode():
        # Unit-test / mock path: uses _forced_response_text via BaseAFAgent.
        agent = BusinessAnalystAFAgent(runtime_module=af_runtime)
        messages = agent.build_messages(
            brief=brief_d,
            context_pack=context_pack,
            domain_pack=domain_pack,
            rich_roles=rich_roles,
            rich_capabilities=rich_capabilities,
            max_stories=max_stories,
            primary_objective=primary_objective,
        )
        context_items = [
            {
                "brief": brief_d,
                "context_pack": context_pack,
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
            tools=[],
            middleware=[],
            model_config=model_config,
        )

    # ?? Phase E path: run_with_schema ????????????????????????????????????????????
    _schema_json = json.dumps(StoriesBundle.model_json_schema(), ensure_ascii=False)

    # ?? Coverage contract ??????????????????????????????????????????????????????
    _core_journeys: list[str] = list((context_pack or {}).get("core_journeys") or [])
    _personas: list[str] = list((context_pack or {}).get("key_personas") or [])
    _rag_ids: list[str] = [str(h.get("id")) for h in (rag_hits or []) if h.get("id")]
    _n_journeys = max(len(_core_journeys), 6)
    # Cap target so LLM output fits in context window without truncation.
    # 2 per journey, min 12, cap 30 (was 20 - raised after confirming 27-story
    # outputs parse cleanly without EOF truncation on gpt-4o).
    _target_stories = min(max(_n_journeys * 2, 12), 30)
    _dp_journey: str = str((domain_pack or {}).get("journey") or "").strip().lower()

    # ?? Diagnostic trace: log exactly what BA receives (always useful) ?????????
    await emit_trace(
        db=db,
        session_id=session_id,
        run_id=run_id,
        agent="business_analyst_af",
        type="ba.inputs_debug",
        data={
            "node_id": node_id,
            "impl": "AF_phase_E",
            "af_mock_mode": af_mock_mode(),
            "af_agents_mode": os.getenv("AF_AGENTS_MODE", "?"),
            "core_journeys_count": len(_core_journeys),
            "core_journeys": _core_journeys,
            "personas_count": len(_personas),
            "domain": (context_pack or {}).get("domain"),
            "dp_journey": _dp_journey,
            "context_pack_keys": sorted((context_pack or {}).keys()),
            "target_stories": _target_stories,
        },
        node_id=node_id,
    )

    instructions = (
        "You are the Business Analyst for a requirements engineering pipeline.\n\n"
        "## OUTPUT RULES\n"
        "Return ONLY valid JSON matching this exact JSON Schema. No prose, no markdown, no code fences.\n"
        f"Schema: {_schema_json}\n\n"
        "## COVERAGE CONTRACT (MANDATORY - failure = invalid output)\n"
        f"1. Generate exactly {_target_stories} stories total.\n"
        f"2. Every story MUST have a 'journey' field set to one of the canonical journey IDs below.\n"
        f"3. Distribute stories ACROSS ALL {_n_journeys} journeys - at most 3 stories per journey.\n"
        "4. Each story MUST use a different 'persona' from the personas list where possible.\n"
        "5. NEVER use domain_pack.journey ('labs' etc.) as the sole journey - use context_pack.core_journeys.\n"
        "6. The `persona` field MUST exactly match the role in 'As a <persona>, I want...' in the `story` field.\n"
        "   e.g. story='As a Lab Technician, I want...' -> persona='Lab Technician' (not 'Doctor' or 'User').\n\n"
        f"## CANONICAL JOURNEY IDs (use these exact strings for 'journey' field)\n"
        + "\n".join(f"  - {j}" for j in _core_journeys) + "\n\n"
        f"## ALLOWED PERSONAS\n"
        + "\n".join(f"  - {p}" for p in _personas) + "\n\n"
        "## STORY TEMPLATE\n"
        "Each story: {id, title, story (As a <persona>, I want <goal>, so that <value>.), "
        "persona, journey, objective, flow (3 steps MAX), ac (3 criteria MAX), tags}\n"
        "\n## ACCEPTANCE CRITERIA QUALITY RULES (MANDATORY)\n"
        "EVERY acceptance criterion MUST be at least 8 words long and MUST include at least one of:\n"
        "  - A validation rule with field/constraint (e.g. 'All mandatory fields are validated before submission with inline error messages')\n"
        "  - An RBAC constraint with explicit role name (e.g. 'Only users with the Billing Operator role can generate invoices')\n"
        "  - A state change with status + timestamp (e.g. 'Record status changes to Checked-In with UTC timestamp and actor ID recorded')\n"
        "  - An audit behaviour with actor + action (e.g. 'Audit log entry created containing user ID, action type, and UTC timestamp')\n"
        "  - An error/rejection condition (e.g. 'If duplicate record is detected, system rejects with inline error message')\n"
        "  - A measurable SLA (e.g. 'Search results returned within 2 seconds at P95 under normal load')\n"
        "Each AC MUST contain at least one testable keyword from this list: "
        "validated, blocked, rejected, timestamp, audit log, role, RBAC, status change, "
        "error message, within, P95, p99, seconds, 403, encrypted, hash.\n"
        "FORBIDDEN - NEVER write ACs matching these patterns:\n"
        "  ? Under 8 words (e.g. 'System shows doctor availability' - TOO SHORT)\n"
        "  ? 'System confirms successful action'  ? 'Data is displayed'\n"
        "  ? 'Functionality works as expected'     ? 'User can view records'\n"
        "  ? 'Information is shown'                ? 'Data is presented'\n"
        "  ? 'Is displayed clearly'                ? 'Is shown correctly'\n"
        "Instead write measurable outcomes with conditions, actors, and state changes.\n"
        "\n## LENGTH GUARD (CRITICAL \u2014 HARD LIMITS)\n"
        f"TOTAL JSON output MUST be under 60000 characters. Maximum {_target_stories} stories.\n"
        "Each story: objective \u2264 15 words; flow: EXACTLY 3 steps each \u2264 10 words; "
        "ac: EXACTLY 3 criteria each 8-16 words; tags: max 3 items.\n"
        "Exceeding these limits WILL cause parse failure. Compact output is mandatory.\n"
    )

    # Build audit-friendly prompt messages
    _inputs_summary = (
        f"Project: {brief_d.get('title')}\n"
        f"Scope: {brief_d.get('scope')}\n"
        f"Domain: {(context_pack or {}).get('domain')}\n"
        f"core_journeys ({len(_core_journeys)}): {_core_journeys}\n"
        f"key_personas ({len(_personas)}): {_personas}\n"
        f"rag_hit_ids ({len(_rag_ids)}): {_rag_ids[:10]}\n"
        f"target_stories: {_target_stories}"
    )
    messages = [
        {"role": "system", "content": instructions},
        {"role": "user", "content": _inputs_summary},
        {"role": "user", "content": f"context_pack={stable_json(context_pack or {})}"},
        {"role": "user", "content": f"domain_pack={stable_json(domain_pack or {})}"},
    ]

    result = await run_with_schema(
        agent_name="business_analyst",
        system_instructions=instructions,
        messages=messages,
        context_items=[],
        tools=[],
        allowlist=set(),
        output_model=StoriesBundle,
        max_retries=2,
        max_output_tokens=32768,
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
                "agent": "business_analyst",
                "parse_errors": result.parse_errors,
            },
            node_id=node_id,
        )

    # maf/runner.py checks isinstance(af_out.output, list) for shadow compare.
    stories_list: list[dict[str, Any]] = (
        [s.model_dump() for s in result.value.stories] if result.value is not None else []
    )

    # ?? Post-processing: canonicalize journeys + coverage enforcement ??????????
    # NOTE: Persona normalization is handled centrally by normalize_guard in the
    # runner (covers both AF and deterministic paths).  Only journey canon,
    # per-journey cap, collapse detection, and NFR linking remain here.

    # Step 1: Canonicalize all journey fields (handles LLM title-case drift).
    for _s in stories_list:
        raw_j = str(_s.get("journey") or "").strip()
        if raw_j:
            _s["journey"] = canonicalize_journeys([raw_j])[0] if raw_j else _s["journey"]

    # Step 1b: Cap stories while preserving journey diversity.
    # canonicalize_stories sorts alphabetically then clamps - that biases against
    # journeys starting with letters N-Z.  Instead: cap at MAX_PER_JOURNEY per
    # journey first, then deduplicate, sort, and cap the total.
    _MAX_PER_JOURNEY = 3
    from maf.agents._schema_guard import canonicalize_stories as _canonicalize_stories
    # Per-journey cap (preserves all journeys)
    _j_counts: dict[str, int] = {}
    _capped: list[dict[str, Any]] = []
    for _s in stories_list:
        _jk = str(_s.get("journey") or "")
        if _j_counts.get(_jk, 0) < _MAX_PER_JOURNEY:
            _capped.append(_s)
            _j_counts[_jk] = _j_counts.get(_jk, 0) + 1
    # Stable dedup + ids (no further clamp - all journeys already capped)
    stories_list = _canonicalize_stories(_capped, max_stories=len(_capped) + 1)

    # Step 2: Check for coverage collapse (all stories got the same journey).
    _unique_j = {str(s.get("journey") or "") for s in stories_list}
    _collapsed = len(_unique_j) <= 1 and bool(_dp_journey) and _unique_j == {_dp_journey}
    if _collapsed and _core_journeys:
        # LLM anchored to domain_pack.journey - redistribute round-robin across core_journeys.
        await emit_trace(
            db=db,
            session_id=session_id,
            run_id=run_id,
            agent="business_analyst_af",
            type="ba.coverage_collapse_detected",
            data={
                "node_id": node_id,
                "collapsed_to": list(_unique_j),
                "expected_journeys": len(_core_journeys),
                "action": "redistributing_round_robin",
            },
            node_id=node_id,
        )
        for idx, _s in enumerate(stories_list):
            _s["journey"] = _core_journeys[idx % len(_core_journeys)]
        _unique_j = {str(s.get("journey") or "") for s in stories_list}

    # Step 3: If still fewer than 2 unique journeys across a non-trivial list,
    # emit a warning trace so the runner can add a run_warning.
    if len(stories_list) >= 4 and len(_unique_j) < 2:
        await emit_trace(
            db=db,
            session_id=session_id,
            run_id=run_id,
            agent="business_analyst_af",
            type="ba.coverage_insufficient_warning",
            data={
                "node_id": node_id,
                "unique_journeys": len(_unique_j),
                "journeys_present": list(_unique_j),
                "stories_count": len(stories_list),
            },
            node_id=node_id,
        )

    # ?? Post-processing Step 3: auto-link compliance NFRs ???????????????????
    from validate.nfr_linker import auto_link_nfrs as _auto_link_nfrs
    _constraints = list((brief_d.get("constraints") if isinstance(brief_d.get("constraints"), list) else None) or [])
    _auto_link_nfrs(stories_list, constraints=_constraints)

    return AgentResult(output=stories_list, usage=result.usage, raw=result.raw_text)
