# -*- coding: utf-8 -*-
from __future__ import annotations

import copy
import json
import logging
from typing import Any

from pydantic import BaseModel, Field

from orchestrator.trace import emit_trace

import af.runtime as af_runtime

from maf.agents.gap_agent import apply_gap_patches, _sorted_gaps, _make_story_for_gap
from maf.agents._schema_guard import canonicalize_stories
from maf.agents.normalize_guard import resolve_persona_to_canonical

from .base import AgentResult, BaseAFAgent, af_mock_mode, run_with_schema, stable_json

logger = logging.getLogger(__name__)


class GapAgentOut(BaseModel):
    """AF gap agent returns patch *actions* - not a full story list.

    The LLM only emits small action objects (add_story, update_story, add_tag).
    Post-processing applies them deterministically to the original story list
    so the runner receives the familiar ``{"stories": [...], "patch": {...}}``
    contract unchanged.
    """

    actions: list[dict[str, Any]] = Field(
        description=(
            'List of patch actions. Each dict must have an "op" key: '
            '"add_story" (+ "story"), "update_story" (+ "story_id", "fields"), '
            '"add_tag" (+ "story_id", "tag").'
        ),
    )
    patch: dict[str, Any] = Field(default_factory=dict)


# Fields that the LLM is allowed to write via update_story.
# Protected fields (id, created_at, domain, etc.) are blocked to preserve
# determinism and prevent downstream ID/targeting corruption.
_SAFE_UPDATE_FIELDS: frozenset[str] = frozenset({
    "title", "story", "objective", "flow",
    "ac", "acceptance_criteria", "tags", "journey", "persona",
})


def _validate_action(action: dict[str, Any]) -> str | None:
    """Return an error string if the action is malformed, else None."""
    op = action.get("op")
    if op not in ("add_story", "update_story", "add_tag"):
        return f"unknown op {op!r}"
    if op == "add_story" and not isinstance(action.get("story"), dict):
        return "add_story missing 'story' dict"
    if op == "update_story" and not isinstance(action.get("fields"), dict):
        return "update_story missing 'fields' dict"
    if op == "add_tag" and not action.get("tag"):
        return "add_tag missing 'tag'"
    return None


