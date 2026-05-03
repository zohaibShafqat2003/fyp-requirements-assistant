# -*- coding: utf-8 -*-
from __future__ import annotations

import copy
import json
import logging
from typing import Any

from pydantic import BaseModel, Field

from orchestrator.trace import emit_trace

import af.runtime as af_runtime

from maf.agents.gap_agent import _sorted_gaps, _make_story_for_gap
from maf.agents._schema_guard import canonicalize_stories
from maf.agents.normalize_guard import resolve_persona_to_canonical
from maf.agents.persona_confidence import decide_persona_for_flow, persona_repair_payload

from .base import AgentResult, BaseAFAgent, af_mock_mode, run_with_schema, stable_json

logger = logging.getLogger(__name__)


class GapAgentOut(BaseModel):
    """AF gap agent returns patch *actions* - not a full story list.

    The LLM only emits bounded action objects.
    Post-processing applies them deterministically to the original story list
    so the runner receives the familiar ``{"stories": [...], "patch": {...}}``
    contract unchanged.
    """

    actions: list[dict[str, Any]] = Field(
        description=(
            'List of patch actions. Each dict must have an "op" key: '
            '"add_story" (+ "story"), "update_story" (+ "story_id", "fields"), '
            '"add_tag" (+ "story_id", "tag"), '
            '"add_acceptance_criterion" (+ "story_id", "acceptance_criterion"), '
            '"add_derived_nfr" (+ "story_id"), '
            '"add_nfr_control" (+ "story_id"), '
            '"dedupe_merge" (+ "keep_id", "drop_id").'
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
    if op not in (
        "add_story",
        "update_story",
        "add_tag",
        "add_acceptance_criterion",
        "add_derived_nfr",
        "add_nfr_control",
        "dedupe_merge",
    ):
        return f"reject_invalid_action:unknown op {op!r}"
    if op == "add_story" and not isinstance(action.get("story"), dict):
        return "reject_invalid_action:add_story missing 'story' dict"
    if op == "update_story" and not isinstance(action.get("fields"), dict):
        return "reject_invalid_action:update_story missing 'fields' dict"
    if op == "add_tag" and not action.get("tag"):
        return "reject_invalid_action:add_tag missing 'tag'"
    if op == "add_acceptance_criterion":
        if not action.get("story_id"):
            return "reject_invalid_action:add_acceptance_criterion missing 'story_id'"
        crit = action.get("acceptance_criterion") or action.get("criterion") or action.get("ac")
        if not str(crit or "").strip():
            return "reject_invalid_action:add_acceptance_criterion missing criterion text"
    if op in ("add_derived_nfr", "add_nfr_control") and not action.get("story_id"):
        return f"reject_invalid_action:{op} missing 'story_id'"
    if op == "dedupe_merge":
        keep_id = str(action.get("keep_id") or ((action.get("story") or {}).get("keep_id") or "")).strip()
        drop_id = str(action.get("drop_id") or ((action.get("story") or {}).get("drop_id") or "")).strip()
        if not keep_id or not drop_id:
            return "reject_invalid_action:dedupe_merge requires keep_id and drop_id"
    return None


def _is_nfr_only_empty_flow_story(story: dict[str, Any]) -> bool:
    tags = {str(t).strip().lower() for t in list(story.get("tags") or []) if str(t).strip()}
    title = str(story.get("title") or "").lower()
    text = str(story.get("story") or "").lower()
    flow = list(story.get("flow") or [])
    nfr_terms = {
        "nfr",
        "performance",
        "reliability",
        "availability",
        "scalability",
        "security",
        "usability",
        "data_protection",
        "error_handling",
        "secrets_management",
    }
    looks_nfr = bool(tags & nfr_terms) or any(term in title or term in text for term in nfr_terms if term != "nfr")
    return looks_nfr and len(flow) == 0


def _validate_add_story_guard(story: dict[str, Any]) -> str | None:
    persona = str(story.get("persona") or "").strip()
    journey = str(story.get("journey") or "").strip()
    flow = [str(x).strip() for x in list(story.get("flow") or []) if str(x).strip()]
    ac = [str(x).strip() for x in list(story.get("ac") or story.get("acceptance_criteria") or []) if str(x).strip()]

    if not persona:
        return "reject_missing_persona:add_story rejected: missing persona"
    if not journey:
        return "reject_missing_journey:add_story rejected: missing journey"
    if len(flow) < 3:
        return "reject_short_flow:add_story rejected: flow must have at least 3 steps"
    if len(ac) < 3:
        return "reject_short_ac:add_story rejected: acceptance criteria must have at least 3 items"
    if _is_nfr_only_empty_flow_story(story):
        return "reject_nfr_empty_flow:add_story rejected: nfr-only empty-flow story is not allowed"
    return None


def _reason_code(error_text: str) -> str:
    text = str(error_text or "").strip().lower()
    if ":" in text and text.startswith("reject_"):
        return text.split(":", 1)[0]
    if "story_id not found" in text:
        return "reject_story_not_found"
    if "keep/drop story missing" in text:
        return "reject_story_not_found"
    if "empty acceptance criterion" in text:
        return "reject_invalid_action"
    return "reject_invalid_action"


def _is_nfr_candidate_story(story: dict[str, Any]) -> bool:
    tags = {
        str(t).strip().lower()
        for t in list(story.get("tags") or [])
        if str(t).strip()
    }
    title = str(story.get("title") or "").lower()
    text = str(story.get("story") or "").lower()
    objective = str(story.get("objective") or "").lower()
    nfr_terms = {
        "nfr",
        "performance",
        "reliability",
        "availability",
        "scalability",
        "security",
        "usability",
        "latency",
        "uptime",
        "throughput",
        "response time",
        "error rate",
    }
    return bool(tags & nfr_terms) or any(
        term in title or term in text or term in objective
        for term in nfr_terms
    )


def _has_nfr_patch_targets(repair_advice: dict[str, Any] | None) -> bool:
    advice = dict(repair_advice or {})
    for item in list(advice.get("gap_fix_plan") or []):
        if not isinstance(item, dict):
            continue
        gap_type = str(item.get("gap_type") or "").strip().lower()
        action = str(item.get("recommended_action") or "").strip().lower()
        targets = [str(x).strip() for x in list(item.get("target_story_ids") or []) if str(x).strip()]
        if gap_type == "nfr_category" and action == "patch_existing_story" and targets:
            return True
    return False


def _build_patch_summary(meta: dict[str, Any]) -> str:
    requested = int(meta.get("actions_requested") or 0)
    applied = int(meta.get("actions_applied") or 0)
    rejected = int(meta.get("actions_rejected") or 0)
    applied_ops = dict(meta.get("op_counts_applied") or {})
    rejected_ops = dict(meta.get("op_counts_rejected") or {})
    return (
        f"Requested {requested} actions; applied {applied}; rejected {rejected}. "
        f"Applied ops: {applied_ops}. Rejected ops: {rejected_ops}."
    )


def _apply_af_gap_actions(
    stories: list[dict[str, Any]],
    actions: list[dict[str, Any]],
    *,
    max_stories: int = 50,
    repair_advice: dict[str, Any] | None = None,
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
    rejected_actions: list[dict[str, Any]] = []
    per_op_requested: dict[str, int] = {}
    per_op_applied: dict[str, int] = {}
    per_op_rejected: dict[str, int] = {}
    requested_count = 0
    applied_count = 0
    rejected_count = 0
    _nfr_targets_available = _has_nfr_patch_targets(repair_advice)

    def _inc(counter: dict[str, int], op_name: str) -> None:
        counter[op_name] = int(counter.get(op_name, 0)) + 1

    for action in actions:
        op = str(action.get("op") or "")
        requested_count += 1
        _inc(per_op_requested, op)

        # Pre-validate before dispatching - catches missing keys, wrong types
        err = _validate_action(action)
        if err:
            invalid_actions.append({"action": action, "error": err})
            rejected_actions.append({"op": op, "reason": err})
            rejected_count += 1
            _inc(per_op_rejected, op)
            logger.warning("AF gap invalid action skipped: %s", err)
            continue

        if op == "add_story":
            new_story = action.get("story")
            if isinstance(new_story, dict) and new_story:
                if _nfr_targets_available and _is_nfr_candidate_story(new_story):
                    guard_error = "reject_nfr_add_story_with_targets:add_story rejected: nfr gap must patch target_story_ids first"
                    rejected_actions.append({"op": op, "reason": guard_error})
                    rejected_count += 1
                    _inc(per_op_rejected, op)
                    logger.warning("AF gap add_story skipped: %s", guard_error)
                    continue
                guard_error = _validate_add_story_guard(new_story)
                if guard_error:
                    rejected_actions.append({"op": op, "reason": guard_error})
                    rejected_count += 1
                    _inc(per_op_rejected, op)
                    logger.warning("AF gap add_story skipped: %s", guard_error)
                    continue
                result.append(new_story)
                sid = str(new_story.get("id") or "")
                if sid:
                    index[sid] = new_story
                applied_count += 1
                _inc(per_op_applied, op)

        elif op == "update_story":
            sid = str(action.get("story_id") or "")
            fields = action.get("fields") or {}
            if not sid or sid not in index:
                if sid:
                    unknown_ids.append(sid)
                    logger.warning("AF gap update_story: story_id %r not found - skipped", sid)
                rejected_actions.append({"op": op, "reason": f"story_id not found: {sid or '<empty>'}"})
                rejected_count += 1
                _inc(per_op_rejected, op)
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
            applied_count += 1
            _inc(per_op_applied, op)

        elif op == "add_tag":
            sid = str(action.get("story_id") or "")
            tag = action.get("tag")
            if not sid or sid not in index:
                if sid:
                    unknown_ids.append(sid)
                    logger.warning("AF gap add_tag: story_id %r not found - skipped", sid)
                rejected_actions.append({"op": op, "reason": f"story_id not found: {sid or '<empty>'}"})
                rejected_count += 1
                _inc(per_op_rejected, op)
                continue
            target = index[sid]
            tags = list(target.get("tags") or [])
            if tag not in tags:
                tags.append(tag)
            target["tags"] = tags
            applied_count += 1
            _inc(per_op_applied, op)

        elif op == "add_acceptance_criterion":
            sid = str(action.get("story_id") or "")
            criterion = (
                action.get("acceptance_criterion")
                or action.get("criterion")
                or action.get("ac")
            )
            crit = str(criterion or "").strip()
            if not sid or sid not in index:
                rejected_actions.append({"op": op, "reason": f"story_id not found: {sid or '<empty>'}"})
                rejected_count += 1
                _inc(per_op_rejected, op)
                continue
            if not crit:
                rejected_actions.append({"op": op, "reason": "empty acceptance criterion"})
                rejected_count += 1
                _inc(per_op_rejected, op)
                continue
            target = index[sid]
            ac = list(target.get("ac") or target.get("acceptance_criteria") or [])
            if crit not in ac:
                ac.append(crit)
            target["ac"] = ac
            target.pop("acceptance_criteria", None)

            category = str(
                action.get("category")
                or action.get("tag")
                or action.get("nfr_category")
                or ""
            ).strip().lower()
            nfr_id = str(action.get("nfr_id") or "").strip()

            if category:
                tags = list(target.get("tags") or [])
                if category not in tags:
                    tags.append(category)
                target["tags"] = sorted(set(str(t).strip() for t in tags if str(t).strip()))

            if nfr_id:
                linked = list(target.get("linked_nfr_ids") or [])
                if nfr_id not in linked:
                    linked.append(nfr_id)
                target["linked_nfr_ids"] = sorted(
                    set(str(x).strip() for x in linked if str(x).strip())
                )

                trace_hints = dict(target.get("trace_hints") or {})
                nfr_hints = list(trace_hints.get("nfr_hint_ids") or [])
                if nfr_id not in nfr_hints:
                    nfr_hints.append(nfr_id)
                trace_hints["nfr_hint_ids"] = sorted(set(str(x).strip() for x in nfr_hints if str(x).strip()))
                target["trace_hints"] = trace_hints

            applied_count += 1
            _inc(per_op_applied, op)

        elif op == "add_derived_nfr":
            sid = str(action.get("story_id") or "")
            if not sid or sid not in index:
                rejected_actions.append({"op": op, "reason": f"story_id not found: {sid or '<empty>'}"})
                rejected_count += 1
                _inc(per_op_rejected, op)
                continue
            target = index[sid]
            tags = list(target.get("tags") or [])
            if "nfr" not in tags:
                tags.append("nfr")
            target["tags"] = sorted(set(str(t).strip() for t in tags if str(t).strip()))
            nfr_id = str(action.get("nfr_id") or ((action.get("derived_nfr") or {}).get("id") or "")).strip()
            linked = list(target.get("linked_nfr_ids") or [])
            if nfr_id and nfr_id not in linked:
                linked.append(nfr_id)
            target["linked_nfr_ids"] = sorted(set(str(x).strip() for x in linked if str(x).strip()))
            applied_count += 1
            _inc(per_op_applied, op)

        elif op == "add_nfr_control":
            sid = str(action.get("story_id") or "")
            if not sid or sid not in index:
                rejected_actions.append({"op": op, "reason": f"story_id not found: {sid or '<empty>'}"})
                rejected_count += 1
                _inc(per_op_rejected, op)
                continue
            target = index[sid]
            control = str(
                action.get("control")
                or ((action.get("nfr_control") or {}).get("control") or "")
            ).strip()
            if control:
                controls = list((target.get("links") or {}).get("nfr_controls") or [])
                if control not in controls:
                    controls.append(control)
                links = dict(target.get("links") or {})
                links["nfr_controls"] = controls
                target["links"] = links
            applied_count += 1
            _inc(per_op_applied, op)

        elif op == "dedupe_merge":
            keep_id = str(action.get("keep_id") or ((action.get("story") or {}).get("keep_id") or "")).strip()
            drop_id = str(action.get("drop_id") or ((action.get("story") or {}).get("drop_id") or "")).strip()
            if not keep_id or not drop_id:
                rejected_actions.append({"op": op, "reason": "missing keep_id/drop_id"})
                rejected_count += 1
                _inc(per_op_rejected, op)
                continue
            keep_story = index.get(keep_id)
            drop_story = index.get(drop_id)
            if keep_story is None or drop_story is None:
                rejected_actions.append({"op": op, "reason": f"keep/drop story missing ({keep_id}, {drop_id})"})
                rejected_count += 1
                _inc(per_op_rejected, op)
                continue
            keep_tags = sorted(
                set([str(x).strip() for x in list(keep_story.get("tags") or []) + list(drop_story.get("tags") or []) if str(x).strip()])
            )
            keep_story["tags"] = keep_tags
            result = [s for s in result if str(s.get("id") or "") != drop_id]
            index.pop(drop_id, None)
            applied_count += 1
            _inc(per_op_applied, op)

    action_meta: dict[str, Any] = {
        "unknown_story_ids": unknown_ids,
        "unknown_story_id_count": len(unknown_ids),
        "blocked_updates": blocked_updates,
        "invalid_actions": invalid_actions,
        "invalid_action_count": len(invalid_actions),
        "actions_requested": requested_count,
        "actions_applied": applied_count,
        "actions_rejected": rejected_count,
        "rejected_reasons": rejected_actions[:100],
        "op_counts_requested": per_op_requested,
        "op_counts_applied": per_op_applied,
        "op_counts_rejected": per_op_rejected,
        "rejected_reason_codes": sorted(
            {
                _reason_code(str(item.get("reason") or ""))
                for item in rejected_actions
                if str(item.get("reason") or "").strip()
            }
        ),
        "requested_action_count": requested_count,
        "applied_action_count": applied_count,
        "rejected_action_count": rejected_count,
        "rejected_action_reasons": rejected_actions[:100],
        "per_op_requested": per_op_requested,
        "per_op_applied": per_op_applied,
        "per_op_rejected": per_op_rejected,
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
    _repair_advice = dict((quality_report or {}).get("repair_advice") or {})
    _allowed_roles = sorted({str(r).strip() for r in list(rich_roles or []) if str(r).strip()})
    _allowed_roles_text = ", ".join(_allowed_roles) if _allowed_roles else "(none provided)"

    def _canonicalize_action_personas(raw_actions: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int, int]:
        """Canonicalize persona in add_story/update_story gap actions."""
        _domain = str((domain_pack or {}).get("domain") or "")
        _story_index = {str(s.get("id") or ""): dict(s) for s in list(_stories_d or []) if str(s.get("id") or "")}
        out: list[dict[str, Any]] = []
        mapped_count = 0
        dropped_count = 0

        for action in list(raw_actions or []):
            a = copy.deepcopy(action)
            op = str(a.get("op") or "")
            if op == "add_story" and isinstance(a.get("story"), dict):
                story = dict(a["story"])
                raw_persona = str(story.get("persona") or "").strip()
                refs = [str(x).strip() for x in list(story.get("selected_flow_refs") or []) if str(x).strip()]
                flow_hint = refs[0] if refs else str(story.get("title") or story.get("journey") or "").strip()
                decision = decide_persona_for_flow(
                    flow=flow_hint,
                    allowed_roles=_allowed_roles,
                    domain=_domain,
                    journey=str(story.get("journey") or "").strip(),
                    capability_name=str(story.get("capability_name") or "").strip(),
                )
                if raw_persona:
                    resolved, was_mapped, _reason = resolve_persona_to_canonical(
                        raw_role=raw_persona,
                        allowed_roles=_allowed_roles,
                        domain_id=_domain,
                    )
                    if was_mapped:
                        mapped_count += 1
                    if _allowed_roles and resolved in _allowed_roles:
                        raw_persona = resolved
                if decision.persona:
                    story["persona"] = str(decision.persona)
                    links = dict(story.get("links") or {})
                    if isinstance(links.get("persona_repair"), dict):
                        links.pop("persona_repair", None)
                    story["links"] = links
                else:
                    if _allowed_roles and raw_persona not in _allowed_roles:
                        dropped_count += 1
                        continue
                    story["persona"] = raw_persona
                    links = dict(story.get("links") or {})
                    links["persona_repair"] = persona_repair_payload(decision)
                    story["links"] = links
                a["story"] = story

            if op == "update_story" and isinstance(a.get("fields"), dict):
                fields = dict(a["fields"])
                raw_persona = str(fields.get("persona") or "").strip()
                if raw_persona:
                    sid = str(a.get("story_id") or "")
                    current = dict(_story_index.get(sid) or {})
                    refs = [str(x).strip() for x in list(current.get("selected_flow_refs") or []) if str(x).strip()]
                    flow_hint = refs[0] if refs else str(current.get("title") or current.get("journey") or "").strip()
                    decision = decide_persona_for_flow(
                        flow=flow_hint,
                        allowed_roles=_allowed_roles,
                        domain=_domain,
                        journey=str(current.get("journey") or fields.get("journey") or "").strip(),
                        capability_name=str(current.get("capability_name") or "").strip(),
                    )
                    resolved, was_mapped, _reason = resolve_persona_to_canonical(
                        raw_role=raw_persona,
                        allowed_roles=_allowed_roles,
                        domain_id=_domain,
                    )
                    if was_mapped:
                        mapped_count += 1
                    if decision.persona:
                        fields["persona"] = str(decision.persona)
                    elif _allowed_roles and resolved not in _allowed_roles:
                        fields.pop("persona", None)
                        dropped_count += 1
                    else:
                        # Keep existing story persona when confidence is unresolved.
                        fields.pop("persona", None)
                        dropped_count += 1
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
                "repair_advice": _repair_advice,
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
            _stories_d, mock_actions, max_stories=max_stories, repair_advice=_repair_advice
        )
        mock_patch_meta = dict(mock_output.get("patch") or {})
        mock_patch_meta.setdefault("af_actions_count", len(mock_actions))
        mock_patch_meta["repair_persona_alias"] = int(mock_mapped)
        mock_patch_meta["drop_unresolved_persona"] = int(mock_dropped)
        mock_patch_meta.update(mock_meta)
        mock_patch_meta["summary"] = _build_patch_summary(mock_patch_meta)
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
        "  {\"op\": \"add_acceptance_criterion\", \"story_id\": \"<existing id>\", "
        "\"acceptance_criterion\": \"...\"}\n"
        "    -> Adds one measurable acceptance criterion to an existing story.\n\n"
        "  {\"op\": \"add_derived_nfr\", \"story_id\": \"<existing id>\", \"nfr_id\": \"NFR-...\"}\n"
        "    -> Links or tags an existing story for derived NFR treatment.\n\n"
        "  {\"op\": \"add_nfr_control\", \"story_id\": \"<existing id>\", \"control\": \"...\"}\n"
        "    -> Adds an NFR control note to an existing story.\n\n"
        "  {\"op\": \"dedupe_merge\", \"keep_id\": \"story_keep\", \"drop_id\": \"story_drop\"}\n"
        "    -> Merge duplicate story into keep_id and remove drop_id.\n\n"
        f"Max {int(max_patches)} actions.  Only emit actions for gaps that need fixing.\n"
        f"TARGET: after applying all actions the total story count should reach approximately 20.\n"
        f"Add new stories via 'add_story' actions to fill any remaining gap up to 20.\n\n"
        "## NFR GAP STRATEGY ORDER (MANDATORY)\n"
        "When handling nfr_category gaps, follow this order:\n"
        "1) update existing story\n"
        "2) add measurable acceptance criterion\n"
        "3) add derived NFR linkage\n"
        "4) add NFR control\n"
        "5) add_story only if it passes full quality checks (persona, journey, flow>=3, AC>=3).\n\n"
        "## REPAIR ADVICE PRIORITY (MANDATORY)\n"
        "When repair_advice.gap_fix_plan is present, treat it as the primary plan.\n"
        "For each gap_fix_plan item:\n"
        "  - Use target_story_ids first when provided.\n"
        "  - Follow preferred_ops order.\n"
        "  - For nfr_category + patch_existing_story, do not use add_story unless no target_story_ids are usable.\n"
        "  - Prefer add_tag + add_acceptance_criterion + add_derived_nfr for NFR coverage repairs.\n\n"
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
        "AF advice is advisory only: do not alter or restate deterministic validator scores/coverage/status.\n"
    )
    messages = [
        {"role": "system", "content": instructions},
        {"role": "user", "content": f"brief={stable_json(brief_d)}"},
        {"role": "user", "content": f"gap_report={stable_json(gap_report or {})}"},
        {"role": "user", "content": f"quality_report={stable_json(quality_report or {})}"},
        {"role": "user", "content": f"repair_advice={stable_json(_repair_advice)}"},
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
            _stories_d, actions, max_stories=max_stories, repair_advice=_repair_advice
        )
        patch_meta = dict(result.value.patch or {})
        patch_meta.setdefault("af_actions_count", len(actions))
        patch_meta["repair_persona_alias"] = int(action_persona_mapped)
        patch_meta["drop_unresolved_persona"] = int(action_persona_dropped)
        patch_meta.update(action_meta)
        patch_meta["summary"] = _build_patch_summary(patch_meta)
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
