# -*- coding: utf-8 -*-
from __future__ import annotations

import json
from collections import defaultdict
from typing import Any

from orchestrator.trace import emit_trace

import af.runtime as af_runtime

from maf.agents.uiux_agent import build_uiux_pack, _build_ui_contracts
from maf.agents.story_selector import select_screens_round_robin, UIUX_MAX_SCREENS
from maf.agents.normalize_guard import resolve_persona_to_canonical
from maf.state.contracts import UIUXPack, ScreenSpec

from .base import AgentResult, BaseAFAgent, af_mock_mode, run_with_schema, stable_json


class UIUXAFAgent(BaseAFAgent):
    name = "uiux_agent"

    def build_messages(
        self,
        *,
        brief: dict[str, Any],
        stories: list[dict[str, Any]],
        context_pack: dict[str, Any] | None,
    ) -> list[dict[str, str]]:
        journey_ids = sorted({str(s.get("journey") or "") for s in stories} - {""})
        target_screens = min(UIUX_MAX_SCREENS, max(len(journey_ids), 10))
        return [
            {
                "role": "system",
                "content": "You are a UI/UX Agent. Produce UIUXPack as strict JSON.",
            },
            {
                "role": "user",
                "content": (
                    f"Title: {brief.get('title')}\n"
                    f"Scope: {brief.get('scope')}\n"
                    f"Domain: {(context_pack or {}).get('domain')}\n"
                    f"Story count: {len(list(stories or []))}\n"
                    f"Journeys ({len(journey_ids)}): {', '.join(journey_ids)}\n"
                    "\n"
                    "SCREEN COVERAGE CONTRACT:\n"
                    f"  - Produce exactly {target_screens} screens (HARD CAP: {UIUX_MAX_SCREENS}).\n"
                    "  - Every screen MUST include a \"journey\" field set to one of the journey IDs above.\n"
                    "  - Distribute screens across journeys - do NOT cluster all screens under one journey.\n"
                    "  - Each screen must map to at least one story from the provided story list.\n"
                    "Return: a JSON object matching UIUXPack schema."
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
        """Mock-mode only: deterministic UIUXPack via build_uiux_pack."""
        _ = messages, model_config
        payload = context_items[0] if context_items else {}
        stories = list(payload.get("stories") or [])
        context_pack = payload.get("context_pack")
        domain_pack = payload.get("domain_pack")
        out = build_uiux_pack(
            stories=stories,
            context_pack=context_pack,
            domain_pack=domain_pack,
        )
        return json.dumps(out, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _ensure_required_screen_states(screen: ScreenSpec) -> ScreenSpec:
    states = dict(screen.states or {})

    defaults = {
        "loading": "Skeleton placeholder shown while screen data loads.",
        "empty": "Empty state explains that no matching records are available.",
        "error": "Error banner explains the failure and provides a retry action.",
        "success": "Success confirmation is shown after the action completes.",
        "validation_error": "Inline validation errors are shown before submission.",
        "permission_denied": "Access denied message is shown when the role lacks permission.",
    }

    for key, value in defaults.items():
        states.setdefault(key, value)

    return screen.model_copy(update={"states": states})


async def run_uiux_agent_af(
    *,
    db: Any,
    session_id: str,
    run_id: str,
    node_id: str,
    brief: dict[str, Any] | None,
    stories: list[dict[str, Any]] | None,
    context_pack: dict[str, Any] | None,
    domain_pack: dict[str, Any] | None,
    rag_hits: list[dict[str, Any]] | None,
    rag_manifest_hash: str | None,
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
        """Canonicalize UIUX role lists to allowed canonical roles only."""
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
        agent = UIUXAFAgent(runtime_module=af_runtime)
        messages = agent.build_messages(
            brief=brief_d, stories=stories_d, context_pack=context_pack
        )
        context_items = [
            {
                "brief": brief_d,
                "stories": stories_d,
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
    _schema_json = json.dumps(UIUXPack.model_json_schema(), ensure_ascii=False)
    _journey_ids = sorted({str(s.get("journey") or "") for s in stories_d} - {""})
    _target_screens = min(UIUX_MAX_SCREENS, max(len(_journey_ids), 10))
    instructions = (
        "You are the UI/UX Agent.\n"
        "Return ONLY valid JSON matching this exact JSON Schema. "
        "No prose, no markdown, no code fences.\n\n"
        "## SPRINT 6 UIUX QUALITY RULES\n"
        "Every screen.states MUST include all keys: loading, empty, error, success, validation_error, permission_denied.\n"
        "Components must be domain-specific and screen-specific. Do NOT return only generic components like Header, Content, Primary Action.\n"
        "Every derived_from_story_ids value MUST come from the provided stories list.\n"
        "Every permissions_required value MUST come from the allowed role list only.\n"
        "If a story cannot be represented safely as UI, include the risk in risks instead of inventing unsupported screens.\n"
        "Every screen must make clear who can view, create, edit, approve, or retry the action through permissions_required and ui_acceptance_criteria.\n\n"
        "## ROLE GOVERNANCE (MANDATORY)\n"
        f"Allowed roles for this run: [{_allowed_roles_text}]\n"
        "  - Use ONLY Allowed roles in screens[].permissions_required and ui_contracts[].permissions_required.\n"
        "  - Do NOT invent roles.\n"
        "  - FORBIDDEN permission tokens: authenticated, authenticated_user, logged_in, any_authenticated, public, anonymous, unauthenticated, guest, system.\n\n"
        "## REQUIRED TOP-LEVEL KEYS (ALL mandatory)\n"
        "Your JSON object MUST contain ALL of these keys:\n"
        "  1. \"screens\" - list of ScreenSpec objects (see SCREEN RULES below).\n"
        "  2. \"information_architecture\" - object with \"sections\" (list of "
        "{\"label\": str, \"children\": list[str]}) and \"navigation\" (list of strings).\n"
        "  3. \"design_tokens\" - object with \"colors\" (list of hex strings), "
        "\"typography\" (list of font specs), \"spacing\" (list of spacing tokens).\n"
        "  4. \"ui_acceptance_criteria\" - dict mapping screen names to lists of AC strings.\n"
        "  5. \"risks\" - list of UI/UX risk description strings.\n"
        "  6. \"ui_contracts\" - list of UIContract objects, one per screen. Each MUST include:\n"
        "     - \"screen_name\": matches a screen name from the screens list.\n"
        "     - \"derived_from_story_ids\": list of story IDs driving this screen.\n"
        "     - \"api_calls\": list of {\"method\", \"path\", \"purpose\"} dicts.\n"
        "     - \"permissions_required\": list of roles that can call these APIs.\n"
        "     - \"audit_events_emitted\": list of audit event strings.\n\n"
        f"HARD CAP: screens list must contain AT MOST {UIUX_MAX_SCREENS} items. "
        f"Target exactly {_target_screens} screens distributed across all journeys.\n\n"
        "## SCREEN RULES\n"
        "Every ScreenSpec object MUST include:\n"
        "  1. \"journey\" - set to one of: "
        f"{', '.join(_journey_ids) or 'unknown'}.\n"
        "  2. \"derived_from_story_ids\" - list of story IDs this screen derives from.\n"
        "  3. \"ui_acceptance_criteria\" - 4-8 testable criteria per screen. Each MUST include\n"
        "     at least one of: RBAC constraint, validation rule, state description, or audit behaviour.\n"
        "     FORBIDDEN: generic ACs like 'UI works correctly' or 'Data is displayed'.\n"
        "  4. \"states\" - object with keys: loading, empty, error, success, validation_error, permission_denied. Each value describes\n"
        "     what the user sees in that state (e.g. 'Skeleton placeholder while data loads').\n"
        "  5. \"permissions_required\" - list of roles that can access this screen.\n"
        "  6. \"components\" - list of UI component names present on this screen\n"
        "     (e.g. [\"Search Bar\", \"Data Table\", \"Pagination Controls\"] for a list screen,\n"
        "     or [\"Form\", \"Input Fields\", \"Validation Messages\", \"Submit Button\"] for a form screen).\n"
        "     MUST be non-empty - provide 2-6 relevant component names.\n\n"
        "## COVERAGE\n"
        "  - 1 screen per journey (or story group). Every journey must have at least 1 screen.\n"
        "  - Distribute screens across journeys - do NOT cluster all under one journey.\n\n"
        f"Schema: {_schema_json}"
    )
    messages = [
        {"role": "system", "content": instructions},
        {"role": "user", "content": f"brief={stable_json(brief_d)}"},
        {"role": "user", "content": f"stories={stable_json(stories_d)}"},
        {"role": "user", "content": f"context_pack={stable_json(context_pack or {})}"},
        {"role": "user", "content": f"domain_pack={stable_json(domain_pack or {})}"},
    ]

    result = await run_with_schema(
        agent_name="uiux_agent",
        system_instructions=instructions,
        messages=messages,
        context_items=[],
        tools=[],
        allowlist=set(),
        output_model=UIUXPack,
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
                "agent": "uiux_agent",
                "parse_errors": result.parse_errors,
            },
            node_id=node_id,
        )

    # ?? Post-processing: cap screens + assign missing journey fields ??????????????
    output_pack = result.value
    if output_pack is not None:
        screens = list(output_pack.screens or [])
        original_count = len(screens)

        # 1. Cap screens to UIUX_MAX_SCREENS using round-robin by journey.
        if len(screens) > UIUX_MAX_SCREENS:
            screens = select_screens_round_robin(screens, max_screens=UIUX_MAX_SCREENS)
            await emit_trace(
                db=db,
                session_id=session_id,
                run_id=run_id,
                agent="af",
                type="uiux.screens_capped",
                data={
                    "original_count": original_count,
                    "capped_to": len(screens),
                    "limit": UIUX_MAX_SCREENS,
                },
                node_id=node_id,
            )

        # 2. Assign journey to any screen that is missing one, cycling through known journeys.
        journey_cycle = _journey_ids if _journey_ids else ["unknown"]
        unmapped_idx = 0
        fixed_screens: list[ScreenSpec] = []
        for sc in screens:
            if not sc.journey:
                sc = sc.model_copy(update={"journey": journey_cycle[unmapped_idx % len(journey_cycle)]})
                unmapped_idx += 1
            fixed_screens.append(sc)
        fixed_screens = [_ensure_required_screen_states(sc) for sc in fixed_screens]

        if unmapped_idx:
            await emit_trace(
                db=db,
                session_id=session_id,
                run_id=run_id,
                agent="af",
                type="uiux.screens_journey_assigned",
                data={"assigned_count": unmapped_idx},
                node_id=node_id,
            )

        output_pack = output_pack.model_copy(update={"screens": fixed_screens})

        # 3. Fill ui_contracts deterministically if LLM omitted or under-populated them.
        if not output_pack.ui_contracts:
            output_pack = output_pack.model_copy(
                update={"ui_contracts": _build_ui_contracts(fixed_screens)}
            )

        # 4. Canonicalize permissions for screens and UI contracts.
        screen_role_maps = 0
        screen_role_drops = 0
        fixed_screens_2: list[ScreenSpec] = []
        for sc in list(output_pack.screens or []):
            _clean, _mapped, _dropped = _canonicalize_roles(list(sc.permissions_required or []))
            screen_role_maps += _mapped
            screen_role_drops += _dropped
            fixed_screens_2.append(
                _ensure_required_screen_states(
                    sc.model_copy(update={"permissions_required": _clean})
                )
            )

        fixed_contracts = []
        contract_role_maps = 0
        contract_role_drops = 0
        for ctr in list(output_pack.ui_contracts or []):
            _clean, _mapped, _dropped = _canonicalize_roles(list(ctr.permissions_required or []))
            contract_role_maps += _mapped
            contract_role_drops += _dropped
            fixed_contracts.append(ctr.model_copy(update={"permissions_required": _clean}))

        output_pack = output_pack.model_copy(
            update={"screens": fixed_screens_2, "ui_contracts": fixed_contracts}
        )

        if (screen_role_maps + contract_role_maps + screen_role_drops + contract_role_drops) > 0:
            await emit_trace(
                db=db,
                session_id=session_id,
                run_id=run_id,
                agent="af",
                type="uiux.permissions_canonicalized",
                data={
                    "screen_role_mapped_count": screen_role_maps,
                    "screen_role_dropped_count": screen_role_drops,
                    "contract_role_mapped_count": contract_role_maps,
                    "contract_role_dropped_count": contract_role_drops,
                },
                node_id=node_id,
            )


    return AgentResult(
        output=output_pack.model_dump() if output_pack is not None else {},
        usage=result.usage,
        raw=result.raw_text,
    )