def _apply_af_gap_actions(
    stories: list[dict[str, Any]],
    actions: list[dict[str, Any]],
    *,
    max_stories: int = 50,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Apply LLM-generated patch actions to the existing story list.

    Supported ops:
      - ``add_story``:    append a brand-new story dict.
      - ``update_story``: merge allowed *fields* into the story matching *story_id*.
      - ``add_tag``:      append *tag* to the story's ``tags`` list.

    Returns (patched_stories, action_meta).
    action_meta contains telemetry: unknown_story_ids, blocked_updates,
    invalid_actions - useful for debugging "Gap ran but didn't help" scenarios.

    canonicalize_stories enforces stable ordering, deduplication, and stable
    IDs. max_stories is a true upper cap (never a floor).
    """
    result = copy.deepcopy(stories)
    # Build index only from stories that have a non-empty ID
    index = {str(s.get("id") or ""): s for s in result if str(s.get("id") or "")}

    unknown_ids: list[str] = []
    blocked_updates: list[str] = []
    invalid_actions: list[dict[str, Any]] = []

    for action in actions:
        # Pre-validate before dispatching - catches missing keys, wrong types
        err = _validate_action(action)
        if err:
            invalid_actions.append({"action": action, "error": err})
            logger.warning("AF gap invalid action skipped: %s", err)
            continue

        op = str(action.get("op") or "")

        if op == "add_story":
            new_story = action.get("story")
            if isinstance(new_story, dict) and new_story:
                result.append(new_story)
                sid = str(new_story.get("id") or "")
                if sid:
                    index[sid] = new_story

        elif op == "update_story":
            sid = str(action.get("story_id") or "")
            fields = action.get("fields") or {}
            if not sid or sid not in index:
                if sid:
                    unknown_ids.append(sid)
                    logger.warning("AF gap update_story: story_id %r not found - skipped", sid)
                continue
            target = index[sid]
            safe = {k: v for k, v in fields.items() if k in _SAFE_UPDATE_FIELDS}
            blocked = [k for k in fields if k not in _SAFE_UPDATE_FIELDS]
            if blocked:
                logger.warning(
                    "AF gap update_story: blocked protected fields %r on story %r", blocked, sid
                )
                blocked_updates.extend(blocked)
            target.update(safe)

        elif op == "add_tag":
            sid = str(action.get("story_id") or "")
            tag = action.get("tag")
            if not sid or sid not in index:
                if sid:
                    unknown_ids.append(sid)
                    logger.warning("AF gap add_tag: story_id %r not found - skipped", sid)
                continue
            target = index[sid]
            tags = list(target.get("tags") or [])
            if tag not in tags:
                tags.append(tag)
            target["tags"] = tags

    action_meta: dict[str, Any] = {
        "unknown_story_ids": unknown_ids,
        "unknown_story_id_count": len(unknown_ids),
        "blocked_updates": blocked_updates,
        "invalid_actions": invalid_actions,
        "invalid_action_count": len(invalid_actions),
    }

    # canonicalize_stories: stable IDs (hash-based), field normalization,
    # AC clamping, stable sort (journey, persona, title, id), deduplication.
    # max_stories is a hard cap - never allows unbounded growth.
    patched = canonicalize_stories(result, max_stories=max_stories)
    return patched, action_meta


class GapAFAgent(BaseAFAgent):
    name = "gap_agent"

    def build_messages(
        self,
        *,
        brief: dict[str, Any],
        domain_pack: dict[str, Any] | None,
        max_patches: int,
    ) -> list[dict[str, str]]:
        return [
            {
                "role": "system",
                "content": "You are a Gap Remediation Agent. Produce patched stories as strict JSON.",
            },
            {
                "role": "user",
                "content": (
                    f"Title: {brief.get('title')}\n"
                    f"Domain: {(domain_pack or {}).get('domain')}\n"
                    f"Max patches: {int(max_patches)}\n"
                    "Return a JSON object with keys: actions, patch."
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
        """Mock-mode: emit actions format so the same _apply_af_gap_actions
        post-processor is exercised - identical path to real LLM mode."""
        _ = messages, model_config
        payload = context_items[0] if context_items else {}
        gap_report = payload.get("gap_report")
        domain_pack = payload.get("domain_pack")
        max_patches = int(payload.get("max_patches") or 5)
        domain = str((domain_pack or {}).get("domain") or "generic")

        gaps = _sorted_gaps(gap_report)[:max_patches]
        actions = [
            {"op": "add_story", "story": _make_story_for_gap(gap=g, domain=domain)}
            for g in gaps
        ]
        # Return actions format - BaseAFAgent parses this as GapAgentOut,
        # then run_gap_agent_af calls _apply_af_gap_actions (same path as real LLM).
        out = {"actions": actions, "patch": {}}
        return json.dumps(out, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


async def run_gap_agent_af(
    *,
    db: Any,
    session_id: str,
    run_id: str,
    node_id: str,
    brief: dict[str, Any] | None,
    gap_report: dict[str, Any] | None,
    quality_report: dict[str, Any] | None,
    stories: list[dict[str, Any]] | None,
    domain_pack: dict[str, Any] | None,
    max_patches: int,
    max_stories: int = 50,
    rag_hits: list[dict[str, Any]] | None,
    rag_manifest_hash: str | None,
    rich_roles: list[str] | None = None,
) -> AgentResult:
    brief_d = dict(brief or {})

    _stories_d = list(stories or [])
    _allowed_roles = sorted({str(r).strip() for r in list(rich_roles or []) if str(r).strip()})
    _allowed_roles_text = ", ".join(_allowed_roles) if _allowed_roles else "(none provided)"

    def _canonicalize_action_personas(raw_actions: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int, int]:
        """Canonicalize persona in add_story/update_story gap actions."""
        _domain = str((domain_pack or {}).get("domain") or "")
        out: list[dict[str, Any]] = []
        mapped_count = 0
        dropped_count = 0

        for action in list(raw_actions or []):
            a = copy.deepcopy(action)
            op = str(a.get("op") or "")
            if op == "add_story" and isinstance(a.get("story"), dict):
                story = dict(a["story"])
                raw_persona = str(story.get("persona") or "").strip()
                if raw_persona:
                    resolved, was_mapped, _reason = resolve_persona_to_canonical(
                        raw_role=raw_persona,
                        allowed_roles=_allowed_roles,
                        domain_id=_domain,
                    )
                    if was_mapped:
                        mapped_count += 1
                    if _allowed_roles and resolved not in _allowed_roles:
                        dropped_count += 1
                        continue
                    story["persona"] = resolved
                a["story"] = story

            if op == "update_story" and isinstance(a.get("fields"), dict):
                fields = dict(a["fields"])
                raw_persona = str(fields.get("persona") or "").strip()
                if raw_persona:
                    resolved, was_mapped, _reason = resolve_persona_to_canonical(
                        raw_role=raw_persona,
                        allowed_roles=_allowed_roles,
                        domain_id=_domain,
                    )
                    if was_mapped:
                        mapped_count += 1
                    if _allowed_roles and resolved not in _allowed_roles:
                        fields.pop("persona", None)
                        dropped_count += 1
                    else:
                        fields["persona"] = resolved
                a["fields"] = fields

            out.append(a)

        return out, mapped_count, dropped_count

    if af_mock_mode():
        # Unit-test / mock path: uses _forced_response_text via BaseAFAgent.
        agent = GapAFAgent(runtime_module=af_runtime)
        messages = agent.build_messages(
            brief=brief_d, domain_pack=domain_pack, max_patches=int(max_patches)
        )
        context_items = [
            {
                "brief": brief_d,
                "gap_report": gap_report,
                "quality_report": quality_report,
                "stories": _stories_d,
                "domain_pack": domain_pack,
                "max_patches": int(max_patches),
                "max_stories": int(max_stories),
                "rag_hits": list(rag_hits or []),
                "rag_manifest_hash": rag_manifest_hash,
            }
        ]
        model_config = dict(
            (brief_d.get("run_config") if isinstance(brief_d.get("run_config"), dict) else {}) or {}
        )
        mock_result = await agent.run(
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

        # Apply the same post-processing as the real LLM path so mock mode
        # exercises _apply_af_gap_actions (allowlist, telemetry, canonicalize).
        # _forced_response_text returns {"actions": [...], "patch": {}} - NOT
        # the final {"stories": ..., "patch": ...} shape the runner expects.
        mock_output = mock_result.output if isinstance(mock_result.output, dict) else {}
        mock_actions_raw = list(mock_output.get("actions") or [])
        mock_actions, mock_mapped, mock_dropped = _canonicalize_action_personas(mock_actions_raw)
        mock_patched, mock_meta = _apply_af_gap_actions(
            _stories_d, mock_actions, max_stories=max_stories
        )
        mock_patch_meta = dict(mock_output.get("patch") or {})
        mock_patch_meta.setdefault("af_actions_count", len(mock_actions))
        mock_patch_meta["repair_persona_alias"] = int(mock_mapped)
        mock_patch_meta["drop_unresolved_persona"] = int(mock_dropped)
        mock_patch_meta.update(mock_meta)
        return AgentResult(
            output={"stories": mock_patched, "patch": mock_patch_meta},
            usage=mock_result.usage,
            raw=mock_result.raw,
        )

    # ?? Phase E path: run_with_schema ????????????????????????????????????????????
    _schema_json = json.dumps(GapAgentOut.model_json_schema(), ensure_ascii=False)
    instructions = (
        "You are the Gap Remediation Agent.\n"
        "Return ONLY valid JSON matching this exact JSON Schema. "
        "No prose, no markdown, no code fences.\n"
        "## ROLE GOVERNANCE (MANDATORY)\n"
        f"Allowed personas for this run: [{_allowed_roles_text}]\n"
        "  - In add_story and update_story actions, persona MUST be one of Allowed personas.\n"
        "  - Do NOT emit legacy ontology personas (e.g. Lab Technician, Billing Operator, Clerk, Staff) unless they are explicitly in Allowed personas.\n\n"
        f"Schema: {_schema_json}\n\n"
        "## OUTPUT FORMAT: PATCH ACTIONS (not a full story list)\n"
        "Do NOT return the full story list.  Instead return an \"actions\" array.\n"
        "Each action is a small object with an \"op\" key:\n\n"
        "  {\"op\": \"add_story\", \"story\": { ...full new story object... }}\n"
        "    -> Creates a brand-new story to fill a coverage gap.\n\n"
        "  {\"op\": \"update_story\", \"story_id\": \"<existing id>\", "
        "\"fields\": {\"acceptance_criteria\": [...], ...}}\n"
        "    -> Merges the given fields into the existing story.\n\n"
        "  {\"op\": \"add_tag\", \"story_id\": \"<existing id>\", \"tag\": \"security\"}\n"
        "    -> Appends a tag to an existing story.\n\n"
        f"Max {int(max_patches)} actions.  Only emit actions for gaps that need fixing.\n"
        f"TARGET: after applying all actions the total story count should reach approximately 20.\n"
        f"Add new stories via 'add_story' actions to fill any remaining gap up to 20.\n\n"
        "## EXAMPLE OUTPUT\n"
        "{\n"
        '  "actions": [\n'
        '    {"op": "add_story", "story": {"id": "story_gap_1", "title": "...", '
        '"acceptance_criteria": ["..."]}},\n'
        '    {"op": "update_story", "story_id": "story_abc", '
        '"fields": {"acceptance_criteria": ["new AC 1", "new AC 2"]}},\n'
        '    {"op": "add_tag", "story_id": "story_xyz", "tag": "audit"}\n'
        "  ],\n"
        '  "patch": {"summary": "Added 1 story, updated 1, tagged 1"}\n'
        "}\n\n"
        "## GAP PATCH QUALITY RULES (MANDATORY)\n"
        "Each patched story MUST have unique, specific acceptance criteria:\n"
        "  - Every AC must be at least 8 words long.\n"
        "  - Each AC must include a measurable condition: timestamp, role, status change, "
        "error message, P95, RBAC, validated, rejected, blocked, 403, within, seconds.\n"
        "  - ACs must be UNIQUE to the specific gap - NEVER reuse the same AC text across patches.\n"
        "  - Journey gaps: include field validation, state transitions, audit logging with actor ID.\n"
        "  - Role gaps: include RBAC enforcement, role-specific audit events, 403 error handling.\n"
        "  - NFR gaps: include measurable thresholds (response times, uptime %, error rates).\n"
        "FORBIDDEN: generic ACs like 'The system supports the described journey end-to-end.' "
        "or 'Validation errors are shown with actionable messages.' - these are too vague.\n"
    )
    messages = [
        {"role": "system", "content": instructions},
        {"role": "user", "content": f"brief={stable_json(brief_d)}"},
        {"role": "user", "content": f"gap_report={stable_json(gap_report or {})}"},
        {"role": "user", "content": f"quality_report={stable_json(quality_report or {})}"},
        {"role": "user", "content": f"stories={stable_json(_stories_d)}"},
        {"role": "user", "content": f"domain_pack={stable_json(domain_pack or {})}"},
        {"role": "user", "content": f"max_patches={int(max_patches)}"},
    ]

    result = await run_with_schema(
        agent_name="gap_agent",
        system_instructions=instructions,
        messages=messages,
        context_items=[],
        tools=[],
        allowlist=set(),
        output_model=GapAgentOut,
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
                "agent": "gap_agent",
                "parse_errors": result.parse_errors,
            },
            node_id=node_id,
        )

    # ?? Post-processing: apply actions to input stories ???????????????????????
    # The LLM returns small patch *actions*; we apply them deterministically
    # and surface the familiar {"stories": [...], "patch": {...}} to the runner.
    if result.value is not None:
        actions_raw = list(result.value.actions or [])
        actions, action_persona_mapped, action_persona_dropped = _canonicalize_action_personas(actions_raw)
        patched_stories, action_meta = _apply_af_gap_actions(
            _stories_d, actions, max_stories=max_stories
        )
        patch_meta = dict(result.value.patch or {})
        patch_meta.setdefault("af_actions_count", len(actions))
        patch_meta["repair_persona_alias"] = int(action_persona_mapped)
        patch_meta["drop_unresolved_persona"] = int(action_persona_dropped)
        patch_meta.update(action_meta)
        output = {"stories": patched_stories, "patch": patch_meta}

        if action_persona_mapped or action_persona_dropped:
            await emit_trace(
                db=db,
                session_id=session_id,
                run_id=run_id,
                agent="af",
                type="gap.actions_persona_canonicalized",
                data={
                    "mapped_count": int(action_persona_mapped),
                    "dropped_count": int(action_persona_dropped),
                },
                node_id=node_id,
            )
    else:
        output = {}

    return AgentResult(
        output=output,
        usage=result.usage,
        raw=result.raw_text,
    )
