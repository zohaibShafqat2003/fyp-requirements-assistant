# -*- coding: utf-8 -*-
from __future__ import annotations

import json
import hashlib
import os
import re
import logging
from collections import Counter
from typing import Any

from pydantic import BaseModel, Field

from orchestrator.trace import emit_trace

import af.runtime as af_runtime

from maf.agents.business_analyst import (
    GENERIC_TITLE_PATTERNS,
    GENERIC_VALUE_PATTERNS,
    MIN_SPECIFICITY_SCORE,
    convert_story_to_nfr,
    generate_stories,
    looks_like_nfr_story,
    score_story_specificity,
    separate_nfr_candidates,
)
from maf.utils.nfr_quarantine import looks_like_nfr_story as quarantine_looks_like_nfr_story
from maf.agents.system_analyst import canonicalize_journeys
from maf.agents.normalize_guard import resolve_persona_to_canonical
from maf.agents.journey_resolver import (
    build_ba_journey_catalog,
    resolve_story_journey,
)
from maf.agents.persona_confidence import (
    decide_persona_for_flow,
    persona_repair_payload,
)
from af.agents.ba_domain_config import (
    canonical_ba_domain,
    get_action_api_hints,
    get_critical_flows,
    get_flow_allowed_personas,
    get_flow_forbidden_personas,
    get_flow_journey_override,
    get_flow_persona_rule,
    get_flow_preferred_personas,
    get_flow_rewrite,
    get_journey_persona_map,
    get_must_be_standalone_flows,
    get_normal_priority_flows,
    get_trace_defaults,
)

from .base import AgentResult, BaseAFAgent, af_mock_mode, run_with_schema, stable_json

