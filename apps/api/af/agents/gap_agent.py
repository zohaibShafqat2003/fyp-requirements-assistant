from __future__ import annotations

import copy
import json
import logging
from typing import Any

from pydantic import BaseModel, Field

from orchestrator.trace import emit_trace

import af.runtime as af_runtime

from maf.agents.gap_agent import apply_gap_patches

from .base import AgentResult, BaseAFAgent, af_mock_mode, run_with_schema, stable_json

logger = logging.getLogger(__name__)


class GapAgentOut(BaseModel):
    """AF gap agent returns patch *actions* — not a full story list.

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


def _apply_af_gap_actions(
    stories: list[dict[str, Any]],
    actions: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Apply LLM-generated patch actions to the existing story list.

    Supported ops:
      - ``add_story``:    append a brand-new story dict.
      - ``update_story``: merge *fields* into the story matching *story_id*.
      - ``add_tag``:      append *tag* to the story's ``tags`` list.

    Unknown ops are silently skipped (logged at WARNING).
    Returns a **new** list — originals are deep-copied to avoid mutation.
    """
    result = copy.deepcopy(stories)
    index = {str(s.get("id") or ""): s for s in result}

    for action in actions:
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
            fields = action.get("fields")
            if sid and isinstance(fields, dict) and sid in index:
                target = index[sid]
                for k, v in fields.items():
                    target[k] = v

        elif op == "add_tag":
            sid = str(action.get("story_id") or "")
            tag = action.get("tag")
            if sid and tag and sid in index:
                target = index[sid]
                tags = list(target.get("tags") or [])
                if tag not in tags:
                    tags.append(tag)
                target["tags"] = tags

        else:
            logger.warning("AF gap action: unknown op %r — skipped", op)

    return result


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
                    "Return a JSON object with keys: stories, patch."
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
        """Mock-mode only: deterministic gap patches via apply_gap_patches."""
        _ = messages, model_config
        payload = context_items[0] if context_items else {}
        gap_report = payload.get("gap_report")
        quality_report = payload.get("quality_report")
        stories = list(payload.get("stories") or [])
        domain_pack = payload.get("domain_pack")
        max_patches = int(payload.get("max_patches") or 5)
        new_stories, patch = apply_gap_patches(
            gap_report=gap_report,
            quality_report=quality_report,
            stories=stories,
            domain_pack=domain_pack,
            max_patches=max_patches,
        )
        out = {"stories": new_stories, "patch": patch}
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
    rag_hits: list[dict[str, Any]] | None,
    rag_manifest_hash: str | None,
) -> AgentResult:
    brief_d = dict(brief or {})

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
                "stories": list(stories or []),
                "domain_pack": domain_pack,
                "max_patches": int(max_patches),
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

    # ── Phase E path: run_with_schema ────────────────────────────────────────────
    _schema_json = json.dumps(GapAgentOut.model_json_schema(), ensure_ascii=False)
    _stories_d = list(stories or [])
    instructions = (
        "You are the Gap Remediation Agent.\n"
        "Return ONLY valid JSON matching this exact JSON Schema. "
        "No prose, no markdown, no code fences.\n"
        f"Schema: {_schema_json}\n\n"
        "## OUTPUT FORMAT: PATCH ACTIONS (not a full story list)\n"
        "Do NOT return the full story list.  Instead return an \"actions\" array.\n"
        "Each action is a small object with an \"op\" key:\n\n"
        "  {\"op\": \"add_story\", \"story\": { ...full new story object... }}\n"
        "    → Creates a brand-new story to fill a coverage gap.\n\n"
        "  {\"op\": \"update_story\", \"story_id\": \"<existing id>\", "
        "\"fields\": {\"acceptance_criteria\": [...], ...}}\n"
        "    → Merges the given fields into the existing story.\n\n"
        "  {\"op\": \"add_tag\", \"story_id\": \"<existing id>\", \"tag\": \"security\"}\n"
        "    → Appends a tag to an existing story.\n\n"
        f"Max {int(max_patches)} actions.  Only emit actions for gaps that need fixing.\n\n"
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
        "  - ACs must be UNIQUE to the specific gap — NEVER reuse the same AC text across patches.\n"
        "  - Journey gaps: include field validation, state transitions, audit logging with actor ID.\n"
        "  - Role gaps: include RBAC enforcement, role-specific audit events, 403 error handling.\n"
        "  - NFR gaps: include measurable thresholds (response times, uptime %, error rates).\n"
        "FORBIDDEN: generic ACs like 'The system supports the described journey end-to-end.' "
        "or 'Validation errors are shown with actionable messages.' — these are too vague.\n"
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

    # ── Post-processing: apply actions to input stories ───────────────────────
    # The LLM returns small patch *actions*; we apply them deterministically
    # and surface the familiar {"stories": [...], "patch": {...}} to the runner.
    if result.value is not None:
        actions = list(result.value.actions or [])
        patched_stories = _apply_af_gap_actions(_stories_d, actions)
        patch_meta = dict(result.value.patch or {})
        patch_meta.setdefault("af_actions_count", len(actions))
        output = {"stories": patched_stories, "patch": patch_meta}
    else:
        output = {}

    return AgentResult(
        output=output,
        usage=result.usage,
        raw=result.raw_text,
    )