ABSOLUTE_SAFETY_CAP = 80
logger = logging.getLogger(__name__)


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
    # Sprint 5F â€” flow anchoring (LLM fills these from selected capabilities)
    selected_flow_refs: list[str] = Field(
        default_factory=list,
        description="Flow names from the selected capabilities that this story addresses",
    )
    capability_name: str = Field(
        "",
        description="Capability label this story belongs to (from rich brief capabilities)",
    )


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
        _journey_catalog = build_ba_journey_catalog(_cp, rich_capabilities)
        _journey_catalog_block = "\n".join(
            (
                f"- {row.get('id')}: labels={list(row.get('labels') or [])[:4]}; "
                f"flows={list(row.get('flows') or [])[:4]}"
            )
            for row in _journey_catalog
        )
        _required_flows = _build_required_flow_catalog(
            rich_capabilities,
            _journey_catalog,
            domain=canonical_ba_domain((context_pack or {}).get("domain") or brief.get("domain_hint")),
        )
        _soft_cap = _coerce_positive_int(max_stories if max_stories is not None else brief.get("max_stories"))
        _target_meta = _coverage_target(_required_flows, _core_journeys, soft_cap=_soft_cap)

        # V2: augment personas from rich_roles when available
        _personas: list[str] = list(_cp.get("key_personas") or [])
        if rich_roles:
            _personas = sorted(set(_personas + rich_roles))
        _persona_count = len(_personas)
        _required_flow_count = len(list(_required_flows or []))
        _stories_per_flow = _ba_stories_per_flow()
        _flow_target = _story_target_from_flows(
            required_flow_count=_required_flow_count,
            persona_count=_persona_count,
            max_stories=_soft_cap,
            stories_per_flow=_stories_per_flow,
        )
        _target_meta["target_min"] = max(int(_target_meta.get("target_min") or 0), int(_flow_target["target_min"]))
        _target_meta["target_recommended"] = max(
            int(_target_meta.get("target_recommended") or 0),
            int(_flow_target["target_recommended"]),
        )
        _target_meta["target_final_generation_limit"] = max(
            int(_target_meta.get("target_final_generation_limit") or 0),
            int(_flow_target["target_final_generation_limit"]),
        )

        # V2: build capability context block â€” structured as explicit coverage requirements
        _cap_block = ""
        if _required_flows:
            lines = [
                "Required flow coverage:",
                f"- Required flow count: {len(_required_flows)}",
                f"- Stories per flow target: {_stories_per_flow}",
                f"- Minimum expected stories from flows: {len(_required_flows) * _stories_per_flow}",
                "- Generate standalone stories per flow, not only per capability.",
                "- In rich flow mode, each story MUST set selected_flow_refs to exactly one flow (one element).",
                "- Do not merge multiple required flows into one story; generate separate stories per flow.",
                "- Do not attach a flow to a persona unless that persona is suitable for the flow.",
                f"- If required flow count is {len(_required_flows)} and stories_per_flow is {_stories_per_flow}, return at least {len(_required_flows) * _stories_per_flow} stories.",
            ]
            for idx, req in enumerate(_required_flows, start=1):
                flow = str(req.get("flow") or "").strip()
                capability = str(req.get("capability_name") or "Core Capability").strip()
                journey = str(req.get("journey") or "").strip()
                preferred_persona = _preferred_persona_for_flow(
                    flow_refs=[flow],
                    allowed_personas=_personas,
                    journey=journey,
                    domain=canonical_ba_domain((context_pack or {}).get("domain") or brief.get("domain_hint")),
                )
                preferred = [preferred_persona] if preferred_persona and preferred_persona != "User" else []
                lines.append(f"[FLOW {idx}] {flow}")
                lines.append(f"    capability_name: {capability}")
                lines.append(f"    journey: {journey}")
                lines.append(f"    preferred_personas: {preferred}")
                lines.append("    requirement: generate standalone story for this flow")
            _cap_block = "\n" + "\n".join(lines)
        elif rich_capabilities:
            lines = ["Required capability coverage (fallback mode):"]
            for idx, cap in enumerate(rich_capabilities, start=1):
                name = cap.get("label") or cap.get("name") or cap.get("module_id") or f"Capability {idx}"
                flows = list(cap.get("selected_flows") or []) + list(cap.get("custom_flows") or [])
                entities = list(cap.get("entities") or [])
                lines.append(f"[{idx}] {name}")
                if flows:
                    lines.append(f"    flows: {', '.join(flows[:5])}")
                if entities:
                    lines.append(f"    entities: {', '.join(entities[:5])}")
                lines.append(f"    → Set selected_flow_refs to 1-3 of these flows; set capability_name to \"{name}\"")
            _cap_block = "\n" + "\n".join(lines)

        _objective_block = f"\nPrimary Objective: {primary_objective}" if primary_objective else ""
        _canon_domain = canonical_ba_domain((context_pack or {}).get("domain") or brief.get("domain_hint"))
        _hospital_specialist_contract = ""
        if _canon_domain == "hospital":
            _hospital_specialist_contract = (
                "  - If a specialized persona is allowed, map it to the most relevant selected flow:\n"
                "    Radiologist -> imaging/radiology flows.\n"
                "    Welfare Officer -> insurance, Zakat, welfare, bill clearance flows.\n"
                "    Surgical Lead -> surgical approval, Code Red, clinical handoff flows.\n"
                "    Surgical Coordinator -> OT scheduling, pre-op checklist, ward transfer flows.\n"
                "    Auditor -> audit log review and compliance evidence flows.\n"
                "    Data Protection Officer -> PII, RBAC, MFA, access anomaly flows.\n"
            )

        return [
            {
                "role": "system",
                "content": (
                    "You are a Business Analyst. Produce user stories as strict JSON list.\n"
                    + "COVERAGE CONTRACT:\n"
                    + (
                        "  - Generate flow-driven stories; minimum story count = required_flow_count × stories_per_flow when flows are listed.\n"
                        if _required_flow_count
                        else "  - Generate coverage-driven stories when no enumerated flows are available.\n"
                    )
                    + "  - Ensure every required flow is covered; critical flows must be standalone.\n"
                    + f"  - Keep story count under safety limit: {_target_meta['target_final_generation_limit']}.\n"
                    + (
                        "  - Use the journey assigned to each required flow; do not force distribution across default domain journeys.\n"
                        if _required_flow_count
                        else f"  - Spread across ALL {max(len(_core_journeys), 6)} journeys (max 3 per journey).\n"
                    )
                    + "  - Use ONLY the canonical journey IDs listed below for the journey field.\n"
                    + "  - DO NOT create new journey names or '<capability>_management' labels.\n"
                    + "  - Put capability/module labels in capability_name, never in journey.\n"
                    + "  - NEVER anchor to domain_pack.journey alone ('labs' etc.).\n"
                    + "  - Every story must have non-empty 'journey' and 'persona' fields.\n"
                    + "  - When roles are provided, use them as the primary persona source.\n"
                    + f"  - Required flow count: {_required_flow_count}; stories per flow target: {_stories_per_flow}.\n"
                    + "  - In rich flow mode, each story MUST have exactly one selected_flow_ref (list of length 1).\n"
                    + "PERSONA COVERAGE CONTRACT:\n"
                    + "  - The allowed personas list is authoritative.\n"
                    + "  - Use ONLY personas from the allowed personas list.\n"
                    + "  - Do not invent aliases such as Staff, Clerk, User, Officer, or Admin.\n"
                    + "  - Do not use domain default personas unless they appear exactly in the allowed personas list.\n"
                    + "  - In detailed/full output, every allowed persona must appear in at least one story "
                    + "when story budget is equal to or greater than persona count.\n"
                    + f"{_hospital_specialist_contract}"
                    + "  - When capabilities are provided, ensure each major capability has coverage.\n"
                    + "ANTI-GENERIC RULES (Sprint 5F):\n"
                    + "  - Every story title must use a concrete operational verb "
                    + "(schedule, escalate, authorize, reconcile, invoice, reimburse, enrol, "
                    + "allocate, transfer, process, verify, validate, submit, review, approve, flag).\n"
                    + "  - Avoid generic title openers: 'Manage ', 'View ', 'Access ', 'Handle '.\n"
                    + "  - business_value must describe a concrete measurable operational outcome, "
                    + "not a filler phrase like 'operations stay reliable' or 'things work'.\n"
                    + "  - If capabilities are provided, set 'selected_flow_refs' to exactly one flow name from "
                    + "the capability that this story addresses (rich flow mode), and set 'capability_name' "
                    + "to the capability label.\n"
                    + "  - Every story must have entities (>= 2 domain entities) and rich trace_hints "
                    + "(api_hints, entity_hints, screen_hints all non-empty)."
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
                    "Canonical journey catalog (journey must be one of these ids):\n"
                    f"{_journey_catalog_block}\n"
                    f"Allowed personas EXACTLY ({len(_personas)}): {_personas}\n"
                    "Persona coverage required: yes\n"
                    "Every allowed persona must appear in at least one story if story budget allows.\n"
                    "Missing persona coverage is unacceptable in detailed/full mode.\n"
                    f"Coverage target (recommended): {_target_meta['target_recommended']}\n"
                    f"Coverage target (minimum): {_target_meta['target_min']}\n"
                    f"Soft cap (brief max_stories): {_target_meta['target_soft_cap']}\n"
                    f"Generation safety limit: {_target_meta['target_final_generation_limit']}\n"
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
            rag_hits=rag_hits,
        )
        # Return JSON list directly (maf/runner.py checks isinstance(af_out.output, list)).
        return json.dumps(out, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _roles_from_agent_kit(agent_kit: dict[str, Any] | None) -> list[str]:
    roles: list[str] = []
    for agent in list((agent_kit or {}).get("agents") or []):
        role = str((agent or {}).get("role") or "").strip()
        if role:
            roles.append(role)

    out: list[str] = []
    seen: set[str] = set()
    for role in roles:
        key = role.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(role)
    return out


def _journey_allowed_personas_for_af(
    journey: str,
    allowed_personas: list[str],
    *,
    domain: str | None = None,
) -> list[str]:
    if not allowed_personas:
        return []

    by_lower = {p.lower(): p for p in allowed_personas}
    journey_persona_map = get_journey_persona_map(canonical_ba_domain(domain))
    projected: list[str] = []
    for persona in journey_persona_map.get(journey, []):
        canonical = by_lower.get(str(persona).strip().lower())
        if canonical and canonical not in projected:
            projected.append(canonical)

    return projected


def _mark_persona_repair_needed(story: dict[str, Any], *, reason: str, confidence: float, candidates: list[str]) -> dict[str, Any]:
    out = dict(story or {})
    links = dict(out.get("links") or {})
    links["persona_repair"] = {
        "needed": True,
        "reason": str(reason or "no_confident_role_match"),
        "confidence": float(confidence or 0.0),
        "candidates": list(candidates or []),
    }
    out["links"] = links
    return out


def _clear_persona_repair(story: dict[str, Any]) -> dict[str, Any]:
    out = dict(story or {})
    links = dict(out.get("links") or {})
    if isinstance(links.get("persona_repair"), dict):
        links.pop("persona_repair", None)
        out["links"] = links
    return out


_VAGUE_OBJECTIVE_PHRASES = {
    "improve efficiency",
    "help users",
    "support operations",
    "work as expected",
    "perform tasks",
}

_AC_MEASURABLE_KEYWORDS = {
    "validated",
    "blocked",
    "rejected",
    "timestamp",
    "audit log",
    "role",
    "rbac",
    "status",
    "error",
    "within",
    "p95",
    "p99",
    "seconds",
    "403",
    "encrypted",
    "hash",
}

_NFR_TOPIC_KEYWORDS = {
    "system availability",
    "availability monitoring",
    "high availability",
    "backup and recovery",
    "data backup",
    "disaster recovery",
    "performance monitoring",
    "scalability",
    "uptime",
}

_MIN_TRACE_API_HINTS = 2
_MIN_TRACE_ENTITY_HINTS = 2
_MIN_TRACE_SCREEN_HINTS = 1
_TARGET_TRACE_API_HINTS = 3
_TARGET_TRACE_ENTITY_HINTS = 3
_TARGET_TRACE_SCREEN_HINTS = 2


def _word_count(text: str) -> int:
    return len([t for t in str(text or "").strip().split() if t])


def _has_measurable_signal(text: str) -> bool:
    low = str(text or "").strip().lower()
    return any(k in low for k in _AC_MEASURABLE_KEYWORDS)


def _is_weak_title(title: str, allowed_personas: list[str]) -> bool:
    clean = str(title or "").strip()
    if _word_count(clean) < 3:
        return True
    if not allowed_personas:
        return False
    starts_with_persona = any(clean.lower().startswith(f"{p.lower()} ") for p in allowed_personas)
    return not starts_with_persona


def _is_weak_objective(objective: str) -> bool:
    low = str(objective or "").strip().lower()
    if _word_count(low) < 8:
        return True
    return any(phrase in low for phrase in _VAGUE_OBJECTIVE_PHRASES)


def _is_nfr_topic(title: str, story_text: str) -> bool:
    low_title = str(title or "").strip().lower()
    low_story = str(story_text or "").strip().lower()
    merged = f"{low_title} {low_story}".strip()
    if any(k in merged for k in _NFR_TOPIC_KEYWORDS):
        return True
    broad = ("availability", "performance", "scalability", "uptime")
    infra = ("system", "infrastructure", "server", "database", "backup", "recovery")
    return any(b in merged for b in broad) and any(i in merged for i in infra)


def _quality_signals(stories: list[dict[str, Any]], allowed_personas: list[str]) -> dict[str, int]:
    weak_title = 0
    weak_story = 0
    weak_objective = 0
    weak_flow = 0
    weak_ac = 0
    nfr_leak = 0

    for story in stories:
        title = str(story.get("title") or "")
        text = str(story.get("story") or "")
        objective = str(story.get("objective") or "")
        flow = list(story.get("flow") or [])
        ac_list = list(story.get("ac") or [])

        if _is_weak_title(title, allowed_personas):
            weak_title += 1

        low_story = text.strip().lower()
        if (not low_story.startswith("as a ")) or ("i want to" not in low_story) or ("so that" not in low_story):
            weak_story += 1

        if _is_nfr_topic(title, text):
            nfr_leak += 1

        if _is_weak_objective(objective):
            weak_objective += 1

        if len(flow) < 3 or any(_word_count(step) < 3 for step in flow):
            weak_flow += 1

        if not ac_list:
            weak_ac += 1
        else:
            for line in ac_list:
                if _word_count(line) < 8 or not _has_measurable_signal(str(line or "")):
                    weak_ac += 1
                    break

    return {
        "weak_title": weak_title,
        "weak_story": weak_story,
        "weak_objective": weak_objective,
        "weak_flow": weak_flow,
        "weak_ac": weak_ac,
        "nfr_leak": nfr_leak,
    }


def _quality_assessment(signals: dict[str, int]) -> tuple[bool, list[str], int, float]:
    critical_failures: list[str] = []
    if int(signals.get("nfr_leak", 0)) > 0:
        critical_failures.append("nfr_leak")

    soft_penalty = sum(
        int(v or 0)
        for k, v in dict(signals or {}).items()
        if str(k) not in {"nfr_leak"}
    )
    critical_bad = bool(critical_failures)
    score = max(0.0, 1.0 - (0.12 * float(soft_penalty)) - (0.3 if critical_bad else 0.0))
    return critical_bad, critical_failures, soft_penalty, round(score, 4)


def _normalize_key(value: str) -> str:
    return " ".join(str(value or "").strip().lower().split())


def _stable_hex(*parts: str, length: int = 8) -> str:
    payload = "|".join(_normalize_key(str(p or "")) for p in parts)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[: max(4, int(length or 8))]


def _stable_story_id(*parts: str) -> str:
    return f"story_{_stable_hex(*parts, length=8)}"


def _normalize_journey_key(value: str) -> str:
    return _normalize_key(str(value or "").replace("-", "_"))


def _normalize_persona_key(value: str) -> str:
    return _normalize_key(value)


def _hit_evidence_id(hit: dict[str, Any]) -> str:
    return str(hit.get("evidence_id") or hit.get("id") or "").strip()


def _hit_score(hit: dict[str, Any]) -> float:
    try:
        return float(hit.get("score") or 0.0)
    except Exception:
        return 0.0


def _hit_text(hit: dict[str, Any]) -> str:
    parts = [
        str(hit.get("title") or ""),
        str(hit.get("snippet") or ""),
        str(hit.get("journey") or ""),
        str(hit.get("persona") or ""),
    ]
    return " ".join(p for p in parts if p).strip().lower()


def _token_set(text: str) -> set[str]:
    return {t for t in _normalize_key(text).split(" ") if len(t) >= 3}


def _dedupe_hits(hits: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for hit in list(hits or []):
        evidence_id = _hit_evidence_id(hit)
        if not evidence_id or evidence_id in seen:
            continue
        seen.add(evidence_id)
        out.append(hit)
    return out


def _rank_hits_for_story(
    hits: list[dict[str, Any]],
    *,
    journey: str,
    persona: str,
    title: str,
    text: str,
) -> list[dict[str, Any]]:
    j_key = _normalize_journey_key(journey)
    p_key = _normalize_persona_key(persona)
    story_tokens = _token_set(f"{title} {text} {journey} {persona}")

    def _score(hit: dict[str, Any]) -> tuple[float, str]:
        h_j = _normalize_journey_key(str(hit.get("journey") or ""))
        h_p = _normalize_persona_key(str(hit.get("persona") or ""))
        h_text = _hit_text(hit)
        overlap = len(story_tokens & _token_set(h_text))
        score = _hit_score(hit)
        if h_j and h_j == j_key:
            score += 2.0
        if h_p and h_p == p_key:
            score += 1.5
        score += min(1.0, 0.1 * float(overlap))
        return score, _hit_evidence_id(hit)

    ranked = sorted(
        _dedupe_hits(hits),
        key=lambda h: (-_score(h)[0], _score(h)[1]),
    )
    return ranked


def _select_story_rag_hits_for_af(
    rag_hits: list[dict[str, Any]],
    *,
    journey: str,
    persona: str,
    title: str,
    text: str,
    k: int = 3,
) -> list[dict[str, Any]]:
    j_key = _normalize_journey_key(journey)
    p_key = _normalize_persona_key(persona)

    same_journey = [
        h for h in list(rag_hits or [])
        if _normalize_journey_key(str(h.get("journey") or "")) == j_key
    ]
    same_persona = [
        h for h in list(rag_hits or [])
        if _normalize_persona_key(str(h.get("persona") or "")) == p_key
    ]
    pool = _dedupe_hits(same_journey + same_persona + list(rag_hits or []))
    ranked = _rank_hits_for_story(
        pool,
        journey=journey,
        persona=persona,
        title=title,
        text=text,
    )
    return ranked[: max(1, int(k or 3))]


def _journey_label(journey: str) -> str:
    return str(journey or "").replace("_", " ").replace("-", " ").title().strip() or "Workflow"


def _extract_actions(text: str) -> list[str]:
    low = str(text or "").strip().lower()
    actions: list[str] = []

    def _add(name: str) -> None:
        if name not in actions:
            actions.append(name)

    if "schedule" in low or "book" in low or "create" in low:
        _add("create")
    if "reschedule" in low:
        _add("reschedule")
    if "cancel" in low:
        _add("cancel")
    if "review" in low or "view" in low or "inspect" in low:
        _add("review")
    if "approve" in low or "verify" in low or "validate" in low:
        _add("approve")
    if "record" in low or "capture" in low or "update" in low or "edit" in low:
        _add("update")
    if "process" in low:
        _add("process")
    if "generate" in low:
        _add("generate")
    if "monitor" in low:
        _add("monitor")
    if "acknowledge" in low:
        _add("acknowledge")
    if "report" in low or "release" in low:
        _add("report")
    if "register" in low or "admission" in low or "admit" in low:
        _add("register")
    if "discharge" in low:
        _add("discharge")
    if "renew" in low:
        _add("renew")
    if "dispens" in low:
        _add("dispense")
    if "access" in low:
        _add("access")
    return actions


def _action_api_hints_for_journey(
    journey: str,
    actions: list[str],
    *,
    domain: str | None = None,
) -> list[str]:
    j = str(journey or "").strip()
    canon_domain = canonical_ba_domain(domain)
    out: list[str] = []
    for action in list(actions or []):
        out = _merge_unique_items(out, get_action_api_hints(canon_domain, j, action))
    if out:
        return out

    # Generic action-based fallback for domains without explicit mappings.
    slug = j.replace("_", "-")
    for action in list(actions or []):
        a = str(action or "").strip().lower()
        if a == "create":
            out = _merge_unique_items(out, [f"/{slug}/create"])
        elif a in {"update", "process", "approve"}:
            out = _merge_unique_items(out, [f"/{slug}/{{id}}/{a}"])
        elif a in {"review", "access"}:
            out = _merge_unique_items(out, [f"/{slug}/{{id}}"])
        elif a in {"cancel", "reschedule", "renew", "discharge"}:
            out = _merge_unique_items(out, [f"/{slug}/{{id}}/{a}"])
    return out


def _trace_defaults_for_journey(
    journey: str,
    *,
    domain: str | None = None,
) -> dict[str, list[str]]:
    j = str(journey or "").strip()
    label = _journey_label(j)
    entity = label.replace(" ", "")
    configured = get_trace_defaults(canonical_ba_domain(domain), j)
    if configured:
        return configured
    return {
        "api_hints": [
            f"/{j.replace('_', '-')}/list" if j else "/workflow/list",
            f"/{j.replace('_', '-')}/{{id}}" if j else "/workflow/{id}",
        ],
        "screen_hints": [f"{label} Screen", f"{label} Dashboard"],
        "entity_hints": [entity, "AuditLog", "User"],
    }


def _merge_unique_items(base: list[str] | None, extra: list[str] | None) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for item in list(base or []) + list(extra or []):
        value = str(item or "").strip()
        if not value:
            continue
        low = value.lower()
        if low in seen:
            continue
        seen.add(low)
        out.append(value)
    return out


def _merge_trace_hints(
    af_hints: dict[str, Any] | None,
    default_hints: dict[str, list[str]],
    *,
    action_api_hints: list[str] | None = None,
    compliance_journey: bool = False,
) -> dict[str, list[str]]:
    af = dict(af_hints or {})
    api_hints = _merge_unique_items(list(af.get("api_hints") or []), list(default_hints.get("api_hints") or []))
    api_hints = _merge_unique_items(api_hints, list(action_api_hints or []))

    screen_hints = _merge_unique_items(list(af.get("screen_hints") or []), list(default_hints.get("screen_hints") or []))
    entity_hints = _merge_unique_items(list(af.get("entity_hints") or []), list(default_hints.get("entity_hints") or []))

    if compliance_journey:
        api_hints = _merge_unique_items(api_hints, ["/audit/logs", "/audit/logs/verify"])
        entity_hints = _merge_unique_items(entity_hints, ["AuditLog"])
        screen_hints = _merge_unique_items(screen_hints, ["Audit Log Dashboard"])

    return {
        "api_hints": api_hints,
        "screen_hints": screen_hints,
        "entity_hints": entity_hints,
    }


def _trace_boost_hints_for_journey(journey: str) -> dict[str, list[str]]:
    j = str(journey or "").strip()
    boost: dict[str, dict[str, list[str]]] = {
        "appointment_management": {
            "api_hints": ["/appointments/{id}", "/appointments/search"],
            "screen_hints": ["Appointment Timeline Screen"],
            "entity_hints": ["VisitReason", "QueueToken"],
        },
        "audit_and_compliance": {
            "api_hints": ["/audit/logs/query", "/audit/logs/{id}"],
            "screen_hints": ["Audit Investigation Workbench"],
            "entity_hints": ["AuditEvent", "ComplianceRule"],
        },
        "clinical_recording": {
            "api_hints": ["/clinical-records/{id}", "/encounters/{id}/history"],
            "screen_hints": ["Clinical History Timeline"],
            "entity_hints": ["Diagnosis", "TreatmentPlan"],
        },
        "lab_management": {
            "api_hints": ["/labs/orders/{id}", "/labs/results/{id}"],
            "screen_hints": ["Critical Results Queue"],
            "entity_hints": ["LabInstrument", "ReferenceRange"],
        },
        "patient_monitoring": {
            "api_hints": ["/monitoring/alerts/{id}", "/monitoring/vitals/{patientId}/trend"],
            "screen_hints": ["Vitals Trend Screen"],
            "entity_hints": ["TrendPoint", "EscalationEvent"],
        },
        "patient_onboarding": {
            "api_hints": ["/patients/{id}/contacts", "/patients/{id}/care-location"],
            "screen_hints": ["Bed Allocation Board"],
            "entity_hints": ["EmergencyContact", "CareLocation"],
        },
        "prescription_management": {
            "api_hints": ["/prescriptions/{id}", "/medications/interactions/check"],
            "screen_hints": ["Medication Safety Review Screen"],
            "entity_hints": ["Contraindication", "DrugInteraction"],
        },
        "record_management": {
            "api_hints": ["/medical-records/{id}/sections", "/medical-records/{id}/audit-trail"],
            "screen_hints": ["Record Audit Trail Screen"],
            "entity_hints": ["RecordSection", "ChangeLog"],
        },
        "reporting_analytics": {
            "api_hints": ["/reports/templates", "/reports/{id}/download"],
            "screen_hints": ["KPI Drilldown Screen"],
            "entity_hints": ["ReportTemplate", "KPITrend"],
        },
        "transaction_processing": {
            "api_hints": ["/billing/receipts/{id}", "/billing/dues/{accountId}"],
            "screen_hints": ["Settlement Reconciliation Screen"],
            "entity_hints": ["Settlement", "Receipt"],
        },
    }
    label = _journey_label(j)
    fallback = {
        "api_hints": [
            f"/{j.replace('_', '-')}/search" if j else "/workflow/search",
            f"/{j.replace('_', '-')}/{{id}}/audit" if j else "/workflow/{id}/audit",
        ],
        "screen_hints": [f"{label} Detail Screen"],
        "entity_hints": [f"{label.replace(' ', '')}Audit"],
    }
    return boost.get(j, fallback)


def _enforce_trace_depth(
    *,
    journey: str,
    api_hints: list[str],
    entity_hints: list[str],
    screen_hints: list[str],
    domain: str | None = None,
) -> tuple[list[str], list[str], list[str]]:
    defaults = _trace_defaults_for_journey(journey, domain=domain)
    boosts = _trace_boost_hints_for_journey(journey)

    apis = _merge_unique_items(api_hints, defaults.get("api_hints"))
    entities = _merge_unique_items(entity_hints, defaults.get("entity_hints"))
    screens = _merge_unique_items(screen_hints, defaults.get("screen_hints"))

    if len(apis) < _TARGET_TRACE_API_HINTS:
        apis = _merge_unique_items(apis, boosts.get("api_hints"))
    if len(entities) < _TARGET_TRACE_ENTITY_HINTS:
        entities = _merge_unique_items(entities, boosts.get("entity_hints"))
    if len(screens) < _TARGET_TRACE_SCREEN_HINTS:
        screens = _merge_unique_items(screens, boosts.get("screen_hints"))

    if len(apis) < _MIN_TRACE_API_HINTS:
        apis = _merge_unique_items(apis, defaults.get("api_hints"))
    if len(entities) < _MIN_TRACE_ENTITY_HINTS:
        entities = _merge_unique_items(entities, defaults.get("entity_hints"))
    if len(screens) < _MIN_TRACE_SCREEN_HINTS:
        screens = _merge_unique_items(screens, defaults.get("screen_hints"))

    return apis, entities, screens


def _ensure_story_trace_hints(
    story: dict[str, Any],
    *,
    domain: str | None = None,
) -> dict[str, Any]:
    out = dict(story or {})
    journey = str(out.get("journey") or "").strip()
    defaults = _trace_defaults_for_journey(journey, domain=domain)
    hints = dict(out.get("trace_hints") or {})
    linked_nfr_ids = [str(x).strip() for x in list(out.get("linked_nfr_ids") or []) if str(x).strip()]
    story_text = " ".join(
        [
            str(out.get("title") or ""),
            str(out.get("story") or ""),
            str(out.get("primary_action") or ""),
            " ".join(str(x) for x in list(out.get("flow") or [])),
        ]
    )
    actions = _extract_actions(story_text)
    action_api_hints = _action_api_hints_for_journey(journey, actions, domain=domain)
    compliance_journey = journey in {"audit_and_compliance", "transaction_processing"}
    merged = _merge_trace_hints(
        hints,
        defaults,
        action_api_hints=action_api_hints,
        compliance_journey=compliance_journey,
    )

    api_hints = list(merged.get("api_hints") or [])
    screen_hints = list(merged.get("screen_hints") or [])
    entity_hints = list(merged.get("entity_hints") or [])
    api_hints, entity_hints, screen_hints = _enforce_trace_depth(
        journey=journey,
        api_hints=api_hints,
        entity_hints=entity_hints,
        screen_hints=screen_hints,
        domain=domain,
    )
    nfr_hint_ids = _merge_unique_items(list(hints.get("nfr_hint_ids") or []), linked_nfr_ids)
    entities = _merge_unique_items(list(out.get("entities") or []), entity_hints)

    out["entities"] = entities
    out["trace_hints"] = {
        "api_hints": api_hints,
        "screen_hints": screen_hints,
        "entity_hints": entity_hints,
        "nfr_hint_ids": nfr_hint_ids,
    }
    return out


def _attach_story_evidence(
    story: dict[str, Any],
    rag_hits: list[dict[str, Any]],
    *,
    k: int = 3,
) -> dict[str, Any]:
    out = dict(story or {})
    selected_hits = _select_story_rag_hits_for_af(
        rag_hits,
        journey=str(out.get("journey") or ""),
        persona=str(out.get("persona") or ""),
        title=str(out.get("title") or ""),
        text=str(out.get("story") or ""),
        k=k,
    )
    evidence_ids = [_hit_evidence_id(h) for h in selected_hits if _hit_evidence_id(h)]
    out["evidence_ids"] = evidence_ids[:3]
    links = dict(out.get("links") or {})
    links["rag_hit_ids"] = evidence_ids[:3]
    out["links"] = links
    out["grounding_status"] = "supported" if evidence_ids else "unverified"
    return out


def _evidence_block(rag_hits: list[dict[str, Any]], *, limit: int = 10) -> str:
    rows: list[str] = []
    for idx, hit in enumerate(sorted(list(rag_hits or []), key=lambda h: (-_hit_score(h), _hit_evidence_id(h)))[:limit], start=1):
        hid = _hit_evidence_id(hit)
        if not hid:
            continue
        title = str(hit.get("title") or "").strip()
        persona = str(hit.get("persona") or "").strip()
        journey = str(hit.get("journey") or "").strip()
        snippet = str(hit.get("snippet") or "").strip().replace("\n", " ")
        if len(snippet) > 220:
            snippet = snippet[:217].rstrip() + "..."
        rows.append(
            f"{idx}. [{hid}] {title}\n"
            f"   persona={persona or '-'}\n"
            f"   journey={journey or '-'}\n"
            f"   snippet={snippet or '-'}"
        )
    if not rows:
        return "Retrieved evidence to ground your stories:\n- none"
    return "Retrieved evidence to ground your stories:\n" + "\n\n".join(rows)


def _repair_story_shape_for_journey(
    story: dict[str, Any],
    *,
    journey: str,
    persona: str,
    domain: str | None = None,
) -> dict[str, Any]:
    out = dict(story or {})
    label = _journey_label(journey)
    actor = str(persona or out.get("persona") or "User").strip() or "User"
    flow_refs = [str(x).strip() for x in list(out.get("selected_flow_refs") or []) if str(x).strip()]
    primary_flow = flow_refs[0] if flow_refs else str(out.get("primary_action") or "").replace("_", " ").strip()
    realized = _realize_flow_phrase(primary_flow or label, actor, journey, domain=domain)
    primary_action = str(realized.get("action_phrase") or f"manage {label.lower()}").strip()
    business_object = str(realized.get("business_object") or label).strip()
    business_value = str(realized.get("business_value") or f"{label.lower()} operations remain reliable and auditable").strip()

    out["journey"] = journey
    out["persona"] = actor
    out["primary_action"] = primary_action.split(" ", 1)[0].strip().lower() or "manage"
    out["business_value"] = str(out.get("business_value") or "").strip() or business_value

    title = str(out.get("title") or "").strip()
    title_low = title.lower()
    raw_flow_low = str(primary_flow or "").lower()
    if (
        not title
        or any(title_low.startswith(p) for p in GENERIC_TITLE_PATTERNS)
        or (raw_flow_low and raw_flow_low in title_low)
    ):
        out["title"] = f"{actor} {business_object}".strip()
    elif not title_low.startswith(f"{actor.lower()} "):
        out["title"] = f"{actor} {title}".strip()

    story_text = str(out.get("story") or "").strip()
    low_story = story_text.lower()
    raw_flow_norm = _normalize_primary_flow(str(primary_flow or ""))
    should_rewrite_story = not (low_story.startswith("as a ") and " i want to " in low_story and " so that " in low_story)
    if raw_flow_norm and raw_flow_norm in _normalize_key(low_story):
        should_rewrite_story = True
    if "i want to manage" in low_story:
        should_rewrite_story = True
    if should_rewrite_story:
        out["story"] = (
            f"As a {actor}, I want to {primary_action}, "
            f"so that {out['business_value']}."
        )

    flow = [str(x).strip() for x in list(out.get("flow") or []) if str(x).strip()]
    if len(flow) < 3:
        seed_flow = primary_flow or f"{label.lower()} workflow"
        flow = [
            f"Open {label} workspace for {seed_flow}.",
            f"Perform {seed_flow} with required validations.",
            "Submit outcome and verify audit log capture.",
        ]
    out["flow"] = flow[:3]

    ac_list = [str(x).strip() for x in list(out.get("ac") or []) if str(x).strip()]
    _fallback_ac_1 = f"{actor} action for {primary_action} is validated before completion with clear error feedback."
    _fallback_ac_2 = "Role-based access is enforced and unauthorized attempts return a 403 response."
    _fallback_ac_3 = "Action writes actor ID, UTC timestamp, and correlation ID to audit log."
    if len(ac_list) < 1:
        ac_list = [_fallback_ac_1, _fallback_ac_2, _fallback_ac_3]
    elif len(ac_list) < 3:
        _supplements = [_fallback_ac_2, _fallback_ac_3]
        ac_list = ac_list + _supplements[: max(0, 3 - len(ac_list))]
    out["ac"] = ac_list[:3]

    objective = str(out.get("objective") or "").strip()
    objective_low = objective.lower()
    if not objective or any(p in objective_low for p in _VAGUE_OBJECTIVE_PHRASES):
        out["objective"] = (
            f"Enable {actor} to {primary_action} in {label.lower()} workflows with traceable controls."
        )

    if not flow_refs and primary_flow:
        out["selected_flow_refs"] = [primary_flow]

    out["tags"] = [str(x).strip() for x in list(out.get("tags") or []) if str(x).strip()][:3]
    if not out["tags"]:
        out["tags"] = [journey.split("_")[0], "security", "usability"]
    return out


def _complete_missing_journeys_with_templates(
    *,
    af_stories: list[dict[str, Any]],
    missing_journeys: list[str],
    context_pack: dict[str, Any] | None,
    agent_kit: dict[str, Any] | None,
    rag_hits: list[dict[str, Any]],
    rag_hit_ids: list[str],
    allowed_personas: list[str],
    domain: str | None = None,
) -> list[dict[str, Any]]:
    if not missing_journeys:
        return list(af_stories or [])

    repaired = list(af_stories or [])
    native_templates = generate_stories(
        context_pack=context_pack,
        agent_kit=agent_kit,
        rag_hit_ids=list(rag_hit_ids or []),
        rag_hits=list(rag_hits or []),
    )
    by_journey: dict[str, dict[str, Any]] = {}
    for template in list(native_templates or []):
        journey = str(template.get("journey") or "").strip()
        if journey and journey not in by_journey:
            by_journey[journey] = dict(template)

    for idx, journey in enumerate(list(missing_journeys or [])):
        allowed_for_journey = _journey_allowed_personas_for_af(
            journey,
            allowed_personas,
            domain=domain,
        ) if allowed_personas else []
        template = dict(by_journey.get(journey) or {})
        refs = [str(x).strip() for x in list(template.get("selected_flow_refs") or []) if str(x).strip()]
        flow_hint = refs[0] if refs else str(template.get("title") or journey).strip()
        flow_rule = get_flow_persona_rule(str(domain or ""), flow_hint)
        decision = decide_persona_for_flow(
            flow=flow_hint,
            allowed_roles=allowed_personas,
            domain=domain,
            journey=journey,
            flow_policy_owner=str((flow_rule or {}).get("preferred") or "").strip(),
            journey_personas=allowed_for_journey,
        )
        chosen_persona = str(decision.persona or "").strip()
        if not chosen_persona:
            if not allowed_personas:
                continue
            chosen_persona = str(template.get("persona") or "").strip()
            if chosen_persona and chosen_persona not in allowed_personas:
                chosen_persona = ""
        repaired_story = _repair_story_shape_for_journey(
            template,
            journey=journey,
            persona=chosen_persona or "Unassigned Role",
            domain=domain,
        )
        if chosen_persona:
            repaired_story["persona"] = chosen_persona
            repaired_story = _clear_persona_repair(repaired_story)
        else:
            repaired_story["persona"] = ""
            repaired_story = _mark_persona_repair_needed(
                repaired_story,
                reason=decision.reason,
                confidence=decision.confidence,
                candidates=list(decision.candidates or allowed_for_journey or allowed_personas),
            )
        repaired.append(repaired_story)
    return repaired


def _resolution_debug_payload(result: Any) -> dict[str, Any]:
    return {
        "raw": getattr(result, "raw_journey", ""),
        "chosen": getattr(result, "resolved_journey", None) if not getattr(result, "error", None) else None,
        "raw_journey": getattr(result, "raw_journey", ""),
        "resolved_journey": getattr(result, "resolved_journey", None),
        "confidence": getattr(result, "confidence", 0.0),
        "reason": getattr(result, "reason", ""),
        "repaired": bool(getattr(result, "repaired", False)),
        "error": getattr(result, "error", None),
        "candidates": list(getattr(result, "candidates", None) or []),
    }


def _choose_replacement_journey(
    core_journeys: list[str],
    counts: dict[str, int],
) -> str:
    if not core_journeys:
        return ""
    for journey in core_journeys:
        if counts.get(journey, 0) <= 0:
            return journey
    return sorted(core_journeys, key=lambda j: (counts.get(j, 0), core_journeys.index(j)))[0]


def _finalize_af_journey_contract(
    *,
    stories: list[dict[str, Any]],
    core_journeys: list[str],
    journey_catalog: list[dict[str, Any]],
    allowed_personas: list[str],
    domain: str | None = None,
) -> tuple[list[dict[str, Any]], list[str], list[str], list[str], list[dict[str, Any]]]:
    """Ensure AF never returns non-canonical BA journeys.

    Confident dynamic matches are repaired. Unresolved invalid stories are
    replaced with deterministic AF-side stories on missing/least-covered
    canonical journeys instead of leaking invalid labels to the runner.
    """
    allowed = {str(j or "").strip() for j in list(core_journeys or []) if str(j or "").strip()}
    if not allowed:
        return list(stories or []), [], [], [], []

    fixed: list[dict[str, Any]] = []
    errors: list[str] = []
    repairs: list[str] = []
    replacements: list[str] = []
    debug: list[dict[str, Any]] = []
    counts: dict[str, int] = {}
    unresolved: list[tuple[dict[str, Any], Any]] = []

    for story in list(stories or []):
        if not isinstance(story, dict):
            errors.append("invalid_story:non_dict")
            debug.append({"error": "invalid_story:non_dict"})
            continue

        result = resolve_story_journey(story, journey_catalog, allowed)
        debug.append(_resolution_debug_payload(result))
        if result.error:
            errors.append(str(result.error))
            unresolved.append((dict(story), result))
            continue

        out = dict(story)
        if result.resolved_journey:
            out["journey"] = result.resolved_journey
        if result.repaired and result.resolved_journey:
            repairs.append(f"journey_repaired:{result.raw_journey}->{result.resolved_journey}")
        fixed.append(out)
        if result.resolved_journey:
            counts[result.resolved_journey] = counts.get(result.resolved_journey, 0) + 1

    for idx, (story, result) in enumerate(unresolved):
        target_journey = _choose_replacement_journey(list(core_journeys or []), counts)
        if not target_journey:
            continue

        allowed_for_journey = _journey_allowed_personas_for_af(
            target_journey,
            allowed_personas,
            domain=domain,
        )
        raw_persona = str(story.get("persona") or "").strip()
        refs = [str(x).strip() for x in list(story.get("selected_flow_refs") or []) if str(x).strip()]
        flow_hint = refs[0] if refs else str(story.get("title") or target_journey).strip()
        flow_rule = get_flow_persona_rule(str(domain or ""), flow_hint)
        decision = decide_persona_for_flow(
            flow=flow_hint,
            allowed_roles=allowed_personas,
            domain=domain,
            journey=target_journey,
            capability_name=str(story.get("capability_name") or ""),
            flow_policy_owner=str((flow_rule or {}).get("preferred") or "").strip(),
            journey_personas=allowed_for_journey,
        )
        persona = raw_persona if raw_persona in allowed_personas and raw_persona in allowed_for_journey else ""
        if not persona:
            persona = str(decision.persona or "").strip()

        replacement = _repair_story_shape_for_journey(
            dict(story),
            journey=target_journey,
            persona=persona or "Unassigned Role",
            domain=domain,
        )
        if persona:
            replacement["persona"] = persona
            replacement = _clear_persona_repair(replacement)
        else:
            replacement["persona"] = ""
            replacement = _mark_persona_repair_needed(
                replacement,
                reason=decision.reason,
                confidence=decision.confidence,
                candidates=list(decision.candidates or allowed_for_journey or allowed_personas),
            )
        replacement["id"] = str(replacement.get("id") or f"story_af_journey_fix_{idx + 1:02d}")
        fixed.append(replacement)
        counts[target_journey] = counts.get(target_journey, 0) + 1
        replacements.append(
            f"journey_replaced:{getattr(result, 'raw_journey', '')}->{target_journey}:{getattr(result, 'reason', '')}"
        )

    return fixed, errors, repairs, replacements, debug


def _build_af_checks(stories: list[dict[str, Any]], required_journeys: set[str]) -> dict[str, Any]:
    generated_journeys = {
        str(s.get("journey") or "").strip()
        for s in list(stories or [])
        if str(s.get("journey") or "").strip()
    }
    missing_journeys = sorted(j for j in required_journeys if j not in generated_journeys)
    stories_without_evidence = 0
    stories_without_trace_hints = 0
    stories_below_trace_depth = 0
    for story in list(stories or []):
        evidence_ids = [str(x).strip() for x in list(story.get("evidence_ids") or []) if str(x).strip()]
        if not evidence_ids:
            links = dict(story.get("links") or {})
            evidence_ids = [str(x).strip() for x in list(links.get("rag_hit_ids") or []) if str(x).strip()]
        if not evidence_ids:
            stories_without_evidence += 1

        hints = dict(story.get("trace_hints") or {})
        api_count = len(list(hints.get("api_hints") or []))
        entity_count = len(list(hints.get("entity_hints") or []))
        screen_count = len(list(hints.get("screen_hints") or []))
        has_trace = (
            api_count >= _MIN_TRACE_API_HINTS
            and entity_count >= _MIN_TRACE_ENTITY_HINTS
            and screen_count >= _MIN_TRACE_SCREEN_HINTS
        )
        if not has_trace:
            stories_without_trace_hints += 1
            stories_below_trace_depth += 1

    return {
        "required_journeys": sorted(required_journeys),
        "generated_journeys": sorted(generated_journeys),
        "missing_journeys": missing_journeys,
        "stories_without_evidence": stories_without_evidence,
        "stories_without_trace_hints": stories_without_trace_hints,
        "stories_below_trace_depth": stories_below_trace_depth,
        "story_count": len(list(stories or [])),
    }


def _grounding_summary(stories: list[dict[str, Any]]) -> dict[str, Any]:
    count = len(list(stories or []))
    with_evidence = 0
    total_evidence = 0
    for story in list(stories or []):
        evidence_ids = [str(x).strip() for x in list(story.get("evidence_ids") or []) if str(x).strip()]
        if not evidence_ids:
            links = dict(story.get("links") or {})
            evidence_ids = [str(x).strip() for x in list(links.get("rag_hit_ids") or []) if str(x).strip()]
        if evidence_ids:
            with_evidence += 1
            total_evidence += len(evidence_ids)
    return {
        "stories_with_evidence": with_evidence,
        "stories_without_evidence": max(0, count - with_evidence),
        "avg_evidence_per_story": round((float(total_evidence) / float(count)) if count else 0.0, 4),
    }


def _trace_summary(stories: list[dict[str, Any]]) -> dict[str, Any]:
    api = 0
    entity = 0
    screen = 0
    with_min_depth = 0
    total_api = 0
    total_entity = 0
    total_screen = 0
    for story in list(stories or []):
        hints = dict(story.get("trace_hints") or {})
        api_hints = list(hints.get("api_hints") or [])
        entity_hints = list(hints.get("entity_hints") or [])
        screen_hints = list(hints.get("screen_hints") or [])
        total_api += len(api_hints)
        total_entity += len(entity_hints)
        total_screen += len(screen_hints)
        if api_hints:
            api += 1
        if entity_hints:
            entity += 1
        if screen_hints:
            screen += 1
        if (
            len(api_hints) >= _MIN_TRACE_API_HINTS
            and len(entity_hints) >= _MIN_TRACE_ENTITY_HINTS
            and len(screen_hints) >= _MIN_TRACE_SCREEN_HINTS
        ):
            with_min_depth += 1
    story_count = len(list(stories or []))
    return {
        "stories_with_api_hints": api,
        "stories_with_entity_hints": entity,
        "stories_with_screen_hints": screen,
        "stories_with_min_trace_depth": with_min_depth,
        "avg_api_hints_per_story": round((float(total_api) / float(story_count)) if story_count else 0.0, 4),
        "avg_entity_hints_per_story": round((float(total_entity) / float(story_count)) if story_count else 0.0, 4),
        "avg_screen_hints_per_story": round((float(total_screen) / float(story_count)) if story_count else 0.0, 4),
        "story_count": story_count,
    }


# â”€â”€ Sprint 5F helpers â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

_PRIMARY_FLOW_ALIASES: dict[str, set[str]] = {
    "invoice generation": {"invoice generation", "generate invoice", "generate an invoice", "generate invoices"},
    "prescription generation": {
        "prescription generation",
        "generate prescription",
        "generate a prescription",
        "generate prescriptions",
    },
    "reschedule appointment": {
        "reschedule appointment",
        "reschedule an appointment",
        "reschedule appointments",
        "appointment rescheduling",
    },
    "walk-in patient handling": {
        "walk-in patient handling",
        "walk in patient handling",
        "walkin patient handling",
        "walk-in patients handling",
        "register walk-in patients",
    },
}


def _normalize_primary_flow(value: str) -> str:
    norm = _normalize_key(value)
    for canonical, variants in _PRIMARY_FLOW_ALIASES.items():
        if norm == canonical or norm in variants:
            return canonical
    return norm


def _coerce_cap_list(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(x).strip() for x in value if str(x).strip()]
    if isinstance(value, str):
        parts = re.split(r"[\n,;|]+", value)
        return [str(x).strip() for x in parts if str(x).strip()]
    return []


def _capability_name_from_payload(cap: dict[str, Any], idx: int | None = None) -> str:
    name = str(
        cap.get("label")
        or cap.get("name")
        or cap.get("title")
        or cap.get("capability_name")
        or cap.get("module_id")
        or cap.get("moduleId")
        or ""
    ).strip()
    if name:
        return name
    if idx is not None:
        return f"Capability {int(idx) + 1}"
    return "Capability"


def _capability_flows_from_payload(cap: dict[str, Any]) -> tuple[list[str], list[str], list[str]]:
    selected: list[str] = []
    for key in ("selected_flows", "selectedFlows", "flows", "selected_flow_refs", "selectedFlowRefs"):
        selected.extend(_coerce_cap_list(cap.get(key)))
    custom: list[str] = []
    for key in ("custom_flows", "customFlows", "additional_flows", "extra_flows"):
        custom.extend(_coerce_cap_list(cap.get(key)))
    out: list[str] = []
    seen: set[str] = set()
    selected_norms: set[str] = set()
    for flow in selected:
        norm = _normalize_primary_flow(flow)
        if not norm:
            continue
        selected_norms.add(norm)
        if norm in seen:
            continue
        seen.add(norm)
        out.append(flow)
    for flow in custom:
        norm = _normalize_primary_flow(flow)
        if not norm or norm in seen:
            continue
        seen.add(norm)
        out.append(flow)
    return out, selected, custom


def _resolve_flow_journey(
    *,
    flow: str,
    capability_name: str,
    journey_catalog: list[dict[str, Any]] | None,
    capability_journey: str = "",
    domain: str | None = None,
) -> str:
    flow_norm = _normalize_primary_flow(flow)
    allowed_ids = {
        str(row.get("id") or "").strip()
        for row in list(journey_catalog or [])
        if str(row.get("id") or "").strip()
    }
    override_raw = get_flow_journey_override(canonical_ba_domain(domain), flow_norm)
    oc = str(override_raw or "").strip() if override_raw else ""
    # Rich briefs use slug journey IDs derived from capabilities; legacy overrides
    # (e.g. patient_onboarding) are not in that catalog — fall through to catalog resolution.
    if oc and (not allowed_ids or oc in allowed_ids):
        return oc
    if not journey_catalog:
        return oc or str(capability_journey or "").strip()
    resolved = resolve_story_journey(
        {
            "journey": capability_name,
            "capability_name": capability_name,
            "selected_flow_refs": [flow],
            "title": flow,
            "story": flow,
        },
        journey_catalog,
        {str(row.get("id") or "") for row in journey_catalog if str(row.get("id") or "")},
    )
    journey_id = str(resolved.resolved_journey or "").strip()
    return journey_id or str(capability_journey or "").strip()


def _rich_capabilities_include_declared_flows(rich_capabilities: list[dict[str, Any]] | None) -> bool:
    for cap in list(rich_capabilities or []):
        if list((cap or {}).get("selected_flows") or []) or list((cap or {}).get("custom_flows") or []):
            return True
    return False


def _build_capability_journey_map(
    rich_capabilities: list[dict] | None,
    journey_catalog: list[dict[str, Any]] | None = None,
    *,
    domain: str | None = None,
) -> dict[str, dict]:
    """Build capability map keyed by normalized capability name."""
    cap_map: dict[str, dict] = {}
    for idx, cap in enumerate(list(rich_capabilities or [])):
        name = _capability_name_from_payload(dict(cap or {}), idx=idx)
        if not name:
            continue
        raw_flows, _, _ = _capability_flows_from_payload(dict(cap or {}))
        flows: list[str] = []
        seen_norms: set[str] = set()
        for flow in raw_flows:
            flow_text = str(flow or "").strip()
            if not flow_text:
                continue
            flow_norm = _normalize_primary_flow(flow_text)
            if flow_norm in seen_norms:
                continue
            seen_norms.add(flow_norm)
            flows.append(flow_text)

        journey_id = ""
        if journey_catalog:
            resolved = resolve_story_journey(
                {
                    "journey": name,
                    "capability_name": name,
                    "selected_flow_refs": flows,
                    "title": name,
                    "story": " ".join(flows),
                },
                journey_catalog,
                {str(row.get("id") or "") for row in journey_catalog if str(row.get("id") or "")},
            )
            journey_id = str(resolved.resolved_journey or "").strip()

        flow_journey_map: dict[str, str] = {}
        for flow in flows:
            flow_norm = _normalize_primary_flow(flow)
            flow_journey_map[flow_norm] = _resolve_flow_journey(
                flow=flow,
                capability_name=name,
                journey_catalog=journey_catalog,
                capability_journey=journey_id,
                domain=domain,
            )

        cap_map[_normalize_key(name)] = {
            "cap_name": name,
            "flows": flows,
            "journey_id": journey_id,
            "flow_journey_map": flow_journey_map,
        }
    return cap_map


def _anchor_story_to_capability(
    story: dict[str, Any],
    cap_journey_map: dict[str, dict],
) -> dict[str, Any]:
    """Assign selected_flow_refs and capability_name using flow/journey-aware matching."""
    if not cap_journey_map:
        return story

    out = dict(story or {})
    journey_key = str(out.get("journey") or "").strip()
    refs = [str(x or "").strip() for x in list(out.get("selected_flow_refs") or []) if str(x or "").strip()]
    ref_norms = {_normalize_primary_flow(x) for x in refs}

    best: dict | None = None
    best_score = -1
    for info in list(cap_journey_map.values()):
        flow_journey_map = dict(info.get("flow_journey_map") or {})
        flow_norms = set(flow_journey_map.keys())
        score = 0
        if journey_key and journey_key == str(info.get("journey_id") or ""):
            score += 3
        if journey_key and any(str(j) == journey_key for j in flow_journey_map.values()):
            score += 2
        if ref_norms and any(r in flow_norms for r in ref_norms):
            score += 4
        if score > best_score:
            best = info
            best_score = score

    if best is None or best_score <= 0:
        return out

    out["capability_name"] = str(out.get("capability_name") or "").strip() or str(best.get("cap_name") or "")
    if not refs:
        flow_journey_map = dict(best.get("flow_journey_map") or {})
        candidate_flows = [
            str(f or "").strip()
            for f in list(best.get("flows") or [])
            if not journey_key or str(flow_journey_map.get(_normalize_primary_flow(f)) or "") == journey_key
        ]
        if not candidate_flows:
            candidate_flows = [str(f or "").strip() for f in list(best.get("flows") or []) if str(f or "").strip()]
        out["selected_flow_refs"] = candidate_flows[:3]
    return out


def _check_capability_quota(
    stories: list[dict[str, Any]],
    cap_journey_map: dict[str, dict],
) -> list[str]:
    """Return list of capability names that have zero story coverage."""
    covered: set[str] = {str(s.get("capability_name") or "") for s in stories if s.get("capability_name")}
    all_caps: set[str] = {
        str(info.get("cap_name") or "")
        for info in cap_journey_map.values()
        if str(info.get("cap_name") or "")
    }
    return sorted(all_caps - covered)

def _detect_generic_story(story: dict[str, Any]) -> bool:
    """Return True when a story is considered too generic to be useful.

    Triggers when ALL three conditions hold:
    1. Title starts with a generic opener.
    2. business_value is a filler phrase.
    3. selected_flow_refs is empty.
    """
    title = str(story.get("title") or "").lower().strip()
    bv = str(story.get("business_value") or "").lower().strip()
    flow_refs = list(story.get("selected_flow_refs") or [])

    generic_title = any(title.startswith(p) for p in GENERIC_TITLE_PATTERNS)
    generic_value = any(p in bv for p in GENERIC_VALUE_PATTERNS)
    return generic_title and generic_value and not flow_refs


def _genericity_summary(
    stories_before: list[dict[str, Any]],
    stories_after: list[dict[str, Any]],
) -> dict[str, Any]:
    """Build ba_af_genericity_summary for state."""
    def _count_generic(lst: list[dict]) -> int:
        return sum(1 for s in lst if _detect_generic_story(s))

    def _count_missing_flow_refs(lst: list[dict]) -> int:
        return sum(1 for s in lst if not s.get("selected_flow_refs"))

    def _count_below_threshold(lst: list[dict]) -> int:
        return sum(1 for s in lst if float(s.get("specificity_score") or 0.0) < MIN_SPECIFICITY_SCORE)

    n = len(stories_after)
    return {
        "total_stories": n,
        "generic_before_repair": _count_generic(stories_before),
        "generic_after_repair": _count_generic(stories_after),
        "missing_flow_refs": _count_missing_flow_refs(stories_after),
        "below_specificity_threshold": _count_below_threshold(stories_after),
        "avg_specificity_score": round(
            sum(float(s.get("specificity_score") or 0.0) for s in stories_after) / n
            if n else 0.0,
            4,
        ),
    }


def _pick_allowed_persona(candidates: list[str], allowed_personas: list[str]) -> str | None:
    by_key = {str(p).strip().lower(): str(p).strip() for p in list(allowed_personas or []) if str(p).strip()}
    for candidate in list(candidates or []):
        hit = by_key.get(str(candidate or "").strip().lower())
        if hit:
            return hit
    return None


def _preferred_persona_for_flow(
    *,
    flow_refs: list[str],
    allowed_personas: list[str],
    journey: str,
    domain: str | None = None,
) -> str:
    for flow in list(flow_refs or []):
        canon_domain = canonical_ba_domain(domain)
        rule = get_flow_persona_rule(canon_domain, str(flow or ""))
        allowed_rule_persona = _pick_allowed_persona(
            get_flow_allowed_personas(canon_domain, str(flow or "")),
            allowed_personas,
        )
        policy_persona = _pick_allowed_persona(
            [str(rule.get("preferred") or "")] + get_flow_preferred_personas(canon_domain, str(flow or "")),
            allowed_personas,
        )
        if policy_persona:
            return policy_persona
        if allowed_rule_persona:
            return allowed_rule_persona

    text = " ".join(str(x or "") for x in list(flow_refs or [])).lower()
    rules: list[tuple[list[str], list[str]]] = [
        (["doctor schedule setup"], ["Doctor", "Hospital Admin", "Receptionist"]),
        (
            [
                "invoice generation",
                "payment receipt",
                "insurance claim",
                "outstanding dues",
                "bill clearance",
                "zakat",
            ],
            ["Welfare Officer", "Hospital Admin"],
        ),
        (["lab test ordering"], ["Doctor"]),
        (["sample collection", "result entry", "critical result"], ["Lab Technician"]),
        (["emergency intake"], ["Receptionist", "Nurse"]),
        (["triage"], ["Nurse"]),
        (["prescription generation"], ["Doctor"]),
        (["renew"], ["Doctor"]),
        (["dispensing", "substitution", "verify prescription"], ["Pharmacist"]),
        (["image", "radiology", "dicom", "pacs"], ["Radiologist", "Doctor"]),
        (
            ["audit", "rbac", "mfa", "privacy", "pii", "access anomaly"],
            ["Auditor", "Data Protection Officer", "Hospital Admin"],
        ),
        (
            ["ot", "operation theatre", "pre-op", "surgical", "ward transfer"],
            ["Surgical Coordinator", "Surgical Lead", "Nurse"],
        ),
        (
            ["zakat", "sehat", "insurance", "welfare", "claim"],
            ["Welfare Officer", "Hospital Admin"],
        ),
        (["role-based access", "department and user administration", "department/user administration", "audit logging", "dashboard", "reporting"], ["Hospital Admin"]),
        (["portal", "view", "download", "reminder", "notification"], ["Patient"]),
    ]
    for keywords, candidates in rules:
        if any(k in text for k in keywords):
            hit = _pick_allowed_persona(candidates, allowed_personas)
            if hit:
                return hit

    journey_candidates = _journey_allowed_personas_for_af(journey, allowed_personas, domain=domain)
    if journey_candidates:
        return journey_candidates[0]
    if allowed_personas:
        return str(allowed_personas[0]).strip() or "User"
    return "User"


_PRESCRIPTION_WRITE_GUARDRAIL_PATTERNS = [
    re.compile(r"\bcannot\s+create\s+or\s+modify\s+prescriptions?\b", re.IGNORECASE),
    re.compile(r"\bread-?only\s+access\s+to\s+prescription\s+data\b", re.IGNORECASE),
    re.compile(r"\bcannot\s+modify\s+.*\bprescriptions?\b", re.IGNORECASE),
]


def _extract_prescription_write_restricted_roles(
    agent_kit: dict[str, Any] | None,
    *,
    domain: str | None = None,
) -> set[str]:
    canon_domain = canonical_ba_domain(domain)
    restricted: set[str] = set()
    for agent in list((agent_kit or {}).get("agents") or []):
        role = _normalize_key(str((agent or {}).get("role") or ""))
        if not role:
            continue
        guardrails = " ".join(str(x or "") for x in list((agent or {}).get("guardrails") or [])).strip()
        if any(p.search(guardrails) for p in _PRESCRIPTION_WRITE_GUARDRAIL_PATTERNS):
            restricted.add(role)
    if canon_domain == "hospital":
        restricted.add("pharmacist")
    return restricted


def _story_implies_prescription_write(story: dict[str, Any]) -> bool:
    refs = [_normalize_primary_flow(str(x or "")) for x in list(story.get("selected_flow_refs") or []) if str(x or "").strip()]
    if "prescription generation" in refs:
        return True

    blob = " ".join(
        [
            str(story.get("title") or ""),
            str(story.get("story") or ""),
            str(story.get("objective") or ""),
            str(story.get("business_value") or ""),
            " ".join(str(x or "") for x in list(story.get("ac") or [])),
            " ".join(str(x or "") for x in list(story.get("flow") or [])),
            " ".join(str(x or "") for x in list(story.get("selected_flow_refs") or [])),
        ]
    ).lower()

    write_patterns = [
        re.compile(r"\b(generate|create|issue|modify|authori[sz]e|renew)\s+(a\s+)?prescriptions?\b", re.IGNORECASE),
        re.compile(r"\bprescription\s+(generation|creation|issuance|modification)\b", re.IGNORECASE),
    ]
    if any(p.search(blob) for p in write_patterns):
        return True

    primary_action = str(story.get("primary_action") or "").strip().lower()
    if primary_action in {"generate", "create", "issue", "modify", "renew"} and "prescription" in blob:
        return True
    return False


def _rewrite_story_for_prescription_governance(
    story: dict[str, Any],
    *,
    domain: str | None = None,
) -> dict[str, Any]:
    out = dict(story or {})
    refs = [str(x or "").strip() for x in list(out.get("selected_flow_refs") or []) if str(x or "").strip()]
    low_refs = [r.lower() for r in refs]

    safe_flow = ""
    for idx, ref in enumerate(low_refs):
        if "verify prescription" in ref:
            safe_flow = refs[idx]
            break
    if not safe_flow:
        for idx, ref in enumerate(low_refs):
            if any(token in ref for token in ("dispens", "substitution", "dispense history")):
                safe_flow = refs[idx]
                break
    if not safe_flow:
        safe_flow = "dispensing workflow"

    safe_refs: list[str] = [safe_flow]
    for ref in refs:
        low_ref = ref.lower()
        if any(token in low_ref for token in ("dispens", "verify prescription", "substitution")) and ref not in safe_refs:
            safe_refs.append(ref)
    out["selected_flow_refs"] = safe_refs[:3]
    out["title"] = ""
    out["story"] = ""
    out["objective"] = ""

    journey = str(out.get("journey") or "").strip() or "prescription_management"
    actor = str(out.get("persona") or "User").strip() or "User"
    out = _repair_story_shape_for_journey(
        out,
        journey=journey,
        persona=actor,
        domain=domain,
    )
    flags = [str(x or "").strip() for x in list(out.get("genericity_flags") or []) if str(x or "").strip()]
    if "governance_rewrite" not in {f.lower() for f in flags}:
        flags.append("governance_rewrite")
    out["genericity_flags"] = sorted(set(flags))
    return out


def _enforce_prescription_write_governance(
    story: dict[str, Any],
    *,
    restricted_roles: set[str],
    domain: str | None = None,
) -> tuple[dict[str, Any], int]:
    actor = _normalize_key(str((story or {}).get("persona") or ""))
    if not actor or actor not in set(restricted_roles or set()):
        return dict(story or {}), 0
    if not _story_implies_prescription_write(story):
        return dict(story or {}), 0
    return _rewrite_story_for_prescription_governance(story, domain=domain), 1


def _extract_ac_actor_role(story: dict[str, Any], allowed_personas: list[str]) -> str | None:
    role_by_key = {
        _normalize_key(str(role or "")): str(role or "").strip()
        for role in list(allowed_personas or [])
        if str(role or "").strip()
    }
    ac_blob = " ".join(str(x or "") for x in list((story or {}).get("ac") or []))
    for role_key, role in role_by_key.items():
        if not role_key:
            continue
        role_re = re.escape(role)
        patterns = [
            rf"\bOnly\s+users\s+with\s+the\s+{role_re}\s+role\b",
            rf"\bOnly\s+users\s+with\s+{role_re}\s+role\b",
            rf"\bOnly\s+{role_re}\s+role\b",
            rf"\bOnly\s+{role_re}\s+can\b",
        ]
        if any(re.search(p, ac_blob, flags=re.IGNORECASE) for p in patterns):
            return role
    return None


def _enforce_flow_persona_policy(
    story: dict[str, Any],
    *,
    allowed_personas: list[str],
    domain: str | None = None,
) -> tuple[dict[str, Any], dict[str, int]]:
    out = dict(story or {})
    summary = {"persona_policy_rewrites": 0, "ac_actor_rewrites": 0}
    canon_domain = canonical_ba_domain(domain)
    actor = str(out.get("persona") or "").strip()
    refs = [str(x or "").strip() for x in list(out.get("selected_flow_refs") or []) if str(x or "").strip()]
    if not refs or not allowed_personas:
        return out, summary

    target = ""
    current_key = _normalize_key(actor)
    ac_actor = _extract_ac_actor_role(out, allowed_personas)

    for flow in refs:
        rule = get_flow_persona_rule(canon_domain, flow)
        preferred = [str(rule.get("preferred") or "")] + get_flow_preferred_personas(canon_domain, flow)
        allowed_rule = {_normalize_key(x) for x in get_flow_allowed_personas(canon_domain, flow)}
        forbidden = {_normalize_key(x) for x in get_flow_forbidden_personas(canon_domain, flow)}
        preferred_hit = _pick_allowed_persona(preferred, allowed_personas)
        ac_hit = _pick_allowed_persona([ac_actor] if ac_actor else [], allowed_personas)
        preferred_keys = {_normalize_key(x) for x in preferred}

        if current_key and current_key in forbidden and preferred_hit:
            target = preferred_hit
            break
        if allowed_rule and current_key and current_key not in allowed_rule and preferred_hit:
            target = preferred_hit
            break
        if (
            ac_hit
            and (not current_key or current_key not in preferred_keys)
            and (not preferred_keys or _normalize_key(ac_hit) in preferred_keys)
        ):
            target = ac_hit
            break
        if (
            ac_hit
            and allowed_rule
            and _normalize_key(ac_hit) in allowed_rule
            and (not current_key or current_key not in allowed_rule)
        ):
            target = ac_hit
            break
        if preferred_hit and current_key not in preferred_keys:
            target = preferred_hit
            break

    if target and _normalize_key(target) != current_key:
        before_ac = " ".join(str(x or "") for x in list(out.get("ac") or []))
        out = _repair_story_shape_for_journey(
            out,
            journey=str(out.get("journey") or ""),
            persona=target,
            domain=canon_domain,
        )
        summary["persona_policy_rewrites"] = 1
        aligned, role_repairs = _align_story_role_language(out, allowed_personas)
        out = aligned
        after_ac = " ".join(str(x or "") for x in list(out.get("ac") or []))
        if role_repairs or before_ac != after_ac:
            summary["ac_actor_rewrites"] = 1

    return out, summary


def _rebind_story_journeys_from_flow_overrides(
    stories: list[dict[str, Any]],
    *,
    allowed_personas: list[str],
    domain: str | None = None,
) -> tuple[list[dict[str, Any]], int]:
    canon_domain = canonical_ba_domain(domain)
    rewrites = 0
    out: list[dict[str, Any]] = []

    for story in list(stories or []):
        candidate = dict(story or {})
        refs = [str(x or "").strip() for x in list(candidate.get("selected_flow_refs") or []) if str(x or "").strip()]
        current_journey = str(candidate.get("journey") or "").strip()
        target_journey = ""

        for ref in refs:
            norm_ref = _normalize_primary_flow(ref)
            target_journey = (
                get_flow_journey_override(canon_domain, norm_ref)
                or get_flow_journey_override(canon_domain, ref)
                or ""
            )
            if target_journey:
                break

        if not target_journey or target_journey == current_journey:
            out.append(candidate)
            continue

        actor = str(candidate.get("persona") or "User").strip() or "User"
        allowed_for_target = _journey_allowed_personas_for_af(target_journey, allowed_personas, domain=canon_domain)
        if allowed_for_target and actor not in allowed_for_target:
            actor = _preferred_persona_for_flow(
                flow_refs=refs,
                allowed_personas=allowed_for_target,
                journey=target_journey,
                domain=canon_domain,
            )

        repaired = _repair_story_shape_for_journey(
            candidate,
            journey=target_journey,
            persona=actor,
            domain=canon_domain,
        )
        out.append(repaired)
        rewrites += 1
    return out, rewrites


def _realize_flow_phrase(
    flow: str,
    persona: str,
    journey: str,
    domain: str | None = None,
) -> dict[str, str]:
    raw = str(flow or "").strip()
    low = raw.lower()
    canon_domain = canonical_ba_domain(domain)
    actor = str(persona or "User").strip() or "User"

    def _make(action: str, obj: str, value: str) -> dict[str, str]:
        return {
            "action_phrase": action.strip(),
            "business_object": obj.strip(),
            "business_value": value.strip(),
        }

    normalized_flow = _normalize_primary_flow(low)
    rewrite = get_flow_rewrite(canon_domain, normalized_flow) or get_flow_rewrite(canon_domain, low)
    if rewrite:
        action, obj, value = rewrite
        return _make(action, obj, value)

    # Generic fallback rules.
    patterns: list[tuple[str, str, str]] = [
        (" generation", "generate {base}", "Generate {base_title}", "{base} is generated accurately with full audit traceability"),
        (" tagging", "tag {base}", "Tag {base_title}", "{base} is tagged correctly for downstream processing and reconciliation"),
        (" tracking", "track {base}", "Track {base_title}", "{base} status is tracked consistently for operational visibility"),
        (" lookup", "look up {base}", "Look Up {base_title}", "{base} lookups return reliable records for faster decisions"),
        (" capture", "capture {base}", "Capture {base_title}", "{base} is captured completely with validation and auditability"),
        (" setup", "set up {base}", "Set Up {base_title}", "{base} setup is completed accurately for reliable operations"),
        (" handling", "handle {base}", "Handle {base_title}", "{base} is handled consistently with policy and traceability"),
        (" processing", "process {base}", "Process {base_title}", "{base} is processed accurately with complete audit trail"),
        (" management", "manage {base}", "Manage {base_title}", "{base} operations remain controlled and auditable"),
    ]

    for suffix, action_t, object_t, value_t in patterns:
        if low.endswith(suffix):
            base = low[: -len(suffix)].strip() or low
            base_title = base.replace("_", " ").title()
            return _make(
                action_t.format(base=base),
                object_t.format(base_title=base_title),
                value_t.format(base=base, base_title=base_title),
            )

    # Prefer verb-leading interpretation before generic "perform <flow>".
    verb_map: dict[str, tuple[str, str, str]] = {
        "view": ("view {tail}", "View {tail_title}", "{tail} is accessible for informed operational decisions"),
        "download": ("download {tail}", "Download {tail_title}", "{tail} is exported accurately for downstream use"),
        "cancel": ("cancel {tail}", "Cancel {tail_title}", "{tail} cancellations are applied immediately with full auditability"),
        "reschedule": ("reschedule {tail}", "Reschedule {tail_title}", "{tail} scheduling changes are applied without conflicts"),
        "create": ("create {tail}", "Create {tail_title}", "{tail} is created accurately with policy-aligned validation"),
        "update": ("update {tail}", "Update {tail_title}", "{tail} updates are traceable and validated before commit"),
        "process": ("process {tail}", "Process {tail_title}", "{tail} is processed consistently with audit-ready outcomes"),
        "verify": ("verify {tail}", "Verify {tail_title}", "{tail} verification completes with clear pass/fail controls"),
        "record": ("record {tail}", "Record {tail_title}", "{tail} is documented accurately with complete traceability"),
        "review": ("review {tail}", "Review {tail_title}", "{tail} is reviewed with auditable decision context"),
    }
    tokens = [t for t in re.split(r"\s+", low) if t]
    if len(tokens) >= 2 and tokens[0] in verb_map:
        verb = tokens[0]
        tail = " ".join(tokens[1:]).strip()
        tail_title = tail.replace("_", " ").title()
        action_tpl, object_tpl, value_tpl = verb_map[verb]
        return _make(
            action_tpl.format(tail=tail),
            object_tpl.format(tail_title=tail_title),
            value_tpl.format(tail=tail, tail_title=tail_title),
        )

    journey_label = str(journey or "workflow").replace("_", " ").strip().lower()
    cleaned = low.replace("_", " ").strip() or journey_label
    return _make(
        f"execute {cleaned} workflow steps",
        cleaned.title(),
        f"{cleaned} outcomes are validated and auditable for {actor}",
    )


_OBJECT_SAFETY_TOKENS = {
    "patient id",
    "patient identity",
    "patient data",
    "patient harm",
    "patient record",
    "patient records",
    "patient portal",
}

_BAD_TEXT_PATTERNS = [
    "i want to perform ",
    "i want to generate invoice",
    "i want to generate prescription",
    "i want to api ",
    "i want to data ",
    "i want to manage schedule",
    "i want to manage receive",
    "i want to manage operations",
    "operations stay reliable",
    "work is completed accurately with full audit traceability by",
    "execute:",
]

_NFR_ROUTING_TERMS: tuple[str, ...] = (
    "response time",
    "latency",
    "uptime",
    "availability",
    "scalability",
    "load handling",
    "concurrent user",
    "concurrent users",
    "throughput",
    "backup",
    "recovery",
    "redundancy",
    "disaster recovery",
    "performance",
)

_NFR_OPERATIONAL_EXCEPTIONS: tuple[str, ...] = (
    "book appointment",
    "schedule appointment",
    "register walk-in",
    "enter lab result",
    "record consultant round notes",
    "review drug interaction warnings",
    "clear discharge bills",
    "track inpatient medication administration",
)


def _should_route_to_nfr(story: dict[str, Any]) -> bool:
    merged = " ".join(
        [
            str(story.get("title") or ""),
            str(story.get("story") or ""),
            str(story.get("objective") or ""),
            " ".join(str(x or "") for x in list(story.get("ac") or [])),
        ]
    ).lower()
    if not any(term in merged for term in _NFR_ROUTING_TERMS):
        return False
    if any(term in merged for term in _NFR_OPERATIONAL_EXCEPTIONS):
        return False
    # Keep stories that are predominantly operational actions.
    operational_tokens = (
        "book ",
        "schedule ",
        "register ",
        "record ",
        "dispense ",
        "verify ",
        "review ",
        "process ",
        "update ",
        "reschedule ",
        "cancel ",
    )
    operational_hits = sum(1 for tok in operational_tokens if tok in merged)
    nfr_hits = sum(1 for tok in _NFR_ROUTING_TERMS if tok in merged)
    return nfr_hits >= max(1, operational_hits)


def _route_nfr_stories(stories: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], int]:
    keep: list[dict[str, Any]] = []
    routed: list[dict[str, Any]] = []
    for story in list(stories or []):
        candidate = dict(story or {})
        if _should_route_to_nfr(candidate):
            routed.append(convert_story_to_nfr(candidate))
            continue
        keep.append(candidate)
    return keep, routed, len(routed)


def _merge_dedup_derived_nfrs(
    existing: list[dict[str, Any]] | None,
    incoming: list[dict[str, Any]] | None,
) -> list[dict[str, Any]]:
    keyed: dict[tuple[str, str], dict[str, Any]] = {}
    for row in list(existing or []) + list(incoming or []):
        key = (str(row.get("category") or "").strip(), str(row.get("title") or "").strip())
        if key not in keyed:
            keyed[key] = dict(row)
    return [keyed[k] for k in sorted(keyed.keys())]


def _is_structurally_sound(story: dict[str, Any]) -> bool:
    text = str((story or {}).get("story") or "").strip().lower()
    ac_count = len(list((story or {}).get("ac") or []))
    return (
        text.startswith("as a ")
        and " i want to " in text
        and " so that " in text
        and bool(str((story or {}).get("persona") or "").strip())
        and bool(str((story or {}).get("journey") or "").strip())
        and ac_count >= 1
    )


def _unstable_story_flags(story: dict[str, Any]) -> tuple[bool, bool, list[str]]:
    blob = " ".join(
        [
            str(story.get("title") or ""),
            str(story.get("story") or ""),
            str(story.get("objective") or ""),
            str(story.get("business_value") or ""),
            " ".join(str(x or "") for x in list(story.get("ac") or [])),
        ]
    ).lower()
    unresolved_bad = any(p in blob for p in _BAD_TEXT_PATTERNS)
    unresolved_generic = ("manage operations" in blob) or ("operations stay reliable" in blob)
    checks: list[str] = []
    if unresolved_bad:
        checks.append("bad_text_pattern")
    if unresolved_generic:
        checks.append("generic_operations_phrase")
    if not _is_structurally_sound(story):
        if not str(story.get("persona") or "").strip():
            checks.append("missing_persona")
        if not str(story.get("journey") or "").strip():
            checks.append("missing_journey")
        if len(list(story.get("ac") or [])) < 1:
            checks.append("missing_ac")
        txt = str(story.get("story") or "").strip().lower()
        if not (txt.startswith("as a ") and " i want to " in txt and " so that " in txt):
            checks.append("story_format_invalid")
    return unresolved_bad, unresolved_generic, checks


def _drop_or_route_unstable_stories(
    stories: list[dict[str, Any]],
    *,
    allowed_personas: list[str] | None = None,
    domain: str | None = None,
    dropped_records: list[dict[str, str]] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], int]:
    kept: list[dict[str, Any]] = []
    routed: list[dict[str, Any]] = []
    dropped = 0
    allowed = [str(x).strip() for x in list(allowed_personas or []) if str(x).strip()]
    allowed_set = set(allowed)

    for story in list(stories or []):
        s = dict(story or {})
        if _should_route_to_nfr(s):
            routed.append(convert_story_to_nfr(s))
            continue
        unresolved_bad, unresolved_generic, failed_checks = _unstable_story_flags(s)
        if not (unresolved_bad or unresolved_generic):
            kept.append(s)
            continue
        logger.debug(
            "[BA][MALFORMED_CANDIDATE] id=%s title=%r story_len=%d ac_count=%d flow_count=%d specificity=%s failed_checks=%s",
            s.get("id"),
            s.get("title"),
            len(str(s.get("story") or "").split()),
            len(list(s.get("ac") or [])),
            len(list(s.get("flow") or [])),
            s.get("specificity_score"),
            list(failed_checks or []),
        )

        # One deterministic repair attempt before drop.
        repaired = dict(s)
        journey = str(repaired.get("journey") or "").strip() or "workflow"
        persona = str(repaired.get("persona") or "").strip()
        flow_refs = [str(x).strip() for x in list(repaired.get("selected_flow_refs") or []) if str(x).strip()]
        flow_hint = flow_refs[0] if flow_refs else str(repaired.get("title") or journey).strip()
        if allowed and (not persona or persona not in allowed_set):
            flow_rule = get_flow_persona_rule(str(domain or ""), flow_hint)
            preferred = _preferred_persona_for_flow(
                flow_refs=flow_refs,
                allowed_personas=allowed,
                journey=journey,
                domain=domain,
            )
            decision = decide_persona_for_flow(
                flow=flow_hint,
                allowed_roles=allowed,
                domain=domain,
                journey=journey,
                capability_name=str(repaired.get("capability_name") or ""),
                flow_policy_owner=str((flow_rule or {}).get("preferred") or "").strip(),
                preferred_personas=[preferred] if preferred else None,
            )
            persona = str(decision.persona or "").strip()
            if persona:
                repaired["persona"] = persona
                repaired = _clear_persona_repair(repaired)
            else:
                repaired["persona"] = ""
                repaired = _mark_persona_repair_needed(
                    repaired,
                    reason=decision.reason,
                    confidence=decision.confidence,
                    candidates=list(decision.candidates or allowed),
                )
        repaired = _repair_story_shape_for_journey(
            repaired,
            journey=journey,
            persona=persona or "Unassigned Role",
            domain=domain,
        )
        if not persona:
            repaired["persona"] = ""
            repaired = _mark_persona_repair_needed(
                repaired,
                reason="no_confident_role_match",
                confidence=0.0,
                candidates=list(allowed),
            )
        if allowed:
            repaired, _ = _polish_af_story(
                repaired,
                allowed_personas=allowed,
                governance_restricted_prescription_roles=set(),
                domain=domain,
            )
        repaired, _repair_count, _ = _repair_bad_text_patterns(repaired)
        unresolved_bad, unresolved_generic, _failed_checks_post = _unstable_story_flags(repaired)
        if not (unresolved_bad or unresolved_generic):
            kept.append(repaired)
            continue
        if _is_structurally_sound(s):
            rescued = dict(repaired)
            if allowed:
                rescued, _ = _polish_af_story(
                    rescued,
                    allowed_personas=allowed,
                    governance_restricted_prescription_roles=set(),
                    domain=domain,
                )
            kept.append(_with_repair_metadata(rescued, force_keep_reason=_story_force_keep_reason(s)))
            continue
        if _is_force_keep_story(repaired) or _is_force_keep_story(s):
            kept.append(_with_repair_metadata(repaired))
            continue

        if _should_route_to_nfr(repaired):
            routed.append(convert_story_to_nfr(repaired))
            continue
        if _should_route_to_nfr(s):
            routed.append(convert_story_to_nfr(s))
            continue

        dropped += 1
        drop_rec = {
            "id": str(s.get("id") or ""),
            "title": str(s.get("title") or ""),
            "story": str(s.get("story") or ""),
        }
        if isinstance(dropped_records, list):
            dropped_records.append(drop_rec)
        logger.warning(
            "[BA][MALFORMED_DROP] id=%s title=%s story=%s",
            drop_rec["id"] or "-",
            drop_rec["title"] or "-",
            drop_rec["story"] or "-",
        )

    return kept, routed, dropped


def _repair_actor_object_placeholders(
    story: dict[str, Any],
    *,
    domain: str | None = None,
) -> tuple[dict[str, Any], int]:
    out = dict(story or {})
    repairs = 0
    _ = str(domain or "").strip().lower()

    # Convert known leaked actor placeholders back to object semantics.
    replacements: list[tuple[re.Pattern[str], str]] = [
        (re.compile(r"\bA unique (Doctor|Nurse|Receptionist|Lab Technician|Pharmacist|Billing Officer|Hospital Admin) ID is generated\b", re.IGNORECASE), "A unique Patient ID is generated"),
        (re.compile(r"\bvalidated against (Doctor|Nurse|Receptionist|Lab Technician|Pharmacist|Billing Officer|Hospital Admin) data\b", re.IGNORECASE), "validated against patient data"),
        (re.compile(r"\bprevent (Doctor|Nurse|Receptionist|Lab Technician|Pharmacist|Billing Officer|Hospital Admin) harm\b", re.IGNORECASE), "prevent patient harm"),
        (re.compile(r"\bnew\s+(Doctor|Nurse|Receptionist|Lab Technician|Pharmacist|Billing Officer|Hospital Admin)\s+registration action\b", re.IGNORECASE), "new patient registration action"),
    ]

    def _apply(text: str) -> tuple[str, bool]:
        current = str(text or "")
        changed = False
        for pattern, repl in replacements:
            nxt = pattern.sub(repl, current)
            if nxt != current:
                changed = True
                current = nxt
        # Preserve object phrases if accidental casing drift occurred.
        for token in _OBJECT_SAFETY_TOKENS:
            current = re.sub(rf"\b{re.escape(token)}\b", token, current, flags=re.IGNORECASE)
        return current, changed

    for key in ("story", "objective", "business_value"):
        updated, changed = _apply(str(out.get(key) or ""))
        if changed:
            out[key] = updated
            repairs += 1

    for key in ("ac", "preconditions", "postconditions", "flow"):
        seq = [str(x or "") for x in list(out.get(key) or [])]
        any_changed = False
        fixed: list[str] = []
        for item in seq:
            updated, changed = _apply(item)
            any_changed = any_changed or changed
            fixed.append(updated)
        if any_changed:
            out[key] = fixed
            repairs += 1

    return out, repairs


def _align_story_role_language(
    story: dict[str, Any],
    allowed_personas: list[str],
) -> tuple[dict[str, Any], int]:
    out = dict(story or {})
    actor = str(out.get("persona") or "User").strip() or "User"
    repairs = 0
    persona_list = [str(p).strip() for p in list(allowed_personas or []) if str(p).strip()]
    others = [p for p in persona_list if p.lower() != actor.lower()]

    actor_patterns: list[tuple[str, str]] = []
    for role in others:
        actor_patterns.extend(
            [
                (rf"\bAs\s+an?\s+{re.escape(role)}\b", f"As a {actor}"),
                (rf"\bEnable\s+{re.escape(role)}\s+to\b", f"Enable {actor} to"),
                (rf"\bOnly\s+users\s+with\s+the\s+{re.escape(role)}\s+role\b", f"Only users with the {actor} role"),
                (rf"\bOnly\s+users\s+with\s+{re.escape(role)}\s+role\b", f"Only users with the {actor} role"),
                (rf"\bOnly\s+{re.escape(role)}\s+role\b", f"Only {actor} role"),
                (rf"\b{re.escape(role)}\s+can\b", f"{actor} can"),
                (rf"\b{re.escape(role)}\s+is authenticated\b", f"{actor} is authenticated"),
                (rf"\b{re.escape(role)}\s+actions?\b", f"{actor} action"),
                (
                    rf"\b{re.escape(role)}\s+(validates|validate|reviews|records|captures|approves|processes|updates|handles|submits|checks)\b",
                    rf"{actor} \1",
                ),
                (rf"\b{re.escape(role)}\s+([a-z]+)\s+action\b", rf"{actor} \1 action"),
            ]
        )

    def _replace_other_personas(text: str) -> tuple[str, bool]:
        current = str(text or "")
        changed = False
        for pattern_src, repl in actor_patterns:
            pattern = re.compile(pattern_src, flags=re.IGNORECASE)
            nxt = pattern.sub(repl, current)
            if nxt != current:
                changed = True
                current = nxt
        # Keep article grammar simple after replacements.
        current = re.sub(r"\b[Aa]\s+([AEIOUaeiou])", r"An \1", current)
        current = re.sub(r"\s+", " ", current).strip()
        return current, changed

    for key in ("objective",):
        updated, changed = _replace_other_personas(str(out.get(key) or ""))
        if changed:
            out[key] = updated
            repairs += 1

    for key in ("ac", "preconditions", "postconditions"):
        seq = [str(x or "") for x in list(out.get(key) or [])]
        changed_any = False
        fixed_seq: list[str] = []
        for item in seq:
            updated, changed = _replace_other_personas(item)
            fixed_seq.append(updated)
            if changed:
                changed_any = True
        if changed_any:
            out[key] = fixed_seq
            repairs += 1

    # Remove contradictory role tags and ensure actor role tag exists.
    tags = [str(t or "").strip() for t in list(out.get("tags") or []) if str(t or "").strip()]
    role_tokens = {r.lower(): r for r in persona_list}
    actor_token = actor.lower()
    filtered: list[str] = []
    removed = False
    for tag in tags:
        low_tag = tag.lower()
        if low_tag in role_tokens and low_tag != actor_token:
            removed = True
            continue
        filtered.append(tag)
    if actor_token not in [t.lower() for t in filtered]:
        filtered.append(actor)
    if removed or filtered != tags:
        out["tags"] = filtered[:5]
        repairs += 1

    return out, repairs


def _repair_story_semantics_all_fields(
    story: dict[str, Any],
    *,
    allowed_personas: list[str],
    domain: str | None = None,
) -> tuple[dict[str, Any], dict[str, int]]:
    out = dict(story or {})
    actor = str(out.get("persona") or "User").strip() or "User"
    _ = str(domain or "").strip().lower()
    persona_list = [str(p).strip() for p in list(allowed_personas or []) if str(p).strip()]
    others = [p for p in persona_list if p.lower() != actor.lower()]
    summary = {
        "story_repairs": 0,
        "objective_repairs": 0,
        "ac_repairs": 0,
        "business_value_repairs": 0,
        "actor_language_repairs": 0,
    }
    if not others:
        return out, summary

    patterns: list[tuple[re.Pattern[str], str]] = []
    for role in others:
        role_s = re.escape(role)
        patterns.extend(
            [
                (re.compile(rf"\bAs\s+an?\s+{role_s}\b", re.IGNORECASE), f"As a {actor}"),
                (re.compile(rf"\bEnable\s+{role_s}\s+to\b", re.IGNORECASE), f"Enable {actor} to"),
                (re.compile(rf"\bAllow\s+{role_s}s?\s+to\b", re.IGNORECASE), f"Allow {actor} to"),
                (re.compile(rf"\bOnly\s+{role_s}s?\b", re.IGNORECASE), f"Only {actor}"),
                (re.compile(rf"\b{role_s}\s+can\b", re.IGNORECASE), f"{actor} can"),
                (re.compile(rf"\b{role_s}\s+is authenticated\b", re.IGNORECASE), f"{actor} is authenticated"),
                (re.compile(rf"\b{role_s}'s\s+access\b", re.IGNORECASE), f"{actor}'s access"),
                (re.compile(rf"\b{role_s}'s\s+action\b", re.IGNORECASE), f"{actor}'s action"),
                (re.compile(rf"\bAudit log captures\s+{role_s}'s\s+access\b", re.IGNORECASE), f"Audit log captures {actor}'s access"),
            ]
        )

    def _fix_text(text: str) -> tuple[str, bool]:
        current = str(text or "")
        changed = False
        for pattern, repl in patterns:
            nxt = pattern.sub(repl, current)
            if nxt != current:
                changed = True
                current = nxt
        if changed:
            current = re.sub(r"\s+", " ", current).strip()
        return current, changed

    fixed_story, changed_story = _fix_text(str(out.get("story") or ""))
    if changed_story:
        out["story"] = fixed_story
        summary["story_repairs"] += 1
        summary["actor_language_repairs"] += 1

    fixed_objective, changed_objective = _fix_text(str(out.get("objective") or ""))
    if changed_objective:
        out["objective"] = fixed_objective
        summary["objective_repairs"] += 1
        summary["actor_language_repairs"] += 1

    fixed_bv, changed_bv = _fix_text(str(out.get("business_value") or ""))
    if changed_bv:
        out["business_value"] = fixed_bv
        summary["business_value_repairs"] += 1
        summary["actor_language_repairs"] += 1

    for key in ("ac", "preconditions", "postconditions"):
        seq = [str(x or "") for x in list(out.get(key) or [])]
        fixed: list[str] = []
        changed_count = 0
        for item in seq:
            nxt, changed = _fix_text(item)
            if changed:
                changed_count += 1
            fixed.append(nxt)
        if changed_count > 0:
            out[key] = fixed
            summary["actor_language_repairs"] += changed_count
            if key == "ac":
                summary["ac_repairs"] += changed_count

    return out, summary


def _repair_persona_contradictions_all_fields(
    story: dict[str, Any],
    *,
    allowed_personas: list[str],
    domain: str | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    out = dict(story or {})
    summary: dict[str, Any] = {
        "persona_fullfield_repairs": 0,
        "story_repairs": 0,
        "objective_repairs": 0,
        "ac_repairs": 0,
        "business_value_repairs": 0,
        "actor_language_repairs": 0,
    }
    actor = str(out.get("persona") or "User").strip() or "User"
    others = [str(p).strip() for p in list(allowed_personas or []) if str(p).strip() and str(p).strip().lower() != actor.lower()]
    if not others:
        return summary, out

    # Title-level role contradiction cleanup.
    title = str(out.get("title") or "").strip()
    title_changed = False
    for role in others:
        if re.search(rf"\b{re.escape(role)}\b", title, flags=re.IGNORECASE):
            title = re.sub(rf"\b{re.escape(role)}\b", actor, title, flags=re.IGNORECASE)
            title_changed = True
    if title_changed:
        out["title"] = re.sub(r"\s+", " ", title).strip()
        summary["persona_fullfield_repairs"] += 1

    # Reuse existing broad actor-language repairs across story/objective/AC/business_value.
    out, semantic_summary = _repair_story_semantics_all_fields(
        out,
        allowed_personas=allowed_personas,
        domain=domain,
    )
    summary["story_repairs"] = int(semantic_summary.get("story_repairs") or 0)
    summary["objective_repairs"] = int(semantic_summary.get("objective_repairs") or 0)
    summary["ac_repairs"] = int(semantic_summary.get("ac_repairs") or 0)
    summary["business_value_repairs"] = int(semantic_summary.get("business_value_repairs") or 0)
    summary["actor_language_repairs"] = int(semantic_summary.get("actor_language_repairs") or 0)
    if int(semantic_summary.get("actor_language_repairs") or 0) > 0:
        summary["persona_fullfield_repairs"] += 1
    return summary, out


def _repair_bad_text_patterns(story: dict[str, Any]) -> tuple[dict[str, Any], int, bool]:
    out = dict(story or {})
    repairs = 0

    def _fix_text(text: str) -> tuple[str, bool]:
        current = str(text or "")
        before = current
        current = re.sub(r"\bI want to perform\s+", "I want to ", current, flags=re.IGNORECASE)
        current = re.sub(r"\bto perform\s+", "to ", current, flags=re.IGNORECASE)
        current = re.sub(r"\bI want to generate invoice\b", "I want to generate an invoice", current, flags=re.IGNORECASE)
        current = re.sub(r"\bI want to generate prescription\b", "I want to generate a prescription", current, flags=re.IGNORECASE)
        current = re.sub(r"\bto invoice generation\b", "to generate an invoice", current, flags=re.IGNORECASE)
        current = re.sub(r"\bto prescription generation\b", "to generate a prescription", current, flags=re.IGNORECASE)
        current = re.sub(r"\bgenerate invoice\b", "generate an invoice", current, flags=re.IGNORECASE)
        current = re.sub(r"\bgenerate prescription\b", "generate a prescription", current, flags=re.IGNORECASE)
        current = re.sub(r"\brole is required to the\b", "role is required to perform the", current, flags=re.IGNORECASE)
        current = re.sub(r"\bExecute:\s*", "Perform ", current, flags=re.IGNORECASE)
        current = re.sub(r"\s+", " ", current).strip()
        return current, current != before

    for key in ("story", "objective", "business_value", "title"):
        fixed, changed = _fix_text(str(out.get(key) or ""))
        if changed:
            out[key] = fixed
            repairs += 1

    for key in ("flow", "ac", "preconditions", "postconditions"):
        seq = [str(x or "") for x in list(out.get(key) or [])]
        fixed: list[str] = []
        changed_any = False
        for item in seq:
            nxt, changed = _fix_text(item)
            fixed.append(nxt)
            changed_any = changed_any or changed
        if changed_any:
            out[key] = fixed
            repairs += 1

    blob = " ".join(
        [
            str(out.get("story") or "").lower(),
            str(out.get("objective") or "").lower(),
            str(out.get("business_value") or "").lower(),
            " ".join(str(x or "").lower() for x in list(out.get("flow") or [])),
            " ".join(str(x or "").lower() for x in list(out.get("ac") or [])),
        ]
    )
    unresolved = any(p in blob for p in _BAD_TEXT_PATTERNS)
    if unresolved:
        flags = [str(x or "").strip() for x in list(out.get("genericity_flags") or []) if str(x or "").strip()]
        if "bad_pattern_unrepaired" not in flags:
            flags.append("bad_pattern_unrepaired")
        out["genericity_flags"] = sorted(set(flags))
    return out, repairs, unresolved


def _merge_trace_hints_for_dedupe(a: dict[str, Any] | None, b: dict[str, Any] | None) -> dict[str, Any]:
    out = dict(a or {})
    src = dict(b or {})
    for key in ("api_hints", "entity_hints", "screen_hints", "nfr_hint_ids"):
        out[key] = _merge_unique_items(list(out.get(key) or []), list(src.get(key) or []))
    return out


def _story_primary_flow_norm(story: dict[str, Any]) -> str:
    refs = [str(x or "").strip() for x in list((story or {}).get("selected_flow_refs") or []) if str(x or "").strip()]
    primary = refs[0] if refs else str((story or {}).get("title") or "")
    return _normalize_primary_flow(primary)


def _story_repair_key(story: dict[str, Any]) -> tuple[str, str, str]:
    journey = _normalize_journey_key(str((story or {}).get("journey") or ""))
    persona = _normalize_key(str((story or {}).get("persona") or ""))
    primary_norm = _story_primary_flow_norm(story)
    return (journey, primary_norm, persona)


def _story_force_keep_reason(story: dict[str, Any]) -> str:
    reason = str((story or {}).get("_force_keep_reason") or "").strip().lower()
    if reason in {"must_standalone", "journey_repair", "flow_repair"}:
        return reason
    origin = str((story or {}).get("origin") or "").strip().lower()
    if origin in {"must_standalone", "journey_repair", "flow_repair"}:
        return origin
    return ""


def _is_force_keep_story(story: dict[str, Any]) -> bool:
    return bool(_story_force_keep_reason(story))


def _with_repair_metadata(
    story: dict[str, Any],
    *,
    force_keep_reason: str | None = None,
) -> dict[str, Any]:
    out = dict(story or {})
    reason = str(force_keep_reason or out.get("_force_keep_reason") or "").strip().lower()
    if reason in {"must_standalone", "journey_repair", "flow_repair"}:
        out["_force_keep_reason"] = reason
    out["_repair_key"] = "|".join(_story_repair_key(out))
    return out


def _collapse_duplicate_stories(stories: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    groups: dict[tuple[str, str, str], list[tuple[int, dict[str, Any]]]] = {}
    for idx, story in enumerate(list(stories or [])):
        persona = _normalize_key(str(story.get("persona") or ""))
        journey = _normalize_journey_key(str(story.get("journey") or ""))
        refs = [str(x or "").strip() for x in list(story.get("selected_flow_refs") or []) if str(x or "").strip()]
        primary = _normalize_primary_flow(refs[0] if refs else str(story.get("title") or ""))
        key = (persona, journey, primary)
        groups.setdefault(key, []).append((idx, dict(story)))

    output: list[tuple[int, dict[str, Any]]] = []
    duplicate_groups: list[dict[str, Any]] = []
    duplicates_found = 0

    def _score(story: dict[str, Any]) -> tuple[float, float, float, int, int, int, int, int]:
        hints = dict(story.get("trace_hints") or {})
        flags = {str(x or "").strip().lower() for x in list(story.get("genericity_flags") or [])}
        non_shell = 1 if "repair_shell" not in flags else 0
        force_reason = _story_force_keep_reason(story)
        force_rank = 1.0 if force_reason else 0.0
        force_reason_rank = (
            3.0 if force_reason == "must_standalone"
            else 2.0 if force_reason == "journey_repair"
            else 1.0 if force_reason == "flow_repair"
            else 0.0
        )
        return (
            force_rank,
            force_reason_rank,
            float(non_shell),
            float(story.get("specificity_score") or 0.0),
            len(list(story.get("ac") or [])),
            len(list(hints.get("api_hints") or [])),
            len(list(story.get("selected_flow_refs") or [])),
            len(str(story.get("story") or "")),
        )

    def _merge_items(items: list[tuple[int, dict[str, Any]]]) -> tuple[int, dict[str, Any]]:
        best_idx, best_story = max(items, key=lambda x: _score(x[1]))
        merged = dict(best_story)
        merged = _with_repair_metadata(merged)
        for idx, candidate in items:
            if idx == best_idx:
                continue
            merged["selected_flow_refs"] = _merge_unique_items(
                list(merged.get("selected_flow_refs") or []),
                list(candidate.get("selected_flow_refs") or []),
            )[:3]
            merged["linked_nfr_ids"] = _merge_unique_items(
                list(merged.get("linked_nfr_ids") or []),
                list(candidate.get("linked_nfr_ids") or []),
            )
            merged["evidence_ids"] = _merge_unique_items(
                list(merged.get("evidence_ids") or []),
                list(candidate.get("evidence_ids") or []),
            )
            merged["trace_hints"] = _merge_trace_hints_for_dedupe(
                dict(merged.get("trace_hints") or {}),
                dict(candidate.get("trace_hints") or {}),
            )
            # Preserve strongest force-keep reason if a candidate is protected.
            merged_reason = _story_force_keep_reason(merged)
            candidate_reason = _story_force_keep_reason(candidate)
            if candidate_reason and not merged_reason:
                merged["_force_keep_reason"] = candidate_reason
            elif candidate_reason == "must_standalone":
                merged["_force_keep_reason"] = candidate_reason
        merged = _with_repair_metadata(merged)
        return best_idx, merged

    for key in sorted(groups.keys()):
        items = groups[key]
        if len(items) == 1:
            output.append(items[0])
            continue
        duplicates_found += max(0, len(items) - 1)
        best_idx, merged = _merge_items(items)
        output.append((best_idx, merged))
        duplicate_groups.append(
            {
                "persona": key[0],
                "journey": key[1],
                "primary_flow": key[2],
                "story_ids": [str(s.get("id") or "") for _, s in items],
                "kept_id": str(merged.get("id") or ""),
            }
        )

    # Secondary pass: collapse duplicate persona+flow pairs across journey drift.
    secondary_groups: dict[tuple[str, str], list[tuple[int, dict[str, Any]]]] = {}
    for idx, story in list(output):
        persona = _normalize_key(str(story.get("persona") or ""))
        refs = [str(x or "").strip() for x in list(story.get("selected_flow_refs") or []) if str(x or "").strip()]
        primary = _normalize_primary_flow(refs[0] if refs else str(story.get("title") or ""))
        key = (persona, primary)
        secondary_groups.setdefault(key, []).append((idx, dict(story)))

    output2: list[tuple[int, dict[str, Any]]] = []
    secondary_collapsed = 0
    for key in sorted(secondary_groups.keys()):
        items = secondary_groups[key]
        if len(items) == 1:
            output2.append(items[0])
            continue
        secondary_collapsed += max(0, len(items) - 1)
        duplicates_found += max(0, len(items) - 1)
        best_idx, merged = _merge_items(items)
        output2.append((best_idx, merged))
        duplicate_groups.append(
            {
                "persona": key[0],
                "journey": "*",
                "primary_flow": key[1],
                "story_ids": [str(s.get("id") or "") for _, s in items],
                "kept_id": str(merged.get("id") or ""),
                "collapse_reason": "persona_primary_flow_secondary_dedup",
            }
        )

    output = output2
    output.sort(key=lambda x: x[0])
    return [s for _, s in output], {
        "duplicates_found": int(duplicates_found),
        "duplicates_collapsed": int(duplicates_found),
        "secondary_duplicates_collapsed": int(secondary_collapsed),
        "duplicate_groups": duplicate_groups,
    }


def _build_flow_stability_summary(
    *,
    required_flows: list[dict[str, Any]],
    coverage: dict[str, Any],
) -> dict[str, Any]:
    cov_by_flow = list(coverage.get("coverage_by_flow") or [])
    critical_required = sorted(
        str(r.get("flow") or "")
        for r in list(required_flows or [])
        if str(r.get("priority") or "supporting") == "critical" and str(r.get("flow") or "").strip()
    )
    critical_missing = sorted(
        str(row.get("flow") or "")
        for row in cov_by_flow
        if str(row.get("priority") or "supporting") == "critical"
        and str(row.get("coverage_type") or "") == "missing"
    )
    critical_standalone = sorted(
        str(row.get("flow") or "")
        for row in cov_by_flow
        if str(row.get("priority") or "supporting") == "critical"
        and str(row.get("coverage_type") or "") == "standalone_story"
    )
    normal_merged = sorted(
        str(row.get("flow") or "")
        for row in cov_by_flow
        if str(row.get("priority") or "supporting") == "normal"
        and str(row.get("coverage_type") or "") == "merged_reference"
    )
    return {
        "critical_required": critical_required,
        "critical_missing": critical_missing,
        "critical_standalone": critical_standalone,
        "normal_merged": normal_merged,
    }


def _evaluate_af_final_hard_pass(
    *,
    core_journeys: list[str] | None = None,
    final_journeys: list[str] | None = None,
    critical_missing_flows: list[str] | None = None,
    final_story_count: int | None = None,
    flow_stability_summary: dict[str, Any] | None,
    story_polish_summary: dict[str, Any] | None,
    dropped_malformed_stories: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    required_journeys = [str(x).strip() for x in list(core_journeys or []) if str(x).strip()]
    final_journey_set = {str(x).strip() for x in list(final_journeys or []) if str(x).strip()}
    missing_journeys = [j for j in required_journeys if j not in final_journey_set]
    flow_stability = dict(flow_stability_summary or {})
    polish = dict(story_polish_summary or {})
    critical_missing_from_stability = [
        str(x).strip()
        for x in list(flow_stability.get("critical_missing") or [])
        if str(x).strip()
    ]
    critical_missing_from_explicit = [
        str(x).strip()
        for x in list(critical_missing_flows or [])
        if str(x).strip()
    ]
    critical_missing = sorted(set(critical_missing_from_stability + critical_missing_from_explicit))
    malformed_dropped_count = int(polish.get("malformed_story_dropped_count") or 0)
    final_story_count_n = max(0, int(final_story_count or 0))
    malformed_denom = int(malformed_dropped_count + final_story_count_n)
    malformed_story_rate = round(
        float(malformed_dropped_count) / float(malformed_denom),
        4,
    ) if malformed_denom > 0 else 0.0
    nfr_leak_count = int(polish.get("final_nfr_leak_count") or 0)
    errors: list[str] = []
    if missing_journeys:
        errors.append("af_hard_gate_missing_journeys")
    if critical_missing:
        errors.append("af_hard_gate_critical_missing")
    # Hybrid malformed hard-gate: tolerate tiny cleanup drops unless
    # malformed rate is high and critical coverage also failed.
    if malformed_story_rate > 0.05 and bool(critical_missing):
        errors.append("af_hard_gate_malformed_drop")
    if nfr_leak_count > 0:
        errors.append("af_hard_gate_nfr_leak")
    return {
        "passed": len(errors) == 0,
        "errors": list(errors),
        "missing_journeys": list(missing_journeys),
        "critical_missing": list(critical_missing),
        "malformed_story_dropped_count": malformed_dropped_count,
        "malformed_story_rate": float(malformed_story_rate),
        "final_nfr_leak_count": nfr_leak_count,
        "dropped_malformed_stories": list(dropped_malformed_stories or []),
    }


def _pick_representative_flow_for_journey(
    *,
    journey: str,
    required_flows: list[dict[str, Any]],
    missing_flow_norms: set[str],
) -> dict[str, Any] | None:
    target = str(journey or "").strip()
    if not target:
        return None
    candidates = [
        dict(rec)
        for rec in list(required_flows or [])
        if str(rec.get("journey") or "").strip() == target
        and str(rec.get("flow") or "").strip()
    ]
    if not candidates:
        return None
    rank = {"critical": 0, "normal": 1, "supporting": 2}

    def _key(rec: dict[str, Any], *, favor_missing: bool) -> tuple[int, int, str, str]:
        flow_norm = _normalize_primary_flow(str(rec.get("flow") or ""))
        missing_rank = 0 if (not favor_missing or flow_norm in missing_flow_norms) else 1
        pr = rank.get(str(rec.get("priority") or "supporting"), 2)
        return (missing_rank, pr, str(rec.get("capability_name") or ""), str(rec.get("flow") or ""))

    candidates.sort(key=lambda r: _key(r, favor_missing=True))
    best = candidates[0]
    if _normalize_primary_flow(str(best.get("flow") or "")) in missing_flow_norms:
        return best
    candidates.sort(key=lambda r: _key(r, favor_missing=False))
    return candidates[0] if candidates else None


def _force_keep_counts(stories: list[dict[str, Any]]) -> dict[str, int]:
    out = {"must_standalone": 0, "journey_repair": 0, "flow_repair": 0}
    for story in list(stories or []):
        reason = _story_force_keep_reason(story)
        if reason in out:
            out[reason] += 1
    return out


def _priority_trim_stories(
    *,
    stories: list[dict[str, Any]],
    required_flows: list[dict[str, Any]],
    target_story_count: int,
) -> list[dict[str, Any]]:
    if int(target_story_count or 0) <= 0:
        return []
    if len(list(stories or [])) <= int(target_story_count):
        return list(stories or [])

    critical_norms = {
        str(r.get("flow_norm") or "")
        for r in list(required_flows or [])
        if str(r.get("priority") or "supporting") == "critical"
    }

    def _priority_tuple(story: dict[str, Any]) -> tuple[int, int, int, int, int, float, int, int, int]:
        refs = [str(x or "").strip() for x in list(story.get("selected_flow_refs") or []) if str(x or "").strip()]
        refs_norm = {_normalize_primary_flow(x) for x in refs}
        flags = {str(x or "").strip().lower() for x in list(story.get("genericity_flags") or [])}
        hints = dict(story.get("trace_hints") or {})
        critical_ref = any(r in critical_norms for r in refs_norm)
        critical_standalone = critical_ref and len(refs_norm) == 1
        shell_story = "repair_shell" in flags
        low_specific = float(story.get("specificity_score") or 0.0) < float(MIN_SPECIFICITY_SCORE) or "bad_pattern_unrepaired" in flags
        merged_reference = len(refs) > 1
        return (
            int(critical_standalone),
            int(critical_ref),
            int(not shell_story),
            int(not (low_specific and merged_reference)),
            int(not low_specific),
            float(story.get("specificity_score") or 0.0),
            len(list(story.get("ac") or [])),
            len(list(hints.get("api_hints") or [])),
            len(str(story.get("story") or "")),
        )

    decorated: list[tuple[tuple[int, int, int, int, int, float, int, int, int], str, dict[str, Any]]] = []
    for story in list(stories or []):
        tie = _stable_hex(
            str(story.get("id") or ""),
            str(story.get("persona") or ""),
            str(story.get("journey") or ""),
            str((list(story.get("selected_flow_refs") or []) or [""])[0]),
            length=12,
        )
        decorated.append((_priority_tuple(story), tie, dict(story)))

    decorated.sort(key=lambda row: row[1])
    decorated.sort(key=lambda row: row[0], reverse=True)
    kept = [row[2] for row in decorated[: int(target_story_count)]]
    return kept


def _flow_priority(
    flow: str,
    *,
    from_selected_flows: bool,
    domain: str | None = None,
) -> str:
    low = str(flow or "").lower().strip()
    critical = get_critical_flows(canonical_ba_domain(domain))
    normal = get_normal_priority_flows(canonical_ba_domain(domain))
    if low in critical:
        return "critical"
    if low in normal:
        return "normal"
    if from_selected_flows:
        return "normal"
    return "supporting"


def _coerce_positive_int(value: Any) -> int | None:
    try:
        n = int(value)
    except (TypeError, ValueError):
        return None
    return n if n > 0 else None


def _ba_stories_per_flow() -> int:
    try:
        return max(1, int(os.getenv("BA_STORIES_PER_FLOW", "1")))
    except Exception:
        return 1


def _story_target_from_flows(
    required_flow_count: int,
    persona_count: int,
    max_stories: int | None,
    *,
    stories_per_flow: int = 1,
    absolute_safety_cap: int = ABSOLUTE_SAFETY_CAP,
) -> dict[str, int]:
    required_flow_count = max(0, int(required_flow_count or 0))
    persona_count = max(0, int(persona_count or 0))
    stories_per_flow = max(1, int(stories_per_flow or 1))
    flow_target = required_flow_count * stories_per_flow
    target_min = max(required_flow_count, persona_count)
    target_recommended = max(flow_target, persona_count)
    soft_cap = int(max_stories or 0)
    if soft_cap <= 0:
        soft_cap = target_recommended
    final_limit = max(soft_cap, target_recommended)
    final_limit = min(final_limit, int(absolute_safety_cap or ABSOLUTE_SAFETY_CAP))
    return {
        "required_flow_count": required_flow_count,
        "persona_count": persona_count,
        "stories_per_flow": stories_per_flow,
        "target_min": int(target_min),
        "target_recommended": int(target_recommended),
        "target_final_generation_limit": int(final_limit),
    }


def _coverage_target(
    required_flows: list[dict[str, Any]] | None,
    core_journeys: list[str] | None,
    *,
    soft_cap: int | None = None,
    absolute_safety_cap: int = ABSOLUTE_SAFETY_CAP,
) -> dict[str, int | None | str]:
    rows = list(required_flows or [])
    critical_count = sum(1 for r in rows if str(r.get("priority") or "") == "critical")
    normal_count = sum(1 for r in rows if str(r.get("priority") or "") == "normal")
    journey_count = len(list(core_journeys or []))

    target_min = int(critical_count + journey_count)
    target_recommended = int(max(target_min, critical_count + normal_count))

    resolved_soft_cap = _coerce_positive_int(soft_cap)
    if resolved_soft_cap is not None:
        target_soft_cap = int(max(target_min, min(target_recommended, resolved_soft_cap)))
    else:
        target_soft_cap = None

    target_effective = int(target_soft_cap or target_recommended)
    target_final_generation_limit = int(
        min(target_effective + 10, int(absolute_safety_cap or ABSOLUTE_SAFETY_CAP))
    )
    trim_target = int(min(target_effective, int(absolute_safety_cap or ABSOLUTE_SAFETY_CAP)))

    return {
        "mode": "coverage_driven",
        "critical_count": int(critical_count),
        "normal_count": int(normal_count),
        "target_min": target_min,
        "target_recommended": target_recommended,
        "target_soft_cap": target_soft_cap,
        "target_effective": target_effective,
        "target_final_generation_limit": target_final_generation_limit,
        "trim_target": trim_target,
        "absolute_safety_cap": int(absolute_safety_cap or ABSOLUTE_SAFETY_CAP),
    }


def _build_required_flow_catalog(
    rich_capabilities: list[dict[str, Any]] | None,
    journey_catalog: list[dict[str, Any]],
    *,
    domain: str | None = None,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for idx, cap in enumerate(list(rich_capabilities or [])):
        cap_obj = dict(cap or {})
        cap_name = _capability_name_from_payload(cap_obj, idx=idx)
        if not cap_name:
            continue
        flows, selected_flows, custom_flows = _capability_flows_from_payload(cap_obj)
        if not flows:
            continue
        cap_resolved = resolve_story_journey(
            {
                "journey": cap_name,
                "capability_name": cap_name,
                "selected_flow_refs": flows,
                "title": cap_name,
                "story": " ".join(flows),
            },
            journey_catalog,
            {str(row.get("id") or "") for row in list(journey_catalog or [])},
        )
        capability_journey = str(cap_resolved.resolved_journey or "")
        selected_norms = {_normalize_primary_flow(f) for f in selected_flows}
        for flow in flows:
            flow_norm = _normalize_primary_flow(flow)
            from_selected = flow_norm in selected_norms
            flow_journey = _resolve_flow_journey(
                flow=flow,
                capability_name=cap_name,
                journey_catalog=journey_catalog,
                capability_journey=capability_journey,
                domain=domain,
            )
            rows.append(
                {
                    "flow": flow,
                    "flow_norm": flow_norm,
                    "capability_name": cap_name,
                    "journey": flow_journey,
                    "priority": _flow_priority(flow, from_selected_flows=from_selected, domain=domain),
                }
            )
    dedup: dict[tuple[str, str], dict[str, Any]] = {}
    for row in rows:
        key = (str(row.get("flow_norm") or ""), str(row.get("journey") or ""))
        if key not in dedup:
            dedup[key] = row
            continue
        # Keep stricter priority on collisions: critical > normal > supporting.
        rank = {"critical": 2, "normal": 1, "supporting": 0}
        current = str(dedup[key].get("priority") or "supporting")
        incoming = str(row.get("priority") or "supporting")
        if rank.get(incoming, 0) > rank.get(current, 0):
            dedup[key] = row
    return [dedup[k] for k in sorted(dedup.keys())]


def _flow_coverage_summary(
    stories: list[dict[str, Any]],
    required_flows: list[dict[str, Any]],
    *,
    domain: str | None = None,
) -> dict[str, Any]:
    required_norms = [str(r.get("flow_norm") or "") for r in list(required_flows or []) if str(r.get("flow_norm") or "")]
    if not required_norms:
        return {
            "required_flows": [],
            "covered_flows": [],
            "missing_flows": [],
            "coverage_ratio": 1.0,
            "standalone_coverage_ratio": 1.0,
            "repair_story_count": 0,
            "coverage_by_flow": [],
        }

    covered: set[str] = set()
    standalone: set[str] = set()
    merged: set[str] = set()
    story_rows: list[tuple[set[str], str]] = []
    for story in list(stories or []):
        refs = {_normalize_primary_flow(x) for x in list(story.get("selected_flow_refs") or []) if str(x or "").strip()}
        blob = " ".join(
            [
                str(story.get("title") or ""),
                str(story.get("story") or ""),
                " ".join(str(x or "") for x in list(story.get("flow") or [])),
                " ".join(str(x or "") for x in list(story.get("ac") or [])),
            ]
        ).lower()
        story_rows.append((refs, blob))

    coverage_by_flow: list[dict[str, Any]] = []
    for rec in list(required_flows or []):
        norm = str(rec.get("flow_norm") or "")
        if not norm:
            continue
        flow_text = str(rec.get("flow") or "").lower()
        realized_action = str(
            _realize_flow_phrase(
                str(rec.get("flow") or ""),
                "User",
                str(rec.get("journey") or ""),
                domain=domain,
            ).get("action_phrase")
            or ""
        ).lower()
        semantic_terms = [t for t in {flow_text, realized_action} if t]
        coverage_type = "missing"
        for refs, blob in story_rows:
            has_ref = norm in refs
            has_semantics = any(term in blob for term in semantic_terms)
            if has_ref and has_semantics:
                coverage_type = "standalone_story"
                break
            if has_ref and coverage_type == "missing":
                coverage_type = "merged_reference"
        if coverage_type != "missing":
            covered.add(norm)
        if coverage_type == "standalone_story":
            standalone.add(norm)
        if coverage_type == "merged_reference":
            merged.add(norm)
        coverage_by_flow.append(
            {
                "flow": str(rec.get("flow") or ""),
                "journey": str(rec.get("journey") or ""),
                "priority": str(rec.get("priority") or "supporting"),
                "coverage_type": coverage_type,
            }
        )

    missing_norms = [n for n in required_norms if n not in covered]
    norm_to_flow = {str(r.get("flow_norm") or ""): str(r.get("flow") or "") for r in list(required_flows or [])}
    return {
        "required_flows": [norm_to_flow[n] for n in required_norms if n in norm_to_flow],
        "covered_flows": [norm_to_flow[n] for n in required_norms if n in standalone and n in norm_to_flow],
        "merged_flows": [norm_to_flow[n] for n in required_norms if n in merged and n in norm_to_flow],
        "missing_flows": [norm_to_flow[n] for n in missing_norms if n in norm_to_flow],
        "coverage_ratio": round(float(len(covered)) / float(len(required_norms)), 4),
        "standalone_coverage_ratio": round(float(len(standalone)) / float(len(required_norms)), 4),
        "repair_story_count": 0,
        "coverage_by_flow": coverage_by_flow,
    }


def _complete_missing_flows_with_repair_stories(
    *,
    stories: list[dict[str, Any]],
    required_flows: list[dict[str, Any]],
    allowed_personas: list[str],
    target_story_count: int | None,
    core_journeys: list[str],
    context_pack: dict[str, Any] | None,
    journey_catalog: list[dict[str, Any]] | None = None,
    rich_capabilities: list[dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any], int]:
    out = list(stories or [])
    domain = canonical_ba_domain(str((context_pack or {}).get("domain") or ""))
    must_be_standalone = {_normalize_primary_flow(x) for x in get_must_be_standalone_flows(domain)}
    skip_extraneous_must_standalone = _rich_capabilities_include_declared_flows(rich_capabilities)
    coverage = _flow_coverage_summary(out, required_flows, domain=domain)
    missing = list(coverage.get("missing_flows") or [])

    by_flow = {_normalize_primary_flow(str(r.get("flow") or "")): r for r in list(required_flows or [])}
    missing_records = [
        by_flow.get(_normalize_primary_flow(flow))
        for flow in missing
        if by_flow.get(_normalize_primary_flow(flow))
    ]
    missing_records = [r for r in missing_records if r]
    critical_needing_standalone_norms = {
        _normalize_primary_flow(str(row.get("flow") or ""))
        for row in list(coverage.get("coverage_by_flow") or [])
        if str(row.get("priority") or "supporting") == "critical"
        and str(row.get("coverage_type") or "") != "standalone_story"
        and _normalize_primary_flow(str(row.get("flow") or ""))
    }
    critical_standalone_records = [
        by_flow.get(norm)
        for norm in sorted(critical_needing_standalone_norms)
        if by_flow.get(norm)
    ]
    _must_records_by_norm: dict[str, dict[str, Any]] = {}
    for norm in sorted(
        {
            _normalize_primary_flow(str(row.get("flow") or ""))
            for row in list(coverage.get("coverage_by_flow") or [])
            if _normalize_primary_flow(str(row.get("flow") or "")) in must_be_standalone
            and str(row.get("coverage_type") or "") != "standalone_story"
        }
    ):
        _rec = by_flow.get(norm)
        if _rec:
            _must_records_by_norm[norm] = _rec

    # Enforce domain must-be-standalone policy even when those flows are absent
    # from required_flows (e.g., omitted in rich capability selections).
    _must_flow_text_by_norm = {
        _normalize_primary_flow(str(flow or "")): str(flow or "").strip()
        for flow in list(get_must_be_standalone_flows(domain))
        if str(flow or "").strip()
    }
    _present_flow_refs = {
        _normalize_primary_flow(str(ref or ""))
        for story in list(out or [])
        for ref in list((story or {}).get("selected_flow_refs") or [])
        if str(ref or "").strip()
    }
    if not skip_extraneous_must_standalone:
        for norm in sorted(must_be_standalone):
            if norm in _must_records_by_norm:
                continue
            if norm in _present_flow_refs:
                continue
            flow_text = _must_flow_text_by_norm.get(norm) or norm
            journey = _resolve_flow_journey(
                flow=flow_text,
                capability_name="Mandatory Standalone Flows",
                journey_catalog=list(journey_catalog or []),
                capability_journey=(core_journeys[0] if core_journeys else ""),
                domain=domain,
            )
            if not journey and core_journeys:
                journey = str(core_journeys[0] or "")
            _must_records_by_norm[norm] = {
                "flow": flow_text,
                "flow_norm": norm,
                "capability_name": "Mandatory Standalone Flows",
                "journey": journey,
                "priority": "normal",
            }

    must_standalone_records = [
        _must_records_by_norm[norm]
        for norm in sorted(_must_records_by_norm.keys())
        if _must_records_by_norm.get(norm)
    ]

    if not missing_records and not critical_standalone_records and not must_standalone_records:
        return out, coverage, 0

    prio_rank = {"critical": 0, "normal": 1, "supporting": 2}
    missing_records.sort(
        key=lambda r: (
            prio_rank.get(str(r.get("priority") or "supporting"), 2),
            str(r.get("journey") or ""),
            str(r.get("flow") or ""),
        )
    )

    created = 0
    critical_created = 0
    existing_repair_keys = {
        _story_repair_key(s)
        for s in list(out or [])
        if len([str(x or "").strip() for x in list((s or {}).get("selected_flow_refs") or []) if str(x or "").strip()]) <= 1
    }

    def _make_repair_story(
        *,
        flow_refs: list[str],
        primary: dict[str, Any],
        journey: str,
        force_keep_reason: str | None = None,
    ) -> dict[str, Any]:
        primary_priority = str(primary.get("priority") or "supporting")
        if not flow_refs:
            return {}
        persona = _preferred_persona_for_flow(
            flow_refs=flow_refs,
            allowed_personas=allowed_personas,
            journey=journey,
            domain=domain,
        )
        cap_name = str(primary.get("capability_name") or "").strip()
        realized = _realize_flow_phrase(flow_refs[0], persona, journey, domain=domain)
        repair_story = {
            "id": _stable_story_id("flow", journey, persona, "|".join(_normalize_primary_flow(x) for x in flow_refs)),
            "journey": journey or (core_journeys[0] if core_journeys else "workflow"),
            "persona": persona,
            "title": f"{persona} {realized['business_object']}",
            "story": (
                f"As a {persona}, I want to {realized['action_phrase']}, "
                f"so that {realized['business_value']}."
            ),
            "objective": (
                f"Enable {persona} to {realized['action_phrase']} "
                f"within {cap_name or (journey or 'workflow')} operations."
            ),
            "selected_flow_refs": flow_refs,
            "capability_name": cap_name,
            "primary_action": str(realized["action_phrase"]).split(" ", 1)[0].strip().lower(),
            "business_value": realized["business_value"],
            "flow": [
                f"Open {cap_name or _journey_label(journey)} workspace.",
                f"Perform {flow_refs[0]} with required validations.",
                "Validate outcome and confirm audit record.",
            ],
            "ac": [
                f"{persona} request for {flow_refs[0]} is validated before completion with error feedback on failure.",
                "Only authorized roles can perform this action and unauthorized attempts return 403.",
                "Action writes actor ID, UTC timestamp, and correlation ID to audit log.",
            ],
            "tags": [journey.split("_")[0] if journey else "workflow", "security", "usability"],
            "genericity_flags": ["repair_shell"] if primary_priority != "critical" else [],
        }
        repaired = _repair_story_shape_for_journey(
            repair_story,
            journey=str(repair_story.get("journey") or ""),
            persona=str(repair_story.get("persona") or ""),
            domain=domain,
        )
        return _with_repair_metadata(repaired, force_keep_reason=force_keep_reason)

    # Critical flows must be standalone before any grouped coverage.
    critical_flow_norms_done: set[str] = set()
    for rec in list(critical_standalone_records) + list(must_standalone_records) + [r for r in missing_records if str(r.get("priority") or "supporting") == "critical"]:
        flow = str(rec.get("flow") or "").strip()
        if not flow:
            continue
        flow_norm = _normalize_primary_flow(flow)
        if flow_norm in critical_flow_norms_done:
            continue
        journey = str(rec.get("journey") or "").strip()
        keep_reason = str(rec.get("force_keep_reason") or "").strip().lower()
        if keep_reason not in {"must_standalone", "journey_repair", "flow_repair"}:
            keep_reason = "must_standalone" if flow_norm in must_be_standalone else "flow_repair"
        repaired = _make_repair_story(
            flow_refs=[flow],
            primary=rec,
            journey=journey,
            force_keep_reason=keep_reason,
        )
        if not repaired:
            continue
        repair_key = _story_repair_key(repaired)
        if repair_key in existing_repair_keys:
            continue
        existing_repair_keys.add(repair_key)
        out.append(repaired)
        created += 1
        if str(rec.get("priority") or "supporting") == "critical":
            critical_created += 1
        critical_flow_norms_done.add(flow_norm)

    non_critical = [
        r for r in missing_records
        if str(r.get("priority") or "supporting") != "critical"
    ]
    normal_non_critical = [
        r for r in non_critical
        if str(r.get("priority") or "supporting") == "normal"
    ]
    supporting_non_critical = [
        r for r in non_critical
        if str(r.get("priority") or "supporting") == "supporting"
    ]

    # Normal priority required flows default to standalone repair stories.
    for rec in normal_non_critical:
        flow = str(rec.get("flow") or "").strip()
        journey = str(rec.get("journey") or "").strip()
        if not flow:
            continue
        keep_reason = str(rec.get("force_keep_reason") or "flow_repair").strip().lower()
        if keep_reason not in {"must_standalone", "journey_repair", "flow_repair"}:
            keep_reason = "flow_repair"
        repaired = _make_repair_story(
            flow_refs=[flow],
            primary=rec,
            journey=journey,
            force_keep_reason=keep_reason,
        )
        if not repaired:
            continue
        repair_key = _story_repair_key(repaired)
        if repair_key in existing_repair_keys:
            continue
        existing_repair_keys.add(repair_key)
        out.append(repaired)
        created += 1

    # Supporting flows can be grouped by journey to keep output compact.
    grouped: dict[str, list[dict[str, Any]]] = {}
    for rec in supporting_non_critical:
        journey = str(rec.get("journey") or "").strip()
        grouped.setdefault(journey, []).append(rec)
    for journey, recs in sorted(grouped.items(), key=lambda kv: (kv[0], len(kv[1]))):
        for idx in range(0, len(recs), 3):
            bundled = recs[idx : idx + 3]
            if not bundled:
                continue
            primary = bundled[0]
            flow_refs = [str(r.get("flow") or "").strip() for r in bundled if str(r.get("flow") or "").strip()]
            keep_reason = str(primary.get("force_keep_reason") or "flow_repair").strip().lower()
            if keep_reason not in {"must_standalone", "journey_repair", "flow_repair"}:
                keep_reason = "flow_repair"
            repaired = _make_repair_story(
                flow_refs=flow_refs,
                primary=primary,
                journey=journey,
                force_keep_reason=keep_reason,
            )
            if not repaired:
                continue
            repair_key = _story_repair_key(repaired)
            if repair_key in existing_repair_keys:
                continue
            existing_repair_keys.add(repair_key)
            out.append(repaired)
            created += 1

    coverage = _flow_coverage_summary(out, required_flows, domain=domain)
    coverage["repair_story_count"] = int(created)
    return out, coverage, int(critical_created)


def _count_must_be_standalone_repairs(
    *,
    before: dict[str, Any] | None,
    after: dict[str, Any] | None,
    required_flows: list[dict[str, Any]],
    domain: str,
) -> int:
    must = {_normalize_primary_flow(x) for x in get_must_be_standalone_flows(domain)}
    if not must:
        return 0
    required_norms = {
        _normalize_primary_flow(str(row.get("flow") or ""))
        for row in list(required_flows or [])
        if _normalize_primary_flow(str(row.get("flow") or "")) in must
    }
    if not required_norms:
        return 0

    def _coverage_map(summary: dict[str, Any] | None) -> dict[str, str]:
        out: dict[str, str] = {}
        for row in list((summary or {}).get("coverage_by_flow") or []):
            norm = _normalize_primary_flow(str(row.get("flow") or ""))
            if norm and norm in required_norms:
                out[norm] = str(row.get("coverage_type") or "missing")
        return out

    pre_map = _coverage_map(before)
    post_map = _coverage_map(after)
    repairs = 0
    for norm in sorted(required_norms):
        before_type = pre_map.get(norm, "missing")
        after_type = post_map.get(norm, "missing")
        if before_type != "standalone_story" and after_type == "standalone_story":
            repairs += 1
    return int(repairs)


def _dedupe_title_tokens(tokens: list[str]) -> list[str]:
    cleaned = [str(t or "").strip() for t in list(tokens or []) if str(t or "").strip()]
    if not cleaned:
        return []
    collapsed: list[str] = []
    for tok in cleaned:
        if not collapsed or collapsed[-1].lower() != tok.lower():
            collapsed.append(tok)
    cleaned = collapsed
    for size in range(len(cleaned) // 2, 0, -1):
        if len(cleaned) % size != 0:
            continue
        chunk = cleaned[:size]
        reps = len(cleaned) // size
        if reps > 1 and chunk * reps == cleaned:
            return chunk
    return cleaned


def _strip_persona_mentions(
    text: str,
    personas: list[str],
    *,
    protected_tokens: set[str] | None = None,
) -> str:
    out = str(text or "")
    protected = {str(t or "").strip().lower() for t in list(protected_tokens or set()) if str(t or "").strip()}
    for persona in sorted({str(p).strip() for p in list(personas or []) if str(p).strip()}, key=len, reverse=True):
        persona_tokens = {t.lower() for t in re.findall(r"[A-Za-z0-9]+", persona)}
        if protected and persona_tokens and persona_tokens.issubset(protected):
            continue
        out = re.sub(rf"\b{re.escape(persona)}\b", " ", out, flags=re.IGNORECASE)
    out = re.sub(r"\s+", " ", out).strip()
    return out


def _default_title_action_object(
    story: dict[str, Any],
    *,
    domain: str | None = None,
) -> str:
    primary_flow = str((list(story.get("selected_flow_refs") or []) or [""])[0]).strip()
    if primary_flow:
        actor = str(story.get("persona") or "User").strip() or "User"
        journey = str(story.get("journey") or "workflow")
        return str(_realize_flow_phrase(primary_flow, actor, journey, domain=domain).get("business_object") or primary_flow).strip()
    primary_action = str(story.get("primary_action") or "").strip().lower()
    if primary_action:
        return f"{primary_action} {_journey_label(str(story.get('journey') or 'workflow')).lower()}"
    return f"manage {_journey_label(str(story.get('journey') or 'workflow')).lower()}"


def _sanitize_story_title(
    story: dict[str, Any],
    allowed_personas: list[str],
    *,
    domain: str | None = None,
) -> tuple[dict[str, Any], bool]:
    out = dict(story or {})
    actor = str(out.get("persona") or "User").strip() or "User"
    title = str(out.get("title") or "").strip()
    primary_flow = str((list(out.get("selected_flow_refs") or []) or [""])[0]).strip()
    protected_tokens = {
        t.lower()
        for t in re.findall(r"[A-Za-z0-9]+", f"{primary_flow} {_default_title_action_object(out, domain=domain)}")
    }

    title_rest = title
    if title_rest.lower().startswith(f"{actor.lower()} "):
        title_rest = title_rest[len(actor):].strip()
    title_rest = _strip_persona_mentions(
        title_rest,
        [actor] + list(allowed_personas or []),
        protected_tokens=protected_tokens,
    )
    title_rest = re.sub(rf"\b{re.escape(actor)}\b", " ", title_rest, flags=re.IGNORECASE)
    title_rest = re.sub(r"\s+", " ", title_rest).strip()
    if not title_rest:
        title_rest = _default_title_action_object(out, domain=domain)

    tokens = re.findall(r"[A-Za-z0-9]+", title_rest)
    tokens = _dedupe_title_tokens(tokens)
    persona_tokens: set[str] = set()
    for persona in [actor] + list(allowed_personas or []):
        persona_tokens.update(t.lower() for t in re.findall(r"[A-Za-z0-9]+", str(persona or "")))
    filtered_tokens = [
        t for t in tokens
        if (t.lower() not in persona_tokens) or (t.lower() in protected_tokens)
    ]
    if filtered_tokens:
        tokens = filtered_tokens
    if len(tokens) < 2:
        fallback_tokens = _dedupe_title_tokens(re.findall(r"[A-Za-z0-9]+", _default_title_action_object(out, domain=domain)))
        fallback_tokens = [t for t in fallback_tokens if t.lower() not in persona_tokens] or fallback_tokens
        tokens = fallback_tokens if len(fallback_tokens) >= 2 else (fallback_tokens + [_journey_label(str(out.get("journey") or "workflow")).split(" ")[0]])
    cleaned_rest = " ".join(t.title() for t in tokens if t).strip()
    new_title = f"{actor} {cleaned_rest}".strip()
    if re.match(rf"^\s*{re.escape(actor)}\s+Prescription\s+Prescription\s*$", new_title, flags=re.IGNORECASE):
        new_title = f"{actor} Generate Prescription"
    changed = new_title != title
    out["title"] = new_title
    return out, changed


def _sanitize_story_text_persona(
    story: dict[str, Any],
    *,
    domain: str | None = None,
) -> tuple[dict[str, Any], bool]:
    out = dict(story or {})
    actor = str(out.get("persona") or "User").strip() or "User"
    journey = str(out.get("journey") or "workflow").strip() or "workflow"
    primary_flow = str((list(out.get("selected_flow_refs") or []) or [""])[0]).strip()
    realized = _realize_flow_phrase(primary_flow, actor, journey, domain=domain) if primary_flow else {}
    raw = str(out.get("story") or "").strip()
    m = re.match(r"^\s*As\s+an?\s+([^,]+),\s*I want\s+(.+?),\s*so that\s+(.+?)\.?\s*$", raw, flags=re.IGNORECASE)
    if m:
        goal = str(m.group(2) or "").strip()
        value = str(m.group(3) or "").strip()
        if primary_flow:
            goal_norm = _normalize_primary_flow(goal)
            flow_norm = _normalize_primary_flow(primary_flow)
            if flow_norm and (goal_norm == flow_norm or flow_norm in goal_norm):
                goal = str(realized.get("action_phrase") or goal).strip()
            if not value or any(p in value.lower() for p in GENERIC_VALUE_PATTERNS):
                value = str(
                    out.get("business_value")
                    or realized.get("business_value")
                    or "the workflow remains auditable and operationally reliable"
                ).strip()
    else:
        if primary_flow:
            goal = str(realized.get("action_phrase") or primary_flow).strip()
            value = str(
                out.get("business_value")
                or realized.get("business_value")
                or "the workflow remains auditable and operationally reliable"
            ).strip()
        else:
            goal = f"{str(out.get('primary_action') or 'manage').strip()} {str(out.get('journey') or 'workflow').replace('_', ' ')}"
            value = str(out.get("business_value") or "").strip() or "the workflow remains auditable and operationally reliable"
    if goal.lower().startswith("to "):
        goal = goal[3:].strip()
    new_story = f"As a {actor}, I want to {goal}, so that {value}."
    changed = new_story != raw
    out["story"] = new_story
    return out, changed


def _story_from_capability(
    cap_info: dict[str, Any],
    allowed_personas: list[str],
    *,
    domain: str | None = None,
) -> dict[str, Any]:
    """Generate one deterministic fallback story for an uncovered capability."""
    cap_name: str = str(cap_info.get("cap_name") or "Capability")
    flows: list[str] = list(cap_info.get("flows") or [])
    journey_slug = str(cap_info.get("journey_id") or "").strip()
    if not journey_slug:
        raise ValueError("_story_from_capability requires a canonical journey_id")
    persona: str = _preferred_persona_for_flow(
        flow_refs=flows,
        allowed_personas=allowed_personas,
        journey=journey_slug,
        domain=domain,
    )
    primary_flow: str = flows[0] if flows else cap_name.lower()
    realized = _realize_flow_phrase(primary_flow, persona, journey_slug, domain=domain)
    entity_name = cap_name.replace(" ", "").replace("-", "")
    api_path = "/" + cap_name.lower().replace(" ", "-").replace("_", "-")
    primary_action = str(realized.get("action_phrase") or f"process {primary_flow.lower()}").strip()
    business_object = str(realized.get("business_object") or primary_flow.title()).strip()
    business_value = str(
        realized.get("business_value")
        or f"{cap_name.lower()} operations are completed accurately and are auditable"
    ).strip()

    story_dict = {
        "id": _stable_story_id("capability", cap_name, journey_slug, primary_flow),
        "journey": journey_slug,
        "persona": persona,
        "title": f"{persona} {business_object}",
        "story": (
            f"As a {persona}, I want to {primary_action}, "
            f"so that {business_value}."
        ),
        "objective": (
            f"Enable {persona} to execute {primary_action} as part of "
            f"{cap_name} workflows with full traceability."
        ),
        "flow": [f"Navigate to {cap_name} module."] + [f"Perform {f}." for f in flows[:3]],
        "ac": [
            f"System completes {primary_flow} with a timestamped audit entry.",
            f"Only authorised {persona} roles can initiate {primary_flow}.",
        ],
        "tags": sorted({"usability", "security", journey_slug.split("_")[0]}),
        "entities": sorted({entity_name, "AuditLog", "User"}),
        "trace_hints": {
            "api_hints": [api_path],
            "entity_hints": sorted({entity_name, "AuditLog", "User"}),
            "screen_hints": [f"{cap_name} Screen"],
            "nfr_hint_ids": [],
        },
        "evidence_ids": [],
        "grounding_status": "unverified",
        "selected_flow_refs": flows[:3],
        "capability_name": cap_name,
        "specificity_score": 0.0,
        "genericity_flags": ["repair_shell"],
        "primary_action": primary_action.split(" ", 1)[0].strip().lower() or "process",
        "business_value": business_value,
        "preconditions": [f"{persona} is authenticated with required permissions."],
        "postconditions": [f"{primary_flow.title()} is recorded with audit trail."],
        "linked_nfr_ids": [],
        "links": {"rag_hit_ids": []},
    }
    return story_dict


def _repair_generic_story(story: dict[str, Any]) -> dict[str, Any]:
    """Repair a story whose specificity_score is below threshold.

    Only fires when the story has an anchored capability_name and selected_flow_refs â€”
    in that case we can improve the business_value and ensure trace_hints are non-empty.
    Does NOT change the title (that would require an LLM call); just enriches the
    scorable fields so the story can pass on evidence quality and trace richness.
    """
    story = dict(story)
    cap_name = str(story.get("capability_name") or "")
    flow_refs = list(story.get("selected_flow_refs") or [])
    journey = str(story.get("journey") or "").replace("_", " ").strip().lower() or "workflow"
    primary_action = str(story.get("primary_action") or "").strip().lower() or "manage"

    # Repair business_value if it's a filler phrase.
    bv = str(story.get("business_value") or "")
    if not bv or any(p in bv.lower() for p in GENERIC_VALUE_PATTERNS):
        if flow_refs:
            primary_flow = str(flow_refs[0]).strip().lower()
            if cap_name:
                story["business_value"] = (
                    f"{primary_flow} is completed accurately within {cap_name} "
                    f"with full audit traceability"
                )
            else:
                story["business_value"] = (
                    f"{primary_flow} is completed accurately with full audit traceability"
                )
        else:
            story["business_value"] = (
                f"{primary_action} actions in {journey} are completed accurately with full audit traceability"
            )

    if not cap_name or not flow_refs:
        return story

    # Repair trace_hints if weak.
    th = dict(story.get("trace_hints") or {})
    entity_name = cap_name.replace(" ", "").replace("-", "")
    api_path = "/" + cap_name.lower().replace(" ", "-")
    if not th.get("api_hints"):
        th["api_hints"] = [api_path]
    if not th.get("entity_hints"):
        th["entity_hints"] = [entity_name, "AuditLog"]
    if not th.get("screen_hints"):
        th["screen_hints"] = [f"{cap_name} Screen"]
    story["trace_hints"] = th

    # Repair entities if too few.
    entities = list(story.get("entities") or [])
    if len(entities) < 2:
        entities = sorted(set(entities + [entity_name, "AuditLog"]))
        story["entities"] = entities

    return story


def _polish_af_story(
    story: dict[str, Any],
    *,
    allowed_personas: list[str],
    governance_restricted_prescription_roles: set[str] | None = None,
    domain: str | None = None,
) -> tuple[dict[str, Any], dict[str, int]]:
    out = dict(story or {})
    summary = {
        "titles_repaired": 0,
        "personas_repaired": 0,
        "business_values_repaired": 0,
        "story_texts_repaired": 0,
        "role_language_repairs": 0,
        "flow_phrase_repairs": 0,
        "grammar_repairs": 0,
        "actor_language_repairs": 0,
        "object_placeholder_repairs": 0,
        "story_repairs": 0,
        "objective_repairs": 0,
        "ac_repairs": 0,
        "business_value_repairs": 0,
        "bad_pattern_unrepaired": 0,
        "governance_rewrites": 0,
        "persona_policy_rewrites": 0,
        "ac_actor_rewrites": 0,
        "persona_fullfield_repairs": 0,
    }

    original_persona = str(out.get("persona") or "").strip()
    if allowed_personas and original_persona not in set(allowed_personas):
        journey = str(out.get("journey") or "")
        out["persona"] = _preferred_persona_for_flow(
            flow_refs=list(out.get("selected_flow_refs") or []),
            allowed_personas=allowed_personas,
            journey=journey,
            domain=domain,
        )
        if out["persona"] != original_persona:
            summary["personas_repaired"] = 1

    out, governance_repairs = _enforce_prescription_write_governance(
        out,
        restricted_roles=set(governance_restricted_prescription_roles or set()),
        domain=domain,
    )
    if governance_repairs > 0:
        summary["governance_rewrites"] = int(governance_repairs)

    out, persona_policy_summary = _enforce_flow_persona_policy(
        out,
        allowed_personas=allowed_personas,
        domain=domain,
    )
    summary["persona_policy_rewrites"] = int(persona_policy_summary.get("persona_policy_rewrites") or 0)
    summary["ac_actor_rewrites"] = int(persona_policy_summary.get("ac_actor_rewrites") or 0)
    if summary["persona_policy_rewrites"] > 0:
        summary["personas_repaired"] = 1
        summary["actor_language_repairs"] += int(summary["ac_actor_rewrites"] or 0)

    before_value = str(out.get("business_value") or "")
    out = _repair_generic_story(out)
    after_value = str(out.get("business_value") or "")
    if before_value != after_value:
        summary["business_values_repaired"] = 1

    out, role_repairs = _align_story_role_language(out, allowed_personas)
    if role_repairs > 0:
        summary["role_language_repairs"] = role_repairs
        summary["actor_language_repairs"] += role_repairs

    fullfield_summary, out = _repair_persona_contradictions_all_fields(
        out,
        allowed_personas=allowed_personas,
        domain=domain,
    )
    summary["persona_fullfield_repairs"] = int(fullfield_summary.get("persona_fullfield_repairs") or 0)
    summary["story_repairs"] = int(fullfield_summary.get("story_repairs") or 0)
    summary["objective_repairs"] = int(fullfield_summary.get("objective_repairs") or 0)
    summary["ac_repairs"] = int(fullfield_summary.get("ac_repairs") or 0)
    summary["business_value_repairs"] = int(fullfield_summary.get("business_value_repairs") or 0)
    summary["actor_language_repairs"] += int(fullfield_summary.get("actor_language_repairs") or 0)
    if summary["business_value_repairs"] > 0:
        summary["business_values_repaired"] = 1

    out, object_repairs = _repair_actor_object_placeholders(out, domain=domain)
    if object_repairs > 0:
        summary["object_placeholder_repairs"] = object_repairs

    primary_flow = str((list(out.get("selected_flow_refs") or []) or [""])[0]).strip()
    raw_flow_norm = _normalize_primary_flow(primary_flow)
    before_story_norm = _normalize_key(str(out.get("story") or ""))

    out, title_changed = _sanitize_story_title(out, allowed_personas, domain=domain)
    if title_changed:
        summary["titles_repaired"] = 1

    out, story_changed = _sanitize_story_text_persona(out, domain=domain)
    if story_changed:
        summary["story_texts_repaired"] = 1
    if raw_flow_norm and raw_flow_norm in before_story_norm and raw_flow_norm not in _normalize_key(str(out.get("story") or "")):
        summary["flow_phrase_repairs"] = 1

    out, bad_pattern_repairs, unrepaired_bad_patterns = _repair_bad_text_patterns(out)
    if bad_pattern_repairs > 0:
        summary["grammar_repairs"] += int(bad_pattern_repairs)
    if unrepaired_bad_patterns:
        summary["bad_pattern_unrepaired"] = 1

    summary["grammar_repairs"] = (
        int(summary["grammar_repairs"] or 0)
        + int(summary["titles_repaired"] > 0)
        + int(summary["story_texts_repaired"] > 0)
        + int(summary["flow_phrase_repairs"] > 0)
    )

    return out, summary


_SURGERY_CANONICAL_FLOWS: tuple[str, ...] = (
    "operation theatre scheduling",
    "pre-op checklist completion",
    "post-op monitoring handoff",
    "consultant round notes",
    "inpatient medication administration tracking",
    "inpatient medication tracking",
)


def _infer_surgery_primary_flow(story: dict[str, Any]) -> str:
    refs = [str(x or "").strip() for x in list(story.get("selected_flow_refs") or []) if str(x or "").strip()]
    for ref in refs:
        norm = _normalize_primary_flow(ref)
        if norm in {_normalize_primary_flow(x) for x in _SURGERY_CANONICAL_FLOWS}:
            return ref

    blob = " ".join(
        [
            str(story.get("title") or ""),
            str(story.get("story") or ""),
            str(story.get("objective") or ""),
            " ".join(str(x or "") for x in list(story.get("flow") or [])),
        ]
    ).lower()
    if "pre-op" in blob or "pre op" in blob:
        return "pre-op checklist completion"
    if "post-op" in blob or "post op" in blob or "handoff" in blob:
        return "post-op monitoring handoff"
    if "consultant round" in blob or "round notes" in blob:
        return "consultant round notes"
    if "inpatient medication" in blob or "medication administration" in blob:
        return "inpatient medication administration tracking"
    return "operation theatre scheduling"


def _repair_surgery_story_if_generic(
    story: dict[str, Any],
    *,
    allowed_personas: list[str],
    domain: str | None = None,
) -> tuple[dict[str, Any], int]:
    out = dict(story or {})
    if str(out.get("journey") or "").strip() != "surgery_and_inpatient_care":
        return out, 0

    refs = [str(x or "").strip() for x in list(out.get("selected_flow_refs") or []) if str(x or "").strip()]
    refs_norm = {_normalize_primary_flow(x) for x in refs}
    surgery_norms = {_normalize_primary_flow(x) for x in _SURGERY_CANONICAL_FLOWS}
    blob = " ".join(
        [
            str(out.get("title") or ""),
            str(out.get("story") or ""),
            str(out.get("objective") or ""),
        ]
    ).lower()
    generic_markers = (
        "manage surgery and inpatient care",
        "review surgery and inpatient care",
        "surgery and inpatient care operations",
    )
    should_repair = (
        _detect_generic_story(out)
        or not refs
        or not any(norm in surgery_norms for norm in refs_norm)
        or any(marker in blob for marker in generic_markers)
    )
    if not should_repair:
        return out, 0

    primary_flow = _infer_surgery_primary_flow(out)
    persona = _preferred_persona_for_flow(
        flow_refs=[primary_flow],
        allowed_personas=allowed_personas,
        journey="surgery_and_inpatient_care",
        domain=domain,
    )
    out["selected_flow_refs"] = [primary_flow]
    if not str(out.get("capability_name") or "").strip():
        out["capability_name"] = "Surgery and Inpatient Care"
    out = _repair_story_shape_for_journey(
        out,
        journey="surgery_and_inpatient_care",
        persona=persona,
        domain=domain,
    )
    flags = [str(x or "").strip() for x in list(out.get("genericity_flags") or []) if str(x or "").strip()]
    if "surgery_flow_rewrite" not in {f.lower() for f in flags}:
        flags.append("surgery_flow_rewrite")
    out["genericity_flags"] = sorted(set(flags))
    return out, 1


def _finalize_nfr_cleanup(
    *,
    stories: list[dict[str, Any]],
    derived_nfrs: list[dict[str, Any]] | None,
    allowed_journeys: set[str],
    constraints: list[str] | None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], int, int]:
    clean, routed = separate_nfr_candidates(
        list(stories or []),
        allowed_journeys=set(allowed_journeys or set()),
        constraints=list(constraints or []),
    )
    merged = _merge_dedup_derived_nfrs(derived_nfrs, routed)
    routed_count = int(len(routed))

    leaks: list[dict[str, Any]] = []
    kept: list[dict[str, Any]] = []
    for s in list(clean or []):
        _is_nfr, _ = quarantine_looks_like_nfr_story(
            s,
            allowed_journeys=set(allowed_journeys or set()),
        )
        if _is_nfr:
            leaks.append(dict(s))
            continue
        kept.append(dict(s))
    if leaks:
        routed_count += len(leaks)
        merged = _merge_dedup_derived_nfrs(merged, [convert_story_to_nfr(s) for s in leaks])

    final_nfr_leak_count = 0
    for s in list(kept or []):
        _is_nfr, _ = quarantine_looks_like_nfr_story(
            s,
            allowed_journeys=set(allowed_journeys or set()),
        )
        if _is_nfr:
            final_nfr_leak_count += 1
    return kept, merged, int(routed_count), int(final_nfr_leak_count)


def _flow_journey_for_coherence(
    *,
    flow: str,
    required_by_norm: dict[str, dict[str, Any]],
    domain: str | None = None,
) -> str:
    norm = _normalize_primary_flow(str(flow or ""))
    if not norm:
        return ""
    canon_domain = canonical_ba_domain(domain)
    override = get_flow_journey_override(canon_domain, norm) or get_flow_journey_override(canon_domain, str(flow or ""))
    if str(override or "").strip():
        return str(override).strip()
    rec = dict(required_by_norm.get(norm) or {})
    return str(rec.get("journey") or "").strip()


def _story_flow_coherence_shape(
    *,
    story: dict[str, Any],
    required_by_norm: dict[str, dict[str, Any]],
    domain: str | None = None,
) -> tuple[bool, dict[str, str]]:
    refs = [str(x or "").strip() for x in list((story or {}).get("selected_flow_refs") or []) if str(x or "").strip()]
    if len(refs) <= 1:
        return False, {}
    mapping: dict[str, str] = {}
    for ref in refs:
        mapping[ref] = _flow_journey_for_coherence(flow=ref, required_by_norm=required_by_norm, domain=domain)
    journeys = {j for j in mapping.values() if str(j).strip()}
    return len(journeys) > 1, mapping


def _flow_coherence_guard(
    *,
    stories: list[dict[str, Any]],
    required_flows: list[dict[str, Any]],
    allowed_personas: list[str],
    domain: str | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, int], list[dict[str, str]]]:
    canon_domain = canonical_ba_domain(domain)
    required_by_norm: dict[str, dict[str, Any]] = {
        _normalize_primary_flow(str(rec.get("flow") or "")): dict(rec)
        for rec in list(required_flows or [])
        if _normalize_primary_flow(str(rec.get("flow") or ""))
    }
    must_norms = {_normalize_primary_flow(str(x or "")) for x in list(get_must_be_standalone_flows(canon_domain))}
    critical_norms = {
        _normalize_primary_flow(str(rec.get("flow") or ""))
        for rec in list(required_flows or [])
        if str(rec.get("priority") or "supporting") == "critical"
    }
    flow_backlog: list[dict[str, Any]] = []
    dropped_records: list[dict[str, str]] = []
    out: list[dict[str, Any]] = []
    summary = {
        "checked": 0,
        "repaired": 0,
        "dropped": 0,
        "split_created": 0,
    }

    for raw_story in list(stories or []):
        story = dict(raw_story or {})
        refs = [str(x or "").strip() for x in list(story.get("selected_flow_refs") or []) if str(x or "").strip()]
        summary["checked"] += 1
        incoherent, mapping = _story_flow_coherence_shape(
            story=story,
            required_by_norm=required_by_norm,
            domain=canon_domain,
        )
        if not incoherent:
            out.append(story)
            continue

        summary["repaired"] += 1
        journey = str(story.get("journey") or "").strip()
        dominant_ref = ""
        for ref in refs:
            if str(mapping.get(ref) or "").strip() == journey:
                dominant_ref = ref
                break
        if not dominant_ref and refs:
            dominant_ref = refs[0]
        if not dominant_ref:
            if _is_force_keep_story(story):
                repaired_force = _repair_story_shape_for_journey(
                    story,
                    journey=journey or str((refs[0] if refs else "")),
                    persona=str(story.get("persona") or ""),
                    domain=canon_domain,
                )
                out.append(_with_repair_metadata(repaired_force))
                continue
            drop_rec = {
                "id": str(story.get("id") or ""),
                "title": str(story.get("title") or ""),
                "story": str(story.get("story") or ""),
            }
            dropped_records.append(drop_rec)
            summary["dropped"] += 1
            logger.warning(
                "[BA][FLOW_COHERENCE_DROP] id=%s title=%s reason=no_dominant_flow",
                drop_rec["id"] or "-",
                drop_rec["title"] or "-",
            )
            continue

        dominant_norm = _normalize_primary_flow(dominant_ref)
        dominant_journey = str(mapping.get(dominant_ref) or journey or "").strip()
        dominant_persona = _preferred_persona_for_flow(
            flow_refs=[dominant_ref],
            allowed_personas=allowed_personas,
            journey=dominant_journey,
            domain=canon_domain,
        )
        main_candidate = dict(story)
        main_candidate["selected_flow_refs"] = [dominant_ref]
        main_candidate = _repair_story_shape_for_journey(
            main_candidate,
            journey=dominant_journey,
            persona=dominant_persona,
            domain=canon_domain,
        )
        still_incoherent, _ = _story_flow_coherence_shape(
            story=main_candidate,
            required_by_norm=required_by_norm,
            domain=canon_domain,
        )
        if still_incoherent:
            if _is_force_keep_story(story):
                out.append(_with_repair_metadata(main_candidate))
                continue
            drop_rec = {
                "id": str(story.get("id") or ""),
                "title": str(story.get("title") or ""),
                "story": str(story.get("story") or ""),
            }
            dropped_records.append(drop_rec)
            summary["dropped"] += 1
            logger.warning(
                "[BA][FLOW_COHERENCE_DROP] id=%s title=%s reason=unrepaired_primary",
                drop_rec["id"] or "-",
                drop_rec["title"] or "-",
            )
            continue
        out.append(_with_repair_metadata(main_candidate))

        for extra_ref in refs:
            extra_norm = _normalize_primary_flow(extra_ref)
            if not extra_norm or extra_norm == dominant_norm:
                continue
            rec = dict(required_by_norm.get(extra_norm) or {})
            if not rec:
                rec = {
                    "flow": str(extra_ref),
                    "flow_norm": extra_norm,
                    "journey": str(mapping.get(extra_ref) or dominant_journey),
                    "priority": "normal",
                    "capability_name": str(story.get("capability_name") or ""),
                }
            if extra_norm in critical_norms or extra_norm in must_norms:
                split_persona = _preferred_persona_for_flow(
                    flow_refs=[str(rec.get("flow") or extra_ref)],
                    allowed_personas=allowed_personas,
                    journey=str(rec.get("journey") or ""),
                    domain=canon_domain,
                )
                split_story = dict(story)
                split_story["selected_flow_refs"] = [str(rec.get("flow") or extra_ref)]
                split_story = _repair_story_shape_for_journey(
                    split_story,
                    journey=str(rec.get("journey") or ""),
                    persona=split_persona,
                    domain=canon_domain,
                )
                split_reason = "must_standalone" if extra_norm in must_norms else "flow_repair"
                split_story = _with_repair_metadata(split_story, force_keep_reason=split_reason)
                split_incoherent, _ = _story_flow_coherence_shape(
                    story=split_story,
                    required_by_norm=required_by_norm,
                    domain=canon_domain,
                )
                if split_incoherent:
                    if _is_force_keep_story(split_story):
                        out.append(split_story)
                        continue
                    drop_rec = {
                        "id": str(split_story.get("id") or ""),
                        "title": str(split_story.get("title") or ""),
                        "story": str(split_story.get("story") or ""),
                    }
                    dropped_records.append(drop_rec)
                    summary["dropped"] += 1
                    logger.warning(
                        "[BA][FLOW_COHERENCE_DROP] id=%s title=%s reason=unrepaired_split",
                        drop_rec["id"] or "-",
                        drop_rec["title"] or "-",
                    )
                else:
                    out.append(split_story)
                    summary["split_created"] += 1
            else:
                flow_backlog.append(rec)

    return out, flow_backlog, summary, dropped_records


def _terminal_af_cleanup(
    *,
    stories: list[dict[str, Any]],
    derived_nfrs: list[dict[str, Any]] | None,
    story_polish_summary: dict[str, int],
    required_flows: list[dict[str, Any]],
    flow_coverage_pre: dict[str, Any] | None,
    flow_repair_story_count: int,
    allowed_personas: list[str],
    core_journeys: list[str],
    context_pack: dict[str, Any] | None,
    journey_catalog: list[dict[str, Any]] | None,
    af_constraints: list[str] | None,
    governance_restricted_roles: set[str] | None,
    domain: str | None = None,
    rich_capabilities: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    canon_domain = canonical_ba_domain(domain)
    skip_domain_must_standalone = _rich_capabilities_include_declared_flows(rich_capabilities)
    current_stories = list(stories or [])
    current_derived = list(derived_nfrs or [])
    summary = dict(story_polish_summary or {})
    dropped_malformed: list[dict[str, str]] = []
    dropped_coherence: list[dict[str, str]] = []
    injected_journeys_count = 0
    injected_flows_count = 0
    final_journey_override_rewrites = 0
    final_journey_contract_errors: list[str] = []
    final_journey_contract_repairs: list[str] = []
    final_journey_contract_replacements: list[str] = []
    final_journey_contract_debug: list[dict[str, Any]] = []
    missing_journeys_after_cleanup: list[str] = []
    missing_flows_after_cleanup: list[str] = []

    # 1) NFR routing first.
    current_stories, routed_early, routed_early_count = _route_nfr_stories(current_stories)
    current_derived = _merge_dedup_derived_nfrs(current_derived, routed_early)
    summary["nfr_routed_count"] = int(summary.get("nfr_routed_count") or 0) + int(routed_early_count or 0)
    current_stories, late_derived = separate_nfr_candidates(
        current_stories,
        allowed_journeys=set(core_journeys or []),
        constraints=list(af_constraints or []),
    )
    if late_derived:
        current_derived = _merge_dedup_derived_nfrs(current_derived, late_derived)
        summary["nfr_late_separations"] = int(summary.get("nfr_late_separations") or 0) + len(late_derived)
    current_stories, current_derived, final_routed_count, final_nfr_leak_count = _finalize_nfr_cleanup(
        stories=current_stories,
        derived_nfrs=current_derived,
        allowed_journeys=set(core_journeys or []),
        constraints=list(af_constraints or []),
    )
    summary["final_nfr_routed_count"] = int(final_routed_count or 0)
    summary["final_nfr_leak_count"] = int(final_nfr_leak_count or 0)

    # 2) Malformed repair/router.
    current_stories, routed_unstable, dropped_unstable_count = _drop_or_route_unstable_stories(
        current_stories,
        allowed_personas=allowed_personas,
        domain=canon_domain,
        dropped_records=dropped_malformed,
    )
    current_derived = _merge_dedup_derived_nfrs(current_derived, routed_unstable)
    summary["malformed_story_dropped_count"] = int(summary.get("malformed_story_dropped_count") or 0) + int(dropped_unstable_count or 0)

    # 3) Flow-coherence repair/split.
    current_stories, coherence_backlog, flow_coherence_summary, dropped_coherence = _flow_coherence_guard(
        stories=current_stories,
        required_flows=required_flows,
        allowed_personas=allowed_personas,
        domain=canon_domain,
    )

    # 4) Recompute post-cleanup truth (coverage + journeys).
    coverage_after_cleanup = _flow_coverage_summary(current_stories, required_flows, domain=canon_domain)
    final_journeys_after_cleanup = sorted(
        {
            str(s.get("journey") or "").strip()
            for s in list(current_stories or [])
            if str(s.get("journey") or "").strip()
        }
    )
    missing_journeys_after_cleanup = [j for j in list(core_journeys or []) if j not in set(final_journeys_after_cleanup)]
    missing_flows_after_cleanup = list(coverage_after_cleanup.get("missing_flows") or [])
    missing_flow_norms_after_cleanup = {
        _normalize_primary_flow(str(x or ""))
        for x in list(missing_flows_after_cleanup or [])
        if str(x or "").strip()
    }

    by_flow_norm: dict[str, dict[str, Any]] = {
        _normalize_primary_flow(str(rec.get("flow") or "")): dict(rec)
        for rec in list(required_flows or [])
        if _normalize_primary_flow(str(rec.get("flow") or ""))
    }
    must_norms = {
        _normalize_primary_flow(str(x or ""))
        for x in list(get_must_be_standalone_flows(canon_domain))
        if str(x or "").strip()
    }

    # 5) Journey injection (missing journeys only): deterministic representative flow selection.
    inject_required: list[dict[str, Any]] = []
    inject_seen: set[tuple[str, str]] = set()

    def _queue_repair_record(row: dict[str, Any], reason: str) -> None:
        flow_norm = _normalize_primary_flow(str(row.get("flow") or ""))
        journey = str(row.get("journey") or "").strip()
        if not flow_norm or not journey:
            return
        key = (flow_norm, journey)
        if key in inject_seen:
            return
        inject_seen.add(key)
        rec = dict(row)
        rec["force_keep_reason"] = reason
        inject_required.append(rec)

    for journey in list(missing_journeys_after_cleanup or []):
        rep = _pick_representative_flow_for_journey(
            journey=journey,
            required_flows=required_flows,
            missing_flow_norms=missing_flow_norms_after_cleanup,
        )
        if rep:
            _queue_repair_record(rep, "journey_repair")

    # 6) Scoped flow injection:
    # always enforce critical and must-standalone; normal flows only from missing-journey representatives.
    for row in list(coverage_after_cleanup.get("coverage_by_flow") or []):
        flow = str(row.get("flow") or "").strip()
        if not flow:
            continue
        flow_norm = _normalize_primary_flow(flow)
        cov_type = str(row.get("coverage_type") or "")
        priority = str(row.get("priority") or "supporting")
        base = dict(by_flow_norm.get(flow_norm) or {})
        if not base:
            continue
        if priority == "critical" and cov_type != "standalone_story":
            _queue_repair_record(base, "flow_repair")
        if flow_norm in must_norms and cov_type != "standalone_story" and not skip_domain_must_standalone:
            _queue_repair_record(base, "must_standalone")
    for rec in list(coherence_backlog or []):
        flow_norm = _normalize_primary_flow(str(rec.get("flow") or ""))
        if not flow_norm:
            continue
        if flow_norm in must_norms and not skip_domain_must_standalone:
            _queue_repair_record(rec, "must_standalone")
        elif str(rec.get("priority") or "supporting") == "critical":
            _queue_repair_record(rec, "flow_repair")

    # Hospital portal-read flows are required completeness signals in practice.
    if canon_domain == "hospital":
        always_include_norms = {
            _normalize_primary_flow("view lab reports"),
            _normalize_primary_flow("view prescriptions"),
        }
        for norm in sorted(always_include_norms):
            if not norm or norm not in missing_flow_norms_after_cleanup:
                continue
            row = by_flow_norm.get(norm)
            if row:
                _queue_repair_record(row, "flow_repair")

    pre_inject_len = len(current_stories)
    if inject_required:
        current_stories, _injection_coverage, post_trim_created = _complete_missing_flows_with_repair_stories(
            stories=current_stories,
            required_flows=inject_required,
            allowed_personas=allowed_personas,
            target_story_count=None,
            core_journeys=core_journeys,
            context_pack=context_pack,
            journey_catalog=journey_catalog,
            rich_capabilities=rich_capabilities,
        )
        flow_repair_story_count = int(flow_repair_story_count or 0) + int(post_trim_created or 0)

    injected_slice = [dict(s) for s in list(current_stories or [])[pre_inject_len:]]
    injected_flows_count = len(injected_slice)
    injected_journeys_count = len(
        {
            str(s.get("journey") or "").strip()
            for s in list(injected_slice or [])
            if _story_force_keep_reason(s) == "journey_repair"
            and str(s.get("journey") or "").strip()
        }
    )

    # 7) Persona/journey validation for injected stories only.
    if injected_slice:
        validated_injected: list[dict[str, Any]] = []
        for row in list(injected_slice or []):
            fixed, polish_delta = _polish_af_story(
                row,
                allowed_personas=allowed_personas,
                governance_restricted_prescription_roles=set(governance_restricted_roles or set()),
                domain=canon_domain,
            )
            fixed = _with_repair_metadata(fixed, force_keep_reason=_story_force_keep_reason(row))
            validated_injected.append(fixed)
            for key in list(summary.keys()):
                if key in polish_delta:
                    summary[key] = int(summary.get(key) or 0) + int(polish_delta.get(key) or 0)
        validated_injected, _inj_override_rewrites = _rebind_story_journeys_from_flow_overrides(
            validated_injected,
            allowed_personas=allowed_personas,
            domain=canon_domain,
        )
        final_journey_override_rewrites += int(_inj_override_rewrites or 0)
        (
            validated_injected,
            _inj_contract_errors,
            _inj_contract_repairs,
            _inj_contract_replacements,
            _inj_contract_debug,
        ) = _finalize_af_journey_contract(
            stories=validated_injected,
            core_journeys=core_journeys,
            journey_catalog=journey_catalog,
            allowed_personas=allowed_personas,
            domain=canon_domain,
        )
        final_journey_contract_errors.extend(list(_inj_contract_errors or []))
        final_journey_contract_repairs.extend(list(_inj_contract_repairs or []))
        final_journey_contract_replacements.extend(list(_inj_contract_replacements or []))
        final_journey_contract_debug.extend(list(_inj_contract_debug or []))
        current_stories = list(current_stories or [])[:pre_inject_len] + validated_injected

    # 8) Final dedup (force-keep aware).
    current_stories, final_duplicate_summary = _collapse_duplicate_stories(current_stories)

    # 9) Final hard checks and diagnostics.
    current_stories, terminal_derived, terminal_routed_count = _route_nfr_stories(current_stories)
    current_derived = _merge_dedup_derived_nfrs(current_derived, terminal_derived)
    summary["final_nfr_routed_count"] = int(summary.get("final_nfr_routed_count") or 0) + int(terminal_routed_count or 0)
    current_stories, current_derived, terminal_final_routed, terminal_leak_count = _finalize_nfr_cleanup(
        stories=current_stories,
        derived_nfrs=current_derived,
        allowed_journeys=set(core_journeys or []),
        constraints=list(af_constraints or []),
    )
    summary["final_nfr_routed_count"] = int(summary.get("final_nfr_routed_count") or 0) + int(terminal_final_routed or 0)
    summary["final_nfr_leak_count"] = int(terminal_leak_count or 0)

    flow_coverage_post = _flow_coverage_summary(current_stories, required_flows, domain=canon_domain)
    flow_coverage_post["repair_story_count"] = int(flow_repair_story_count or 0)
    summary["must_be_standalone_repairs"] = _count_must_be_standalone_repairs(
        before=flow_coverage_pre,
        after=flow_coverage_post,
        required_flows=required_flows,
        domain=canon_domain,
    )
    flow_stability_summary = _build_flow_stability_summary(
        required_flows=required_flows,
        coverage=flow_coverage_post,
    )
    final_journeys = sorted(
        {
            str(s.get("journey") or "").strip()
            for s in list(current_stories or [])
            if str(s.get("journey") or "").strip()
        }
    )
    critical_missing_final = list(flow_stability_summary.get("critical_missing") or [])
    final_hard_pass = _evaluate_af_final_hard_pass(
        core_journeys=core_journeys,
        final_journeys=final_journeys,
        critical_missing_flows=critical_missing_final,
        final_story_count=len(list(current_stories or [])),
        flow_stability_summary=flow_stability_summary,
        story_polish_summary=summary,
        dropped_malformed_stories=dropped_malformed + dropped_coherence,
    )

    return {
        "stories": current_stories,
        "derived_nfrs": current_derived,
        "story_polish_summary": summary,
        "flow_coverage_post": flow_coverage_post,
        "flow_stability_summary": flow_stability_summary,
        "final_hard_pass": final_hard_pass,
        "dropped_malformed_stories": dropped_malformed + dropped_coherence,
        "flow_coherence_summary": flow_coherence_summary,
        "flow_repair_story_count": int(flow_repair_story_count or 0),
        "duplicate_summary": final_duplicate_summary,
        "journey_override_rewrites": int(final_journey_override_rewrites or 0),
        "journey_contract_errors": list(final_journey_contract_errors or []),
        "journey_contract_repairs": list(final_journey_contract_repairs or []),
        "journey_contract_replacements": list(final_journey_contract_replacements or []),
        "journey_contract_debug": list(final_journey_contract_debug or []),
        "missing_journeys_after_cleanup": list(missing_journeys_after_cleanup or []),
        "missing_journeys_after_cleanup_count": int(len(list(missing_journeys_after_cleanup or []))),
        "missing_flows_after_cleanup": list(missing_flows_after_cleanup or []),
        "missing_flows_after_cleanup_count": int(len(list(missing_flows_after_cleanup or []))),
        "injected_journeys_count": int(injected_journeys_count or 0),
        "injected_flows_count": int(injected_flows_count or 0),
        "force_keep_counts": _force_keep_counts(current_stories),
    }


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
    _core_journeys: list[str] = list((context_pack or {}).get("core_journeys") or [])
    canon_domain = canonical_ba_domain(
        (context_pack or {}).get("domain")
        or (domain_pack or {}).get("domain_id")
        or (domain_pack or {}).get("domain")
        or brief_d.get("domain_hint")
    )
    _governance_restricted_roles = _extract_prescription_write_restricted_roles(
        agent_kit,
        domain=canon_domain,
    )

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
        _mock_res = await agent.run(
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
        _mock_out = _mock_res.output
        _mock_stories: list[dict[str, Any]] = []
        if isinstance(_mock_out, dict):
            _mock_stories = list((_mock_out.get("stories") or []))
        elif isinstance(_mock_out, list):
            _mock_stories = list(_mock_out)
        _mock_constraints = list((context_pack or {}).get("constraints") or [])
        if not _mock_constraints:
            _mock_constraints = list((brief_d.get("constraints") if isinstance(brief_d.get("constraints"), list) else None) or [])
        _mock_stories, _mock_derived = separate_nfr_candidates(
            _mock_stories,
            allowed_journeys=set(_core_journeys or []),
            constraints=_mock_constraints,
        )
        _mock_allowed_personas: list[str] = list(dict.fromkeys(
            [p for p in list((context_pack or {}).get("key_personas") or []) if p]
            + [r for r in (rich_roles or []) if r]
            + [r for r in _roles_from_agent_kit(agent_kit) if r]
        ))
        _mock_stories, _mock_journey_errors, _mock_journey_repairs, _mock_journey_replacements, _mock_journey_debug = (
            _finalize_af_journey_contract(
                stories=_mock_stories,
                core_journeys=_core_journeys,
                journey_catalog=build_ba_journey_catalog(context_pack, rich_capabilities),
                allowed_personas=_mock_allowed_personas,
                domain=canon_domain,
            )
        )
        _mock_story_polish_summary = {
            "titles_repaired": 0,
            "personas_repaired": 0,
            "business_values_repaired": 0,
            "story_texts_repaired": 0,
            "role_language_repairs": 0,
            "flow_phrase_repairs": 0,
            "grammar_repairs": 0,
            "actor_language_repairs": 0,
            "object_placeholder_repairs": 0,
            "story_repairs": 0,
            "objective_repairs": 0,
            "ac_repairs": 0,
            "business_value_repairs": 0,
            "bad_pattern_unrepaired": 0,
            "governance_rewrites": 0,
            "persona_policy_rewrites": 0,
            "ac_actor_rewrites": 0,
            "persona_fullfield_repairs": 0,
            "nfr_routed_count": 0,
            "nfr_late_separations": 0,
            "malformed_story_dropped_count": 0,
            "must_be_standalone_repairs": 0,
            "journey_override_rewrites": 0,
        }
        _mock_polished: list[dict[str, Any]] = []
        for _s in list(_mock_stories or []):
            _p, _sum = _polish_af_story(
                _s,
                allowed_personas=_mock_allowed_personas,
                governance_restricted_prescription_roles=_governance_restricted_roles,
                domain=canon_domain,
            )
            _mock_polished.append(_p)
            for _k in list(_mock_story_polish_summary.keys()):
                _mock_story_polish_summary[_k] += int(_sum.get(_k) or 0)
        _mock_stories = _mock_polished
        return AgentResult(
            output={
                "stories": _mock_stories,
                "derived_nfrs": _mock_derived,
                "af_status": {
                    "mode": "mock",
                    "coverage_passed": True,
                    "quality_passed": True,
                    "fallback_applied": False,
                    "fallback_reason": None,
                    "story_target_mode": "coverage_driven",
                    "story_target_min": 0,
                    "story_target_recommended": 0,
                    "story_soft_cap": _coerce_positive_int(max_stories if max_stories is not None else brief_d.get("max_stories")),
                    "story_final_count": len(_mock_stories),
                    "story_absolute_safety_cap": ABSOLUTE_SAFETY_CAP,
                    "quality_signals": {},
                    "quality_score": 1.0,
                    "critical_failures": [],
                    "soft_penalty": 0,
                    "journey_contract_errors": _mock_journey_errors,
                    "journey_contract_repairs": _mock_journey_repairs,
                    "journey_contract_replacements": _mock_journey_replacements,
                    "journey_contract_debug": _mock_journey_debug,
                    "flow_coverage_summary": {
                        "required_flows": [],
                        "covered_flows": [],
                        "missing_flows": [],
                        "coverage_ratio": 1.0,
                        "repair_story_count": 0,
                    },
                    "story_grammar_summary": {
                        "grammar_repairs": 0,
                        "role_language_repairs": 0,
                        "flow_phrase_repairs": 0,
                    },
                    "story_semantic_repair_summary": {
                        "actor_language_repairs": int(_mock_story_polish_summary.get("actor_language_repairs") or 0),
                        "object_placeholder_repairs": int(_mock_story_polish_summary.get("object_placeholder_repairs") or 0),
                        "flow_phrase_repairs": int(_mock_story_polish_summary.get("flow_phrase_repairs") or 0),
                        "critical_flow_story_repairs": 0,
                    },
                    "story_polish_summary": _mock_story_polish_summary,
                    "flow_coherence_summary": {"checked": 0, "repaired": 0, "dropped": 0, "split_created": 0},
                    "missing_journeys_after_cleanup": [],
                    "missing_journeys_after_cleanup_count": 0,
                    "missing_flows_after_cleanup": [],
                    "missing_flows_after_cleanup_count": 0,
                    "injected_journeys_count": 0,
                    "injected_flows_count": 0,
                    "force_keep_counts": {"must_standalone": 0, "journey_repair": 0, "flow_repair": 0},
                    "ba_af_duplicate_summary": {
                        "duplicates_found": 0,
                        "duplicates_collapsed": 0,
                        "duplicate_groups": [],
                    },
                    "ba_af_flow_stability_summary": {
                        "critical_required": [],
                        "critical_missing": [],
                        "critical_standalone": [],
                        "normal_merged": [],
                    },
                    "ba_af_semantic_repair_summary": {
                        "story_repairs": int(_mock_story_polish_summary.get("story_repairs") or 0),
                        "objective_repairs": int(_mock_story_polish_summary.get("objective_repairs") or 0),
                        "ac_repairs": int(_mock_story_polish_summary.get("ac_repairs") or 0),
                        "business_value_repairs": int(_mock_story_polish_summary.get("business_value_repairs") or 0),
                        "grammar_repairs": int(_mock_story_polish_summary.get("grammar_repairs") or 0),
                    },
                },
            },
            usage=_mock_res.usage,
            raw=_mock_res.raw,
        )

    # ?? Phase E path: run_with_schema ????????????????????????????????????????????
    _schema_json = json.dumps(StoriesBundle.model_json_schema(), ensure_ascii=False)

    # ?? Coverage contract ??????????????????????????????????????????????????????
    _personas: list[str] = list((context_pack or {}).get("key_personas") or [])
    _rag_ids: list[str] = [str(h.get("id")) for h in (rag_hits or []) if h.get("id")]
    _rag_hits = list(rag_hits or [])
    _journey_catalog = build_ba_journey_catalog(context_pack, rich_capabilities)
    _required_flows = _build_required_flow_catalog(
        rich_capabilities,
        _journey_catalog,
        domain=canon_domain,
    )
    _soft_cap = _coerce_positive_int(max_stories if max_stories is not None else brief_d.get("max_stories"))
    _story_target_meta = _coverage_target(
        _required_flows,
        _core_journeys,
        soft_cap=_soft_cap,
        absolute_safety_cap=ABSOLUTE_SAFETY_CAP,
    )
    _stories_per_flow = _ba_stories_per_flow()
    _flow_target_meta = _story_target_from_flows(
        required_flow_count=len(list(_required_flows or [])),
        persona_count=len(_personas),
        max_stories=_soft_cap,
        stories_per_flow=_stories_per_flow,
        absolute_safety_cap=ABSOLUTE_SAFETY_CAP,
    )
    _story_target_meta["target_min"] = max(
        int(_story_target_meta.get("target_min") or 0),
        int(_flow_target_meta.get("target_min") or 0),
    )
    _story_target_meta["target_recommended"] = max(
        int(_story_target_meta.get("target_recommended") or 0),
        int(_flow_target_meta.get("target_recommended") or 0),
    )
    _story_target_meta["target_final_generation_limit"] = max(
        int(_story_target_meta.get("target_final_generation_limit") or 0),
        int(_flow_target_meta.get("target_final_generation_limit") or 0),
    )
    _n_journeys = max(len(_core_journeys), 6)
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
            "story_target_mode": _story_target_meta.get("mode"),
            "required_flow_count": int(_flow_target_meta.get("required_flow_count") or 0),
            "stories_per_flow": int(_flow_target_meta.get("stories_per_flow") or 1),
            "story_target_min": int(_story_target_meta.get("target_min") or 0),
            "story_target_recommended": int(_story_target_meta.get("target_recommended") or 0),
            "story_soft_cap": _story_target_meta.get("target_soft_cap"),
            "story_target_generation_limit": int(_story_target_meta.get("target_final_generation_limit") or 0),
        },
        node_id=node_id,
    )

    _required_journeys_block = "\n".join(f"- {j}" for j in _core_journeys)
    _journey_catalog_block = "\n".join(
        (
            f"- {row.get('id')}: labels={list(row.get('labels') or [])[:4]}; "
            f"flows={list(row.get('flows') or [])[:4]}"
        )
        for row in _journey_catalog
    )
    _evidence_prompt_block = _evidence_block(_rag_hits, limit=12)

    instructions = (
        "You are the Business Analyst for a requirements engineering pipeline.\n\n"
        "## OUTPUT RULES\n"
        "Return ONLY valid JSON matching this exact JSON Schema. No prose, no markdown, no code fences.\n"
        f"Schema: {_schema_json}\n\n"
        "## COVERAGE CONTRACT (MANDATORY - failure = invalid output)\n"
        + (
            "1. Generate flow-driven stories. Minimum story count = required_flow_count × stories_per_flow when required flows are listed.\n"
            if len(_required_flows)
            else "1. Generate coverage-driven stories when no enumerated required flows are available.\n"
        )
        + f"2. Every story MUST have a 'journey' field set to one of the canonical journey IDs below.\n"
        + (
            "3. Use the journey assigned to each required flow. Do not force distribution across default domain journeys.\n"
            if len(_required_flows)
            else f"3. Distribute stories ACROSS ALL {_n_journeys} journeys - at most 3 stories per journey.\n"
        )
        + f"4. Cover all required flows and keep all critical flows as standalone stories. Required flow count={len(_required_flows)}; stories per flow target={_stories_per_flow}.\n"
        + f"5. Keep story count under safety limit {_story_target_meta['target_final_generation_limit']}.\n"
        + "6. Prefer personas that credibly own each flow (clinical fit over variety); do not rotate roles just to use every persona.\n"
        + "7. In rich flow mode, selected_flow_refs MUST contain exactly one flow (list length 1). Do not merge flows.\n"
        + "8. Do not merge unrelated flows into one story; use separate stories per flow.\n"
        + "9. NEVER use domain_pack.journey ('labs' etc.) as the sole journey - use context_pack.core_journeys.\n"
        + "10. The `persona` field MUST exactly match the role in 'As a <persona>, I want...' in the `story` field.\n"
        + "   e.g. story='As a Lab Technician, I want...' -> persona='Lab Technician' (not 'Doctor' or 'User').\n\n"
        + "11. Add at least one explicit quality tag per story when applicable: performance, availability, reliability, security, usability, scalability.\n"
        + "12. Capability edge_cases must be represented in Acceptance Criteria for at least one story per selected flow.\n\n"
        + "## REQUIRED JOURNEY COVERAGE (MANDATORY)\n"
        + "You must produce at least one story for each required journey listed below.\n"
        + "Do not omit any journey.\n"
        + "Required journeys:\n"
        + f"{_required_journeys_block}\n\n"
        + "## CANONICAL JOURNEY CATALOG\n"
        + "The 'journey' field must be exactly one catalog id below. "
        + "Do NOT create new journey names, do NOT use '<capability>_management', "
        + "and do NOT use capability/module labels as journeys. "
        + "Capability/module labels belong in capability_name, never in journey.\n"
        + f"{_journey_catalog_block}\n\n"
        + "## EVIDENCE GROUNDING CONTRACT (MANDATORY)\n"
        + "Every story must visibly align to at least one retrieved evidence item.\n"
        + "Reuse domain terminology from evidence where appropriate.\n"
        + "Each story must include 1-3 evidence_ids via links.rag_hit_ids.\n"
        + "If no evidence supports a story, do not generate that story.\n\n"
        + f"{_evidence_prompt_block}\n\n"
        + "## STORY QUALITY CONTRACT (MANDATORY)\n"
        + "1. Title format: '<Persona> <Business Action> <Business Object>' (non-generic, no placeholders).\n"
        + "2. Story format: 'As a <persona>, I want <concrete action>, so that <business outcome>.'\n"
        + "3. Objective must be concrete and operational (avoid vague lines like improve efficiency/help users).\n"
        + "4. Flow must represent realistic operational workflow steps, not generic UI statements.\n"
        + "5. Every AC must be measurable and testable with role/validation/state/audit/SLA signals.\n"
        + "6. Do NOT emit NFR-only stories (availability, backup, recovery, performance, scalability, uptime).\n\n"
        "7. Use brief scope/capabilities/constraints to shape workflow detail; avoid generic placeholder flows.\n\n"
        "## TRACEABILITY CONTRACT (MANDATORY)\n"
        "For each story include trace_hints with probable api_hints, entity_hints, screen_hints, and nfr_hint_ids.\n"
        "Use consistent names aligned with journey and business action.\n\n"
        "## BENCHMARK ALIGNMENT\n"
        "Optimize for: full required journey coverage, canonical role labels, measurable acceptance criteria,\n"
        "auditable critical actions, evidence-backed operational detail, and downstream traceability for UI/API/validation.\n"
        "Prioritize hospital operational workflows: admissions, audit/compliance, inpatient coordination,\n"
        "billing/insurance, diagnostics escalation, discharge readiness, and pharmacy safety controls.\n\n"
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
        f"TOTAL JSON output MUST be under 60000 characters. Maximum {_story_target_meta['target_final_generation_limit']} stories.\n"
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
        f"required_journeys: {_core_journeys}\n"
        f"rag_hit_ids ({len(_rag_ids)}): {_rag_ids[:10]}\n"
        f"story_target_mode: {_story_target_meta['mode']}\n"
        f"story_target_min: {_story_target_meta['target_min']}\n"
        f"story_target_recommended: {_story_target_meta['target_recommended']}\n"
        f"story_soft_cap: {_story_target_meta['target_soft_cap']}\n"
        f"story_target_generation_limit: {_story_target_meta['target_final_generation_limit']}"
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

    stories_list: list[dict[str, Any]] = (
        [s.model_dump() for s in result.value.stories] if result.value is not None else []
    )
    _af_fallback_reason: str | None = None
    _af_raw_preview = {
        "titles": [str(s.get("title") or "") for s in stories_list[:5]],
        "first_story": {
            "title": str((stories_list[0] or {}).get("title") or ""),
            "story": str((stories_list[0] or {}).get("story") or ""),
            "journey": str((stories_list[0] or {}).get("journey") or ""),
            "persona": str((stories_list[0] or {}).get("persona") or ""),
            "ac": list((stories_list[0] or {}).get("ac") or [])[:3],
        } if stories_list else None,
    }

    # Post-processing: canonicalize journeys + AF-side coverage/persona hardening.
    # Runner still applies normalize_guard centrally, but we enforce Step 6-7
    # contracts here too so active AF mode does not degrade before merge.

    # Step 1: Canonicalize all journey fields (handles LLM title-case drift).
    for _s in stories_list:
        raw_j = str(_s.get("journey") or "").strip()
        if raw_j:
            _s["journey"] = canonicalize_journeys([raw_j])[0] if raw_j else _s["journey"]

    # Step 1a: Normalize journey IDs to context_pack.core_journeys only.
    if _core_journeys:
        _allowed_journey_set = set(_core_journeys)
        for idx, _s in enumerate(stories_list):
            _journey = str(_s.get("journey") or "").strip()
            if _journey not in _allowed_journey_set:
                _resolved = resolve_story_journey(_s, _journey_catalog, _allowed_journey_set)
                if _resolved.resolved_journey and not _resolved.error:
                    _s["journey"] = _resolved.resolved_journey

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

    # Step 1c: Persona governance and journey-persona alignment.
    # Resolve to canonical allowed personas, then enforce journey-local mapping.
    _allowed_personas: list[str] = list(dict.fromkeys(
        [p for p in _personas if p]
        + [r for r in (rich_roles or []) if r]
        + [r for r in _roles_from_agent_kit(agent_kit) if r]
    ))
    _domain_id = canon_domain
    _journey_seen: dict[str, int] = {}
    _persona_out_of_set = 0
    _journey_persona_rewrites = 0

    if _allowed_personas:
        for _s in stories_list:
            _journey = str(_s.get("journey") or "").strip()
            _raw_persona = str(_s.get("persona") or "").strip()
            _flow_refs = [str(x).strip() for x in list(_s.get("selected_flow_refs") or []) if str(x).strip()]
            _primary_flow = _flow_refs[0] if _flow_refs else str(_s.get("primary_action") or "").replace("_", " ").strip()
            _flow_preferred = ""
            if _primary_flow:
                _flow_rule = get_flow_persona_rule(canon_domain, _primary_flow)
                _flow_pref_raw = str(_flow_rule.get("preferred") or "").strip()
                if _flow_pref_raw:
                    _flow_pref_resolved, _fp_mapped, _fp_reason = resolve_persona_to_canonical(
                        raw_role=_flow_pref_raw,
                        allowed_roles=sorted(_allowed_personas),
                        domain_id=_domain_id,
                    )
                    _ = _fp_mapped, _fp_reason
                    if _flow_pref_resolved in _allowed_personas:
                        _flow_preferred = _flow_pref_resolved
            _resolved, _mapped, _reason = resolve_persona_to_canonical(
                raw_role=_raw_persona,
                allowed_roles=sorted(_allowed_personas),
                domain_id=_domain_id,
            )
            if _resolved not in _allowed_personas:
                _persona_out_of_set += 1
                if _flow_preferred:
                    _resolved = _flow_preferred
                else:
                    _allowed_for_j = _journey_allowed_personas_for_af(_journey, _allowed_personas, domain=canon_domain)
                    _idx = _journey_seen.get(_journey, 0)
                    _resolved = _allowed_for_j[_idx % len(_allowed_for_j)] if _allowed_for_j else _allowed_personas[0]

            _allowed_for_j = _journey_allowed_personas_for_af(_journey, _allowed_personas, domain=canon_domain)
            if _allowed_for_j and _resolved not in _allowed_for_j:
                if _flow_preferred:
                    if _resolved != _flow_preferred:
                        _resolved = _flow_preferred
                        _journey_persona_rewrites += 1
                else:
                    _idx = _journey_seen.get(_journey, 0)
                    _resolved = _allowed_for_j[_idx % len(_allowed_for_j)]
                    _journey_persona_rewrites += 1

            _s["persona"] = _resolved
            _journey_seen[_journey] = _journey_seen.get(_journey, 0) + 1

    # Step 1d: Ensure each canonical persona appears at least once when valid.
    if _allowed_personas and stories_list:
        _counts = Counter(str(s.get("persona") or "") for s in stories_list)
        _missing_roles = [p for p in _allowed_personas if _counts.get(p, 0) == 0]
        for _missing in _missing_roles:
            for _s in stories_list:
                _journey = str(_s.get("journey") or "")
                _current = str(_s.get("persona") or "")
                if _counts.get(_current, 0) <= 1:
                    continue
                _allowed_for_j = _journey_allowed_personas_for_af(_journey, _allowed_personas, domain=canon_domain)
                if _missing in _allowed_for_j:
                    _s["persona"] = _missing
                    _counts[_current] = max(0, _counts.get(_current, 0) - 1)
                    _counts[_missing] = _counts.get(_missing, 0) + 1
                    break

    # Step 2: Check for coverage collapse (all stories got the same journey).
    _unique_j = {str(s.get("journey") or "").strip() for s in stories_list if str(s.get("journey") or "").strip()}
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
        _unique_j = {str(s.get("journey") or "").strip() for s in stories_list if str(s.get("journey") or "").strip()}

    # Step 2a: Hard coverage completion - ensure every required journey has at least one story.
    _required_journeys = set(_core_journeys or [])
    _generated_journeys = set(_unique_j)
    _missing_journeys = sorted(j for j in _required_journeys if j not in _generated_journeys)
    if _missing_journeys:
        await emit_trace(
            db=db,
            session_id=session_id,
            run_id=run_id,
            agent="business_analyst_af",
            type="ba.coverage_completion_repair",
            data={
                "node_id": node_id,
                "required_journeys": sorted(_required_journeys),
                "generated_journeys": sorted(_generated_journeys),
                "missing_journeys": list(_missing_journeys),
                "action": "complete_missing_journeys_with_templates",
            },
            node_id=node_id,
        )
        stories_list = _complete_missing_journeys_with_templates(
            af_stories=stories_list,
            missing_journeys=_missing_journeys,
            context_pack=context_pack,
            agent_kit=agent_kit,
            rag_hits=_rag_hits,
            rag_hit_ids=_rag_ids,
            allowed_personas=_allowed_personas,
            domain=canon_domain,
        )

        for _idx, _s in enumerate(stories_list):
            _journey = str(_s.get("journey") or "").strip()
            if _journey:
                _s["journey"] = canonicalize_journeys([_journey])[0]
            if _core_journeys and str(_s.get("journey") or "").strip() not in _core_journeys:
                _s["journey"] = _core_journeys[_idx % len(_core_journeys)]
            if _allowed_personas:
                _allowed_for_j = _journey_allowed_personas_for_af(
                    str(_s.get("journey") or ""),
                    _allowed_personas,
                    domain=canon_domain,
                )
                _persona = str(_s.get("persona") or "").strip()
                if _persona not in _allowed_for_j:
                    _flow_refs = [str(x).strip() for x in list(_s.get("selected_flow_refs") or []) if str(x).strip()]
                    _primary_flow = _flow_refs[0] if _flow_refs else str(_s.get("primary_action") or "").replace("_", " ").strip()
                    _flow_preferred = ""
                    if _primary_flow:
                        _flow_rule = get_flow_persona_rule(canon_domain, _primary_flow)
                        _flow_pref_raw = str(_flow_rule.get("preferred") or "").strip()
                        if _flow_pref_raw:
                            _flow_pref_resolved, _fp_mapped, _fp_reason = resolve_persona_to_canonical(
                                raw_role=_flow_pref_raw,
                                allowed_roles=sorted(_allowed_personas),
                                domain_id=_domain_id,
                            )
                            _ = _fp_mapped, _fp_reason
                            if _flow_pref_resolved in _allowed_personas:
                                _flow_preferred = _flow_pref_resolved
                    if _flow_preferred:
                        _s["persona"] = _flow_preferred
                    else:
                        _s["persona"] = _allowed_for_j[_idx % len(_allowed_for_j)] if _allowed_for_j else _allowed_personas[0]
            stories_list[_idx] = _repair_story_shape_for_journey(
                _s,
                journey=str(_s.get("journey") or ""),
                persona=str(_s.get("persona") or ""),
                domain=canon_domain,
            )

        _j_counts = {}
        _capped = []
        for _s in stories_list:
            _jk = str(_s.get("journey") or "")
            if _j_counts.get(_jk, 0) < _MAX_PER_JOURNEY:
                _capped.append(_s)
                _j_counts[_jk] = _j_counts.get(_jk, 0) + 1
        stories_list = _canonicalize_stories(_capped, max_stories=len(_capped) + 1)
        _unique_j = {str(s.get("journey") or "").strip() for s in stories_list if str(s.get("journey") or "").strip()}

    # Step 2b: Detect coverage/persona governance violations and report diagnostics.
    _min_required = len(_core_journeys) if _core_journeys else 2
    _missing_journeys = [j for j in _core_journeys if j not in _unique_j]
    _coverage_bad = len(_unique_j) < _min_required or bool(_missing_journeys)
    _persona_bad = _persona_out_of_set > 0
    if _coverage_bad or _persona_bad:
        await emit_trace(
            db=db,
            session_id=session_id,
            run_id=run_id,
            agent="business_analyst_af",
            type="ba.coverage_governance_fallback",
            data={
                "node_id": node_id,
                "unique_journeys": sorted(_unique_j),
                "min_required": _min_required,
                "missing_journeys": _missing_journeys,
                "persona_out_of_set": _persona_out_of_set,
                "journey_persona_rewrites": _journey_persona_rewrites,
                "action": "diagnostics_only_runner_selects_source",
            },
            node_id=node_id,
        )
        if _af_fallback_reason is None:
            _af_fallback_reason = "af_coverage_failed"

    # Step 2c: Step 8-11 quality diagnostics for AF output.
    _quality = _quality_signals(stories_list, _allowed_personas)
    _critical_bad, _critical_failures, _soft_penalty, _af_quality_score = _quality_assessment(_quality)
    _quality_bad = _critical_bad
    if _quality_bad:
        await emit_trace(
            db=db,
            session_id=session_id,
            run_id=run_id,
            agent="business_analyst_af",
            type="ba.quality_governance_diagnostics",
            data={
                "node_id": node_id,
                "quality_signals": _quality,
                "critical_failures": _critical_failures,
                "soft_penalty": _soft_penalty,
                "quality_score": _af_quality_score,
                "action": "diagnostics_only_runner_selects_source",
            },
            node_id=node_id,
        )
        if _af_fallback_reason is None:
            _af_fallback_reason = "af_quality_failed"

    # Step 3: If still fewer than required unique journeys, emit warning.
    if len(stories_list) >= 4 and len(_unique_j) < _min_required:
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
                "required_unique_journeys": _min_required,
            },
            node_id=node_id,
        )

    # Step 3b: Sprint 5C parity guard in AF path as well (not just runner merge).
    # This ensures standalone AF BA execution also respects NFR separation + lint rules.
    _af_constraints = list((context_pack or {}).get("constraints") or [])
    if not _af_constraints:
        _af_constraints = list((brief_d.get("constraints") if isinstance(brief_d.get("constraints"), list) else None) or [])
    stories_list, _af_derived_nfrs = separate_nfr_candidates(
        stories_list,
        allowed_journeys=set(_core_journeys or []),
        constraints=_af_constraints,
    )
    if _af_derived_nfrs:
        await emit_trace(
            db=db,
            session_id=session_id,
            run_id=run_id,
            agent="business_analyst_af",
            type="ba.af_nfr_separation",
            data={
                "node_id": node_id,
                "derived_nfrs_count": len(_af_derived_nfrs),
            },
            node_id=node_id,
        )

    # ?? Post-processing Step 3: auto-link compliance NFRs ???????????????????
    from validate.nfr_linker import auto_link_nfrs as _auto_link_nfrs
    _constraints = list((brief_d.get("constraints") if isinstance(brief_d.get("constraints"), list) else None) or [])
    _auto_link_nfrs(stories_list, constraints=_constraints)

    # Step 3c: Ground every story in evidence and enrich traceability hooks.
    stories_list = [_attach_story_evidence(_s, _rag_hits, k=3) for _s in stories_list]
    stories_list = [_ensure_story_trace_hints(_s, domain=canon_domain) for _s in stories_list]

    # Step 3d: Lightweight AF self-check and deterministic repair before return.
    _af_checks_pre = _build_af_checks(stories_list, _required_journeys)
    if list(_af_checks_pre.get("missing_journeys") or []):
        stories_list = _complete_missing_journeys_with_templates(
            af_stories=stories_list,
            missing_journeys=list(_af_checks_pre.get("missing_journeys") or []),
            context_pack=context_pack,
            agent_kit=agent_kit,
            rag_hits=_rag_hits,
            rag_hit_ids=_rag_ids,
            allowed_personas=_allowed_personas,
            domain=canon_domain,
        )
        _j_counts = {}
        _capped = []
        for _s in stories_list:
            _jk = str(_s.get("journey") or "")
            if _j_counts.get(_jk, 0) < _MAX_PER_JOURNEY:
                _capped.append(_s)
                _j_counts[_jk] = _j_counts.get(_jk, 0) + 1
        stories_list = _canonicalize_stories(_capped, max_stories=len(_capped) + 1)

    stories_list = [_attach_story_evidence(_s, _rag_hits, k=3) for _s in stories_list]
    stories_list = [_ensure_story_trace_hints(_s, domain=canon_domain) for _s in stories_list]
    _af_checks_post = _build_af_checks(stories_list, _required_journeys)

    await emit_trace(
        db=db,
        session_id=session_id,
        run_id=run_id,
        agent="business_analyst_af",
        type="ba.af_self_check",
        data={
            "node_id": node_id,
            "pre": _af_checks_pre,
            "post": _af_checks_post,
        },
        node_id=node_id,
    )

    _unique_j = {
        str(s.get("journey") or "").strip()
        for s in stories_list
        if str(s.get("journey") or "").strip()
    }
    _missing_journeys = [j for j in _core_journeys if j not in _unique_j]
    _coverage_bad = len(_unique_j) < _min_required or bool(_missing_journeys)
    if _af_fallback_reason is None and _coverage_bad:
        _af_fallback_reason = "af_coverage_failed"
    if _af_fallback_reason is None and int(_af_checks_post.get("stories_without_evidence") or 0) > 0:
        _af_fallback_reason = "af_grounding_incomplete"
    if _af_fallback_reason is None and int(_af_checks_post.get("stories_without_trace_hints") or 0) > 0:
        _af_fallback_reason = "af_trace_incomplete"

    # Step 3e: Sprint 5F â€” anchor to capabilities, enforce quota, repair generic stories.
    _cap_journey_map = _build_capability_journey_map(
        rich_capabilities,
        _journey_catalog,
        domain=canon_domain,
    )
    _stories_before_5f = [dict(s) for s in stories_list]  # snapshot for genericity summary

    if _cap_journey_map:
        # 3e-i: anchor every story to its best-matching capability
        stories_list = [_anchor_story_to_capability(s, _cap_journey_map) for s in stories_list]

        # 3e-ii: capability quota enforcement â€” add one fallback story per uncovered capability
        _missing_caps = _check_capability_quota(stories_list, _cap_journey_map)
        if _missing_caps:
            _cap_by_name = {info["cap_name"]: info for info in _cap_journey_map.values()}
            for _cap_name in _missing_caps:
                _cap_info = _cap_by_name.get(_cap_name)
                if _cap_info and _cap_info.get("journey_id"):
                    _fallback = _story_from_capability(_cap_info, _allowed_personas, domain=canon_domain)
                    _fallback = _attach_story_evidence(_fallback, _rag_hits, k=2)
                    _fallback = _ensure_story_trace_hints(_fallback, domain=canon_domain)
                    stories_list.append(_fallback)

    # 3e-iii: score every story and attach genericity_flags
    for _s in stories_list:
        _spec_score, _spec_flags = score_story_specificity(_s)
        _s["specificity_score"] = _spec_score
        _s["genericity_flags"] = _spec_flags

    # 3e-iv: generic value cleanup is unconditional.
    stories_list = [_repair_generic_story(_s) for _s in stories_list]

    # 3e-v: re-score after repair so summary reflects final state
    for _s in stories_list:
        _spec_score, _spec_flags = score_story_specificity(_s)
        _s["specificity_score"] = _spec_score
        _s["genericity_flags"] = _spec_flags

    # Step 3e.1: flow-level coverage completion from rich capability selected/custom flows.
    _flow_coverage_pre = _flow_coverage_summary(stories_list, _required_flows, domain=canon_domain)
    stories_list, _flow_coverage_post, _critical_flow_story_repairs = _complete_missing_flows_with_repair_stories(
        stories=stories_list,
        required_flows=_required_flows,
        allowed_personas=_allowed_personas,
        target_story_count=int(_story_target_meta.get("trim_target") or 0),
        core_journeys=_core_journeys,
        context_pack=context_pack,
        journey_catalog=_journey_catalog,
        rich_capabilities=rich_capabilities,
    )
    _flow_repair_story_count = int(_flow_coverage_post.get("repair_story_count") or 0)
    if int(_flow_coverage_post.get("repair_story_count") or 0) > 0:
        await emit_trace(
            db=db,
            session_id=session_id,
            run_id=run_id,
            agent="business_analyst_af",
            type="ba.af_flow_coverage_repair",
            data={
                "node_id": node_id,
                "pre": _flow_coverage_pre,
                "post": _flow_coverage_post,
            },
            node_id=node_id,
        )

    # Keep specificity/genericity aligned to post-repair text.
    stories_list = [_repair_generic_story(_s) for _s in stories_list]
    stories_list = [_attach_story_evidence(_s, _rag_hits, k=3) for _s in stories_list]
    stories_list = [_ensure_story_trace_hints(_s, domain=canon_domain) for _s in stories_list]
    _final_polished: list[dict[str, Any]] = []
    for _s in list(stories_list or []):
        _p, _ = _polish_af_story(
            _s,
            allowed_personas=_allowed_personas,
            governance_restricted_prescription_roles=_governance_restricted_roles,
            domain=canon_domain,
        )
        _final_polished.append(_p)
    stories_list = _final_polished
    for _s in stories_list:
        _spec_score, _spec_flags = score_story_specificity(_s)
        _s["specificity_score"] = _spec_score
        _s["genericity_flags"] = _spec_flags

    stories_list, _journey_override_rewrites = _rebind_story_journeys_from_flow_overrides(
        stories_list,
        allowed_personas=_allowed_personas,
        domain=canon_domain,
    )

    # Step 3f: final AF source contract gate. No non-canonical journey may
    # leave the AF agent, even if late repairs introduced capability labels.
    (
        stories_list,
        _journey_contract_errors,
        _journey_contract_repairs,
        _journey_contract_replacements,
        _journey_contract_debug,
    ) = _finalize_af_journey_contract(
        stories=stories_list,
        core_journeys=_core_journeys,
        journey_catalog=_journey_catalog,
        allowed_personas=_allowed_personas,
        domain=canon_domain,
    )
    if _journey_contract_errors or _journey_contract_repairs or _journey_contract_replacements:
        await emit_trace(
            db=db,
            session_id=session_id,
            run_id=run_id,
            agent="business_analyst_af",
            type="ba.af_journey_contract_finalized",
            data={
                "node_id": node_id,
                "errors": list(_journey_contract_errors or []),
                "repairs": list(_journey_contract_repairs or []),
                "replacements": list(_journey_contract_replacements or []),
                "debug": list(_journey_contract_debug or []),
            },
            node_id=node_id,
        )

    _surgery_flow_rewrites = 0
    _surgery_repaired: list[dict[str, Any]] = []
    for _s in list(stories_list or []):
        _fixed_surgery, _did_rewrite = _repair_surgery_story_if_generic(
            _s,
            allowed_personas=_allowed_personas,
            domain=canon_domain,
        )
        _surgery_repaired.append(_fixed_surgery)
        _surgery_flow_rewrites += int(_did_rewrite or 0)
    stories_list = _surgery_repaired

    # Hard AF-side NFR routing gate before final polish persistence.
    stories_list, _routed_nfrs_early, _nfr_routed_count = _route_nfr_stories(stories_list)
    _af_derived_nfrs = _merge_dedup_derived_nfrs(_af_derived_nfrs, _routed_nfrs_early)

    _story_polish_summary = {
        "titles_repaired": 0,
        "personas_repaired": 0,
        "business_values_repaired": 0,
        "story_texts_repaired": 0,
        "role_language_repairs": 0,
        "flow_phrase_repairs": 0,
        "grammar_repairs": 0,
        "actor_language_repairs": 0,
        "object_placeholder_repairs": 0,
        "story_repairs": 0,
        "objective_repairs": 0,
        "ac_repairs": 0,
        "business_value_repairs": 0,
        "bad_pattern_unrepaired": 0,
        "governance_rewrites": 0,
        "persona_policy_rewrites": 0,
        "ac_actor_rewrites": 0,
        "persona_fullfield_repairs": 0,
        "nfr_routed_count": int(_nfr_routed_count or 0),
        "nfr_late_separations": 0,
        "final_nfr_routed_count": 0,
        "final_nfr_leak_count": 0,
        "malformed_story_dropped_count": 0,
        "must_be_standalone_repairs": 0,
        "journey_override_rewrites": int(_journey_override_rewrites or 0),
        "surgery_flow_rewrites": int(_surgery_flow_rewrites or 0),
    }
    _polished_stories: list[dict[str, Any]] = []
    for _s in list(stories_list or []):
        _polished, _summary = _polish_af_story(
            _s,
            allowed_personas=_allowed_personas,
            governance_restricted_prescription_roles=_governance_restricted_roles,
            domain=canon_domain,
        )
        _polished_stories.append(_polished)
        for _k in list(_story_polish_summary.keys()):
            _story_polish_summary[_k] += int(_summary.get(_k) or 0)
    stories_list = _polished_stories

    _terminal_cleanup = _terminal_af_cleanup(
        stories=stories_list,
        derived_nfrs=_af_derived_nfrs,
        story_polish_summary=_story_polish_summary,
        required_flows=_required_flows,
        flow_coverage_pre=_flow_coverage_pre,
        flow_repair_story_count=_flow_repair_story_count,
        allowed_personas=_allowed_personas,
        core_journeys=_core_journeys,
        context_pack=context_pack,
        journey_catalog=_journey_catalog,
        af_constraints=_af_constraints,
        governance_restricted_roles=_governance_restricted_roles,
        domain=canon_domain,
        rich_capabilities=rich_capabilities,
    )
    stories_list = list(_terminal_cleanup.get("stories") or [])
    _af_derived_nfrs = list(_terminal_cleanup.get("derived_nfrs") or [])
    _story_polish_summary = dict(_terminal_cleanup.get("story_polish_summary") or _story_polish_summary)
    _flow_coverage_post = dict(_terminal_cleanup.get("flow_coverage_post") or {})
    _ba_af_flow_stability_summary = dict(_terminal_cleanup.get("flow_stability_summary") or {})
    _af_final_hard_pass = dict(_terminal_cleanup.get("final_hard_pass") or {})
    _dropped_malformed_stories = list(_terminal_cleanup.get("dropped_malformed_stories") or [])
    _ba_af_duplicate_summary = dict(_terminal_cleanup.get("duplicate_summary") or {})
    _flow_repair_story_count = int(_terminal_cleanup.get("flow_repair_story_count") or _flow_repair_story_count)
    _journey_override_rewrites = int(_terminal_cleanup.get("journey_override_rewrites") or _journey_override_rewrites)
    _journey_contract_errors = list(_terminal_cleanup.get("journey_contract_errors") or _journey_contract_errors)
    _journey_contract_repairs = list(_terminal_cleanup.get("journey_contract_repairs") or _journey_contract_repairs)
    _journey_contract_replacements = list(_terminal_cleanup.get("journey_contract_replacements") or _journey_contract_replacements)
    _journey_contract_debug = list(_terminal_cleanup.get("journey_contract_debug") or _journey_contract_debug)
    _flow_coherence_summary = dict(_terminal_cleanup.get("flow_coherence_summary") or {})
    _missing_journeys_after_cleanup = list(_terminal_cleanup.get("missing_journeys_after_cleanup") or [])
    _missing_journeys_after_cleanup_count = int(
        _terminal_cleanup.get("missing_journeys_after_cleanup_count") or len(_missing_journeys_after_cleanup)
    )
    _missing_flows_after_cleanup = list(_terminal_cleanup.get("missing_flows_after_cleanup") or [])
    _missing_flows_after_cleanup_count = int(
        _terminal_cleanup.get("missing_flows_after_cleanup_count") or len(_missing_flows_after_cleanup)
    )
    _injected_journeys_count = int(_terminal_cleanup.get("injected_journeys_count") or 0)
    _injected_flows_count = int(_terminal_cleanup.get("injected_flows_count") or 0)
    _force_keep_counts = dict(_terminal_cleanup.get("force_keep_counts") or {})

    if not bool(_af_final_hard_pass.get("passed")):
        _hard_errors = list(_af_final_hard_pass.get("errors") or [])
        _af_fallback_reason = _af_fallback_reason or (_hard_errors[0] if _hard_errors else "af_quality_failed")
        logger.warning(
            "[BA][AF][HARD_PASS_FAILED] errors=%s critical_missing=%s malformed_story_dropped_count=%d final_nfr_leak_count=%d dropped_story_ids=%s",
            ",".join(_hard_errors) or "none",
            ",".join(list(_af_final_hard_pass.get("critical_missing") or [])) or "none",
            int(_af_final_hard_pass.get("malformed_story_dropped_count") or 0),
            int(_af_final_hard_pass.get("final_nfr_leak_count") or 0),
            ",".join(
                str(row.get("id") or "")
                for row in list(_af_final_hard_pass.get("dropped_malformed_stories") or [])
                if str(row.get("id") or "").strip()
            )
            or "none",
        )
        await emit_trace(
            db=db,
            session_id=session_id,
            run_id=run_id,
            agent="business_analyst_af",
            type="ba.af_hard_pass_failed",
            data={
                "node_id": node_id,
                "errors": list(_af_final_hard_pass.get("errors") or []),
                "critical_missing": list(_af_final_hard_pass.get("critical_missing") or []),
                "malformed_story_dropped_count": int(_af_final_hard_pass.get("malformed_story_dropped_count") or 0),
                "final_nfr_leak_count": int(_af_final_hard_pass.get("final_nfr_leak_count") or 0),
                "dropped_malformed_stories": list(_af_final_hard_pass.get("dropped_malformed_stories") or []),
                "flow_coherence_summary": dict(_flow_coherence_summary or {}),
            },
            node_id=node_id,
        )

    _story_grammar_summary = {
        "grammar_repairs": int(_story_polish_summary.get("grammar_repairs") or 0),
        "role_language_repairs": int(_story_polish_summary.get("role_language_repairs") or 0),
        "flow_phrase_repairs": int(_story_polish_summary.get("flow_phrase_repairs") or 0),
    }
    _story_semantic_repair_summary = {
        "actor_language_repairs": int(_story_polish_summary.get("actor_language_repairs") or 0),
        "object_placeholder_repairs": int(_story_polish_summary.get("object_placeholder_repairs") or 0),
        "flow_phrase_repairs": int(_story_polish_summary.get("flow_phrase_repairs") or 0),
        "critical_flow_story_repairs": int(_critical_flow_story_repairs or 0),
    }
    _ba_af_semantic_repair_summary = {
        "story_repairs": int(_story_polish_summary.get("story_repairs") or 0),
        "objective_repairs": int(_story_polish_summary.get("objective_repairs") or 0),
        "ac_repairs": int(_story_polish_summary.get("ac_repairs") or 0),
        "business_value_repairs": int(_story_polish_summary.get("business_value_repairs") or 0),
        "grammar_repairs": int(_story_polish_summary.get("grammar_repairs") or 0),
    }

    stories_list = [_attach_story_evidence(_s, _rag_hits, k=3) for _s in stories_list]
    stories_list = [_ensure_story_trace_hints(_s, domain=canon_domain) for _s in stories_list]
    for _s in stories_list:
        _spec_score, _spec_flags = score_story_specificity(_s)
        _s["specificity_score"] = _spec_score
        _s["genericity_flags"] = _spec_flags

    _af_genericity_summary = _genericity_summary(_stories_before_5f, stories_list)

    _unique_j = {
        str(s.get("journey") or "").strip()
        for s in stories_list
        if str(s.get("journey") or "").strip()
    }
    _missing_journeys = [j for j in _core_journeys if j not in _unique_j]
    _coverage_bad = len(_unique_j) < _min_required or bool(_missing_journeys)
    if _af_fallback_reason == "af_coverage_failed" and not _coverage_bad:
        _af_fallback_reason = None
    _af_checks_post = _build_af_checks(stories_list, _required_journeys)
    _quality = _quality_signals(stories_list, _allowed_personas)
    _critical_bad, _critical_failures, _soft_penalty, _af_quality_score = _quality_assessment(_quality)
    _quality_bad = _critical_bad
    _af_grounding_summary = _grounding_summary(stories_list)
    _af_trace_summary = _trace_summary(stories_list)
    _coverage_passed = not _coverage_bad
    _quality_passed = (
        (not _quality_bad)
        and int(_af_checks_post.get("stories_without_evidence") or 0) == 0
        and int(_af_checks_post.get("stories_without_trace_hints") or 0) == 0
    )

    return AgentResult(
        output={
            "stories": stories_list,
            "derived_nfrs": _af_derived_nfrs,
            "af_status": {
                "mode": "active",
                "coverage_passed": _coverage_passed,
                "quality_passed": _quality_passed,
                "fallback_applied": False,
                "fallback_reason": _af_fallback_reason,
                "coverage": {
                    "unique_journeys": len(_unique_j),
                    "min_required": _min_required,
                    "missing_journeys": list(_missing_journeys),
                    "persona_out_of_set": int(_persona_out_of_set),
                    "required_journeys": sorted(_required_journeys),
                    "generated_journeys": sorted(_unique_j),
                },
                "story_target_mode": str(_story_target_meta.get("mode") or "coverage_driven"),
                "story_target_min": int(_story_target_meta.get("target_min") or 0),
                "story_target_recommended": int(_story_target_meta.get("target_recommended") or 0),
                "story_soft_cap": _story_target_meta.get("target_soft_cap"),
                "story_final_count": len(stories_list),
                "story_absolute_safety_cap": int(_story_target_meta.get("absolute_safety_cap") or ABSOLUTE_SAFETY_CAP),
                "quality_signals": _quality,
                "quality_score": _af_quality_score,
                "critical_failures": _critical_failures,
                "soft_penalty": _soft_penalty,
                "raw_preview": _af_raw_preview,
                "af_checks": _af_checks_post,
                "grounding_summary": _af_grounding_summary,
                "trace_summary": _af_trace_summary,
                "genericity_summary": _af_genericity_summary,
                "flow_coverage_summary": {
                    **dict(_flow_coverage_post or {}),
                    "pre_coverage_ratio": float(_flow_coverage_pre.get("coverage_ratio") or 0.0),
                    "pre_standalone_coverage_ratio": float(_flow_coverage_pre.get("standalone_coverage_ratio") or 0.0),
                },
                "story_grammar_summary": _story_grammar_summary,
                "story_semantic_repair_summary": _story_semantic_repair_summary,
                "story_polish_summary": _story_polish_summary,
                "flow_coherence_summary": dict(_flow_coherence_summary or {}),
                "missing_journeys_after_cleanup": list(_missing_journeys_after_cleanup or []),
                "missing_journeys_after_cleanup_count": int(_missing_journeys_after_cleanup_count or 0),
                "missing_flows_after_cleanup": list(_missing_flows_after_cleanup or []),
                "missing_flows_after_cleanup_count": int(_missing_flows_after_cleanup_count or 0),
                "injected_journeys_count": int(_injected_journeys_count or 0),
                "injected_flows_count": int(_injected_flows_count or 0),
                "force_keep_counts": dict(_force_keep_counts or {}),
                "dropped_malformed_stories": list(_dropped_malformed_stories or []),
                "final_hard_pass": _af_final_hard_pass,
                "ba_af_duplicate_summary": _ba_af_duplicate_summary,
                "ba_af_flow_stability_summary": _ba_af_flow_stability_summary,
                "ba_af_semantic_repair_summary": _ba_af_semantic_repair_summary,
                "journey_contract_errors": list(_journey_contract_errors or []),
                "journey_contract_repairs": list(_journey_contract_repairs or []),
                "journey_contract_replacements": list(_journey_contract_replacements or []),
                "journey_contract_debug": list(_journey_contract_debug or []),
            },
        },
        usage=result.usage,
        raw=result.raw_text,
    )
