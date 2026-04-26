# -*- coding: utf-8 -*-
from __future__ import annotations

import json
import hashlib
import os
import re
from collections import Counter
from typing import Any

from pydantic import BaseModel, Field

from orchestrator.trace import emit_trace

import af.runtime as af_runtime

from maf.agents.business_analyst import (
    JOURNEY_PERSONA_MAP,
    GENERIC_TITLE_PATTERNS,
    GENERIC_VALUE_PATTERNS,
    MIN_SPECIFICITY_SCORE,
    generate_stories,
    score_story_specificity,
    separate_nfr_candidates,
)
from maf.agents.system_analyst import canonicalize_journeys
from maf.agents.normalize_guard import resolve_persona_to_canonical
from maf.agents.journey_resolver import (
    build_ba_journey_catalog,
    resolve_story_journey,
)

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

        # V2: augment personas from rich_roles when available
        _personas: list[str] = list(_cp.get("key_personas") or [])
        if rich_roles:
            _personas = sorted(set(_personas + rich_roles))

        _target = max_stories or max(len(_core_journeys) * 2, 12)

        # V2: build capability context block â€” structured as explicit coverage requirements
        _cap_block = ""
        if rich_capabilities:
            lines = ["Required capability coverage (you MUST produce at least 1 story per block):"]
            for idx, cap in enumerate(rich_capabilities, start=1):
                name = cap.get("label") or cap.get("name") or cap.get("module_id") or f"Capability {idx}"
                flows = list(cap.get("selected_flows") or []) + list(cap.get("custom_flows") or [])
                entities = list(cap.get("entities") or [])
                lines.append(f"[{idx}] {name}")
                if flows:
                    lines.append(f"    flows: {', '.join(flows[:5])}")
                if entities:
                    lines.append(f"    entities: {', '.join(entities[:5])}")
                lines.append(
                    f"    â†’ Set selected_flow_refs to 1-3 of these flows; "
                    f"set capability_name to \"{name}\""
                )
            _cap_block = "\n" + "\n".join(lines)

        _objective_block = f"\nPrimary Objective: {primary_objective}" if primary_objective else ""

        return [
            {
                "role": "system",
                "content": (
                    "You are a Business Analyst. Produce user stories as strict JSON list.\n"
                    "COVERAGE CONTRACT:\n"
                    f"  - Generate exactly {_target} stories.\n"
                    f"  - Spread across ALL {max(len(_core_journeys), 6)} journeys (max 3 per journey).\n"
                    "  - Use ONLY the canonical journey IDs listed below for the journey field.\n"
                    "  - DO NOT create new journey names or '<capability>_management' labels.\n"
                    "  - Put capability/module labels in capability_name, never in journey.\n"
                    "  - NEVER anchor to domain_pack.journey alone ('labs' etc.).\n"
                    "  - Every story must have non-empty 'journey' and 'persona' fields.\n"
                    "  - When roles are provided, use them as the primary persona source.\n"
                    "  - When capabilities are provided, ensure each major capability has coverage.\n"
                    "ANTI-GENERIC RULES (Sprint 5F):\n"
                    "  - Every story title must use a concrete operational verb "
                    "(schedule, escalate, authorize, reconcile, invoice, reimburse, enrol, "
                    "allocate, transfer, process, verify, validate, submit, review, approve, flag).\n"
                    "  - Avoid generic title openers: 'Manage ', 'View ', 'Access ', 'Handle '.\n"
                    "  - business_value must describe a concrete measurable operational outcome, "
                    "not a filler phrase like 'operations stay reliable' or 'things work'.\n"
                    "  - If capabilities are provided, set 'selected_flow_refs' to the flow names from "
                    "the capability that this story addresses (1-3 flows), and set 'capability_name' "
                    "to the capability label.\n"
                    "  - Every story must have entities (>= 2 domain entities) and rich trace_hints "
                    "(api_hints, entity_hints, screen_hints all non-empty)."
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


def _journey_allowed_personas_for_af(journey: str, allowed_personas: list[str]) -> list[str]:
    if not allowed_personas:
        return []

    by_lower = {p.lower(): p for p in allowed_personas}
    projected: list[str] = []
    for persona in JOURNEY_PERSONA_MAP.get(journey, []):
        canonical = by_lower.get(str(persona).strip().lower())
        if canonical and canonical not in projected:
            projected.append(canonical)

    return projected or sorted(allowed_personas)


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


def _action_api_hints_for_journey(journey: str, actions: list[str]) -> list[str]:
    j = str(journey or "").strip()
    api_by_journey_action: dict[str, dict[str, list[str]]] = {
        "appointment_management": {
            "create": ["/appointments/create"],
            "reschedule": ["/appointments/{id}/reschedule"],
            "cancel": ["/appointments/{id}/cancel"],
            "review": ["/appointments/{id}", "/appointments/queue"],
        },
        "audit_and_compliance": {
            "review": ["/audit/logs/query"],
            "approve": ["/audit/logs/verify", "/compliance/exceptions/{id}/approve"],
            "access": ["/audit/logs/{id}"],
        },
        "clinical_recording": {
            "review": ["/encounters/{id}", "/clinical-records/{id}"],
            "update": ["/encounters/{id}/notes", "/clinical-records/{id}/update"],
            "approve": ["/clinical-records/{id}/sign"],
        },
        "lab_management": {
            "process": ["/labs/samples/{id}/process"],
            "report": ["/labs/results/{id}/release"],
            "review": ["/labs/results/{id}"],
            "acknowledge": ["/labs/critical-alerts/{id}/acknowledge"],
        },
        "patient_monitoring": {
            "monitor": ["/monitoring/vitals/{patientId}"],
            "acknowledge": ["/monitoring/alerts/{id}/acknowledge"],
            "review": ["/monitoring/alerts/{id}"],
        },
        "patient_onboarding": {
            "register": ["/patients/admissions/register", "/patients/{id}/onboarding"],
            "discharge": ["/patients/{id}/discharge"],
            "update": ["/patients/{id}/demographics/update"],
        },
        "prescription_management": {
            "approve": ["/prescriptions/{id}/validate"],
            "renew": ["/prescriptions/{id}/renew"],
            "dispense": ["/prescriptions/{id}/dispense"],
            "review": ["/prescriptions/{id}"],
        },
        "record_management": {
            "access": ["/medical-records/{id}"],
            "review": ["/medical-records/{id}/history"],
            "update": ["/medical-records/{id}/update"],
        },
        "reporting_analytics": {
            "review": ["/reports/dashboard"],
            "generate": ["/reports/operational/generate", "/reports/performance/trends"],
        },
        "transaction_processing": {
            "generate": ["/billing/invoices/generate"],
            "process": ["/billing/payments/process", "/billing/claims/{id}/reconcile"],
            "review": ["/billing/accounts/{id}"],
        },
    }
    mapping = api_by_journey_action.get(j, {})
    out: list[str] = []
    for action in list(actions or []):
        out = _merge_unique_items(out, mapping.get(action))
    return out


def _trace_defaults_for_journey(journey: str) -> dict[str, list[str]]:
    j = str(journey or "").strip()
    label = _journey_label(j)
    entity = label.replace(" ", "")
    defaults: dict[str, dict[str, list[str]]] = {
        "appointment_management": {
            "api_hints": [
                "/appointments/create",
                "/appointments/{id}/reschedule",
                "/appointments/{id}/cancel",
            ],
            "screen_hints": [
                "Appointment Booking Screen",
                "Appointment Management Dashboard",
            ],
            "entity_hints": ["Appointment", "Schedule", "Patient", "Doctor"],
        },
        "audit_and_compliance": {
            "api_hints": [
                "/audit/logs",
                "/audit/logs/verify",
                "/compliance/exceptions/{id}/approve",
            ],
            "screen_hints": [
                "Audit Log Dashboard",
                "Compliance Exception Review Screen",
            ],
            "entity_hints": ["AuditLog", "ComplianceException", "PolicyControl", "User"],
        },
        "clinical_recording": {
            "api_hints": [
                "/encounters/{id}/notes",
                "/clinical-records/{id}/update",
                "/clinical-records/{id}/sign",
            ],
            "screen_hints": [
                "Clinical Encounter Screen",
                "Clinical Notes Composer",
            ],
            "entity_hints": ["Encounter", "ClinicalRecord", "Patient", "Doctor"],
        },
        "lab_management": {
            "api_hints": [
                "/labs/samples/{id}/process",
                "/labs/results/{id}/release",
                "/labs/critical-alerts/{id}/acknowledge",
            ],
            "screen_hints": [
                "Lab Processing Workbench",
                "Lab Result Release Screen",
            ],
            "entity_hints": ["LabOrder", "LabSample", "LabResult", "CriticalAlert"],
        },
        "patient_monitoring": {
            "api_hints": [
                "/monitoring/vitals/{patientId}",
                "/monitoring/alerts/{id}/acknowledge",
                "/monitoring/alerts/{id}/escalate",
            ],
            "screen_hints": [
                "Patient Monitoring Dashboard",
                "Critical Alerts Queue Screen",
            ],
            "entity_hints": ["VitalReading", "Alert", "Patient", "CareTeam"],
        },
        "patient_onboarding": {
            "api_hints": [
                "/patients/admissions/register",
                "/patients/{id}/onboarding",
                "/patients/{id}/discharge",
            ],
            "screen_hints": [
                "Admission Registration Screen",
                "Discharge Readiness Checklist",
            ],
            "entity_hints": ["Patient", "Admission", "BedAssignment", "DischargePlan"],
        },
        "prescription_management": {
            "api_hints": [
                "/prescriptions/{id}/validate",
                "/prescriptions/{id}/renew",
                "/prescriptions/{id}/dispense",
            ],
            "screen_hints": [
                "Prescription Verification Screen",
                "Pharmacy Dispense Workbench",
            ],
            "entity_hints": ["Prescription", "Medication", "AllergyProfile", "DispenseRecord"],
        },
        "record_management": {
            "api_hints": [
                "/medical-records/{id}",
                "/medical-records/{id}/update",
                "/medical-records/{id}/history",
            ],
            "screen_hints": [
                "Medical Record Overview Screen",
                "Record Version History Screen",
            ],
            "entity_hints": ["MedicalRecord", "RecordVersion", "Patient", "AuditLog"],
        },
        "reporting_analytics": {
            "api_hints": [
                "/reports/operational/generate",
                "/reports/performance/trends",
                "/reports/dashboard",
            ],
            "screen_hints": [
                "Operational Reports Screen",
                "Performance Dashboard Screen",
            ],
            "entity_hints": ["OperationalReport", "KPI", "DashboardSnapshot", "AuditLog"],
        },
        "transaction_processing": {
            "api_hints": [
                "/billing/invoices/generate",
                "/billing/payments/process",
                "/billing/claims/{id}/reconcile",
            ],
            "screen_hints": [
                "Billing Settlement Screen",
                "Claim Exception Workbench",
            ],
            "entity_hints": ["Invoice", "Payment", "InsuranceClaim", "AuditLog"],
        },
    }
    return defaults.get(
        j,
        {
            "api_hints": [
                f"/{j.replace('_', '-')}/create" if j else "/workflow/create",
                f"/{j.replace('_', '-')}/{{id}}" if j else "/workflow/{id}",
            ],
            "screen_hints": [f"{label} Screen", f"{label} Dashboard"],
            "entity_hints": [entity, "AuditLog", "User"],
        },
    )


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
) -> tuple[list[str], list[str], list[str]]:
    defaults = _trace_defaults_for_journey(journey)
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


def _ensure_story_trace_hints(story: dict[str, Any]) -> dict[str, Any]:
    out = dict(story or {})
    journey = str(out.get("journey") or "").strip()
    defaults = _trace_defaults_for_journey(journey)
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
    action_api_hints = _action_api_hints_for_journey(journey, actions)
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
    if len(ac_list) < 3:
        ac_list = [
            f"{actor} action for {primary_action} is validated before completion with clear error feedback.",
            "Role-based access is enforced and unauthorized attempts return a 403 response.",
            "Action writes actor ID, UTC timestamp, and correlation ID to audit log.",
        ]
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
        allowed_for_journey = _journey_allowed_personas_for_af(journey, allowed_personas) if allowed_personas else []
        chosen_persona = (
            allowed_for_journey[idx % len(allowed_for_journey)]
            if allowed_for_journey
            else (allowed_personas[idx % len(allowed_personas)] if allowed_personas else "User")
        )
        template = dict(by_journey.get(journey) or {})
        repaired_story = _repair_story_shape_for_journey(
            template,
            journey=journey,
            persona=chosen_persona,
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

        allowed_for_journey = _journey_allowed_personas_for_af(target_journey, allowed_personas)
        raw_persona = str(story.get("persona") or "").strip()
        persona = raw_persona if raw_persona in allowed_for_journey else ""
        if not persona:
            persona = (
                allowed_for_journey[idx % len(allowed_for_journey)]
                if allowed_for_journey
                else (allowed_personas[idx % len(allowed_personas)] if allowed_personas else "User")
            )

        replacement = _repair_story_shape_for_journey(
            dict(story),
            journey=target_journey,
            persona=persona,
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

_PORTAL_FLOW_JOURNEY_OVERRIDES: dict[str, str] = {
    "view appointments": "appointment_management",
    "view prescriptions": "prescription_management",
    "view lab reports": "lab_management",
    "download invoices": "transaction_processing",
    "receive reminders and notifications": "appointment_management",
    "appointment reminders": "appointment_management",
}

_PRIMARY_FLOW_ALIASES: dict[str, set[str]] = {
    "invoice generation": {"invoice generation", "generate invoice", "generate an invoice", "generate invoices"},
    "prescription generation": {
        "prescription generation",
        "generate prescription",
        "generate a prescription",
        "generate prescriptions",
    },
}


def _normalize_primary_flow(value: str) -> str:
    norm = _normalize_key(value)
    for canonical, variants in _PRIMARY_FLOW_ALIASES.items():
        if norm == canonical or norm in variants:
            return canonical
    return norm


def _resolve_flow_journey(
    *,
    flow: str,
    capability_name: str,
    journey_catalog: list[dict[str, Any]] | None,
    capability_journey: str = "",
) -> str:
    flow_norm = _normalize_primary_flow(flow)
    if flow_norm in _PORTAL_FLOW_JOURNEY_OVERRIDES:
        return str(_PORTAL_FLOW_JOURNEY_OVERRIDES[flow_norm])
    if not journey_catalog:
        fallback_rules: list[tuple[list[str], str]] = [
            (["appointment", "schedule", "reschedule", "cancel", "token", "queue", "follow-up"], "appointment_management"),
            (["emergency", "admission", "bed", "discharge", "ward"], "patient_onboarding"),
            (["consent", "role-based access", "audit", "dashboard", "reporting"], "audit_and_compliance"),
            (["lab", "sample", "critical result", "result entry"], "lab_management"),
            (["prescription", "dispens", "substitution"], "prescription_management"),
            (["invoice", "billing", "insurance claim", "payment receipt", "outstanding dues"], "transaction_processing"),
            (["demographic", "walk-in", "returning patient"], "patient_onboarding"),
            (["monitoring", "vital"], "patient_monitoring"),
        ]
        for keys, journey_guess in fallback_rules:
            if any(k in flow_norm for k in keys):
                return journey_guess
        return str(capability_journey or "").strip()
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


def _build_capability_journey_map(
    rich_capabilities: list[dict] | None,
    journey_catalog: list[dict[str, Any]] | None = None,
) -> dict[str, dict]:
    """Build capability map keyed by normalized capability name."""
    cap_map: dict[str, dict] = {}
    for cap in list(rich_capabilities or []):
        name = str(cap.get("label") or cap.get("name") or cap.get("module_id") or "").strip()
        if not name:
            continue
        raw_flows: list[str] = list(cap.get("selected_flows") or []) + list(cap.get("custom_flows") or [])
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
) -> str:
    text = " ".join(str(x or "") for x in list(flow_refs or [])).lower()
    rules: list[tuple[list[str], list[str]]] = [
        (["doctor schedule setup"], ["Doctor", "Hospital Admin", "Receptionist"]),
        (["invoice generation", "payment receipt", "insurance claim", "outstanding dues"], ["Billing Officer"]),
        (["lab test ordering"], ["Doctor"]),
        (["sample collection", "result entry", "critical result"], ["Lab Technician"]),
        (["emergency intake"], ["Receptionist", "Nurse"]),
        (["triage"], ["Nurse"]),
        (["prescription generation"], ["Doctor"]),
        (["dispensing", "substitution", "renew", "verify prescription"], ["Pharmacist"]),
        (["role-based access", "department and user administration", "department/user administration", "audit logging", "dashboard", "reporting"], ["Hospital Admin"]),
        (["portal", "view", "download", "reminder", "notification"], ["Patient"]),
    ]
    for keywords, candidates in rules:
        if any(k in text for k in keywords):
            hit = _pick_allowed_persona(candidates, allowed_personas)
            if hit:
                return hit

    journey_candidates = _journey_allowed_personas_for_af(journey, allowed_personas)
    if journey_candidates:
        return journey_candidates[0]
    if allowed_personas:
        return str(allowed_personas[0]).strip() or "User"
    return "User"


def _realize_flow_phrase(
    flow: str,
    persona: str,
    journey: str,
    domain: str | None = None,
) -> dict[str, str]:
    raw = str(flow or "").strip()
    low = raw.lower()
    _ = str(domain or "").strip().lower()
    actor = str(persona or "User").strip() or "User"

    def _make(action: str, obj: str, value: str) -> dict[str, str]:
        return {
            "action_phrase": action.strip(),
            "business_object": obj.strip(),
            "business_value": value.strip(),
        }

    flow_rewrite_map: dict[str, tuple[str, str, str]] = {
        "emergency intake": (
            "record emergency intake",
            "Emergency Intake",
            "urgent arrivals are registered safely and quickly",
        ),
        "follow-up recommendation": (
            "document follow-up recommendations",
            "Follow-up Recommendation",
            "care continuity is clearly communicated",
        ),
        "critical result flagging": (
            "flag critical lab results",
            "Critical Lab Result",
            "urgent abnormalities are escalated quickly",
        ),
        "prescription generation": (
            "generate a prescription",
            "Prescription",
            "medication orders are issued accurately",
        ),
        "invoice generation": (
            "generate an invoice",
            "Invoice",
            "charges are billed accurately",
        ),
        "role-based access control": (
            "configure role-based access controls",
            "Access Control Policy",
            "patient data remains protected",
        ),
        "token and queue management": (
            "manage appointment tokens and queue order",
            "Queue Token",
            "patient flow remains orderly and visible",
        ),
        "consent tracking": (
            "record patient consent decisions",
            "Consent Record",
            "privacy choices remain auditable",
        ),
        "returning patient lookup": (
            "find returning patient records",
            "Patient Record",
            "repeat visits are handled quickly",
        ),
        "walk-in patient handling": (
            "register walk-in patients",
            "Walk-in Registration",
            "unscheduled arrivals are processed efficiently",
        ),
        "insurance claim tagging": (
            "tag encounters for insurance claims",
            "Insurance Claim",
            "payer workflows remain accurate",
        ),
        "dispense history": (
            "review medication dispense history",
            "Dispense History",
            "prior dispensing remains traceable",
        ),
        "reschedule appointment": (
            "reschedule an appointment",
            "Appointment",
            "visit timing stays accurate",
        ),
    }
    normalized_flow = _normalize_primary_flow(low)
    if normalized_flow in flow_rewrite_map:
        action, obj, value = flow_rewrite_map[normalized_flow]
        return _make(action, obj, value)

    # Hospital-aware mappings first.
    if "lab test ordering" in low:
        return _make(
            "order lab tests",
            "Order Lab Tests",
            "diagnostic requests are queued accurately and clinicians receive traceable test orders",
        )
    if "doctor schedule setup" in low:
        return _make(
            "set up doctor schedules",
            "Set Up Doctor Schedules",
            "provider availability is published accurately for downstream appointment booking",
        )
    if "sample collection tracking" in low:
        return _make(
            "track sample collection status",
            "Track Sample Collection",
            "sample custody is visible end-to-end and collection delays are detected early",
        )
    if "bed allocation" in low:
        return _make(
            "allocate inpatient beds",
            "Allocate Inpatient Beds",
            "admitted patients are placed in suitable beds without handoff delays",
        )
    if "ward transfer" in low:
        return _make(
            "transfer patients across wards",
            "Transfer Patients Across Wards",
            "care teams maintain continuity during intra-hospital transfers",
        )
    if "admission approval" in low:
        return _make(
            "approve patient admissions",
            "Approve Patient Admissions",
            "inpatient admissions are authorized with complete clinical and administrative checks",
        )
    if "discharge processing" in low:
        return _make(
            "process patient discharges",
            "Process Patient Discharges",
            "patients leave with complete instructions, medications, and follow-up readiness",
        )
    if "insurance claim tagging" in low:
        return _make(
            "tag encounters for insurance claims",
            "Tag Insurance Claims",
            "claim-ready encounters move to billing with correct payer routing",
        )
    if "dispense history" in low:
        return _make(
            "review medicine dispense history",
            "Review Dispense History",
            "dispensing events remain traceable for medication safety and refill decisions",
        )
    if "substitution warning" in low:
        return _make(
            "validate substitution warnings",
            "Validate Medicine Substitution Warnings",
            "substitutions are clinically safe and pharmacist-approved before dispensing",
        )
    if "consent tracking" in low:
        return _make(
            "track patient consent status",
            "Track Patient Consent",
            "privacy-sensitive operations proceed only with valid and auditable consent records",
        )
    if "download invoices" in low:
        return _make(
            "download billing invoices",
            "Download Billing Invoices",
            "patients and staff retrieve accurate invoices without billing reconciliation delays",
        )
    if "view appointments" in low:
        return _make(
            "view appointments",
            "View Appointments",
            "upcoming visits are visible for planning and scheduling changes",
        )
    if "view lab reports" in low:
        return _make(
            "view lab reports",
            "View Lab Reports",
            "diagnostic results are visible for timely treatment decisions",
        )
    if "view prescriptions" in low:
        return _make(
            "view prescriptions",
            "View Prescriptions",
            "active medications are reviewed accurately before care actions",
        )
    if "cancel appointment" in low:
        return _make(
            "cancel appointments",
            "Cancel Appointments",
            "canceled slots are released immediately and no-show risk is reduced",
        )
    if "reschedule appointment" in low:
        return _make(
            "reschedule appointments",
            "Reschedule Appointments",
            "visit times are adjusted without creating slot conflicts",
        )
    if "returning patient lookup" in low:
        return _make(
            "look up returning patient records",
            "Look Up Returning Patient Records",
            "existing patient records are retrieved quickly for safe continuity of care",
        )
    if "walk-in patient handling" in low:
        return _make(
            "handle walk-in patient intake",
            "Handle Walk-In Patient Intake",
            "unscheduled arrivals are triaged and routed without front-desk bottlenecks",
        )
    if "reminder" in low or "notification" in low:
        return _make(
            "send appointment and care reminders",
            "Send Care Reminders",
            "patients receive timely reminders that reduce no-shows and missed follow-ups",
        )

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
        f"manage {cleaned}",
        cleaned.title(),
        f"{journey_label} work is completed accurately with full audit traceability by {actor}",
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
    "execute:",
]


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

    for key in sorted(groups.keys()):
        items = groups[key]
        if len(items) == 1:
            output.append(items[0])
            continue
        duplicates_found += max(0, len(items) - 1)

        def _score(story: dict[str, Any]) -> tuple[float, float, int, int, int, int]:
            hints = dict(story.get("trace_hints") or {})
            flags = {str(x or "").strip().lower() for x in list(story.get("genericity_flags") or [])}
            non_shell = 1 if "repair_shell" not in flags else 0
            return (
                float(non_shell),
                float(story.get("specificity_score") or 0.0),
                len(list(story.get("ac") or [])),
                len(list(hints.get("api_hints") or [])),
                len(list(story.get("selected_flow_refs") or [])),
                len(str(story.get("story") or "")),
            )

        best_idx, best_story = max(items, key=lambda x: _score(x[1]))
        merged = dict(best_story)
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

    output.sort(key=lambda x: x[0])
    return [s for _, s in output], {
        "duplicates_found": int(duplicates_found),
        "duplicates_collapsed": int(duplicates_found),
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


_CRITICAL_REQUIRED_FLOWS = {
    "walk-in patient handling",
    "returning patient lookup",
    "cancel appointment",
    "reschedule appointment",
    "consent tracking",
    "discharge processing",
    "insurance claim tagging",
    "substitution warning",
    "critical result flagging",
    "appointment reminders",
}

_NORMAL_PRIORITY_FLOWS = {
    "dispense history",
    "payment receipt generation",
    "follow-up recommendation",
    "token and queue management",
}


def _flow_priority(
    flow: str,
    *,
    from_selected_flows: bool,
) -> str:
    low = str(flow or "").lower().strip()
    if low in _CRITICAL_REQUIRED_FLOWS:
        return "critical"
    if low in _NORMAL_PRIORITY_FLOWS:
        return "normal"
    if from_selected_flows:
        return "normal"
    return "supporting"


def _build_required_flow_catalog(
    rich_capabilities: list[dict[str, Any]] | None,
    journey_catalog: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for cap in list(rich_capabilities or []):
        cap_name = str(cap.get("label") or cap.get("name") or cap.get("module_id") or "").strip()
        if not cap_name:
            continue
        selected_flows = [str(f or "").strip() for f in list(cap.get("selected_flows") or []) if str(f or "").strip()]
        custom_flows = [str(f or "").strip() for f in list(cap.get("custom_flows") or []) if str(f or "").strip()]
        flows = list(selected_flows) + list(custom_flows)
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
            )
            rows.append(
                {
                    "flow": flow,
                    "flow_norm": flow_norm,
                    "capability_name": cap_name,
                    "journey": flow_journey,
                    "priority": _flow_priority(flow, from_selected_flows=from_selected),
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
    target_story_count: int,
    core_journeys: list[str],
    context_pack: dict[str, Any] | None,
) -> tuple[list[dict[str, Any]], dict[str, Any], int]:
    out = list(stories or [])
    coverage = _flow_coverage_summary(out, required_flows)
    missing = list(coverage.get("missing_flows") or [])
    if not missing:
        return out, coverage, 0

    by_flow = {_normalize_primary_flow(str(r.get("flow") or "")): r for r in list(required_flows or [])}
    missing_records = [
        by_flow.get(_normalize_primary_flow(flow))
        for flow in missing
        if by_flow.get(_normalize_primary_flow(flow))
    ]
    missing_records = [r for r in missing_records if r]
    prio_rank = {"critical": 0, "normal": 1, "supporting": 2}
    missing_records.sort(
        key=lambda r: (
            prio_rank.get(str(r.get("priority") or "supporting"), 2),
            str(r.get("journey") or ""),
            str(r.get("flow") or ""),
        )
    )

    domain = str((context_pack or {}).get("domain") or "").strip().lower() or None
    created = 0
    critical_created = 0

    def _make_repair_story(*, flow_refs: list[str], primary: dict[str, Any], journey: str) -> dict[str, Any]:
        primary_priority = str(primary.get("priority") or "supporting")
        if not flow_refs:
            return {}
        persona = _preferred_persona_for_flow(
            flow_refs=flow_refs,
            allowed_personas=allowed_personas,
            journey=journey,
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
        return _repair_story_shape_for_journey(
            repair_story,
            journey=str(repair_story.get("journey") or ""),
            persona=str(repair_story.get("persona") or ""),
            domain=domain,
        )

    # Critical flows must be standalone before any grouped coverage.
    for rec in [r for r in missing_records if str(r.get("priority") or "supporting") == "critical"]:
        flow = str(rec.get("flow") or "").strip()
        if not flow:
            continue
        journey = str(rec.get("journey") or "").strip()
        repaired = _make_repair_story(flow_refs=[flow], primary=rec, journey=journey)
        if not repaired:
            continue
        out.append(repaired)
        created += 1
        critical_created += 1

    slots = max(0, int(target_story_count or 0) - len(out))

    non_critical = [r for r in missing_records if str(r.get("priority") or "supporting") != "critical"]
    grouped: dict[str, list[dict[str, Any]]] = {}
    for rec in non_critical:
        journey = str(rec.get("journey") or "").strip()
        grouped.setdefault(journey, []).append(rec)
    group_items = sorted(grouped.items(), key=lambda kv: (kv[0], len(kv[1])))

    for journey, recs in group_items:
        if slots <= 0:
            break
        bundled = recs[:3]
        primary = bundled[0]
        flow_refs = [str(r.get("flow") or "").strip() for r in bundled if str(r.get("flow") or "").strip()]
        repaired = _make_repair_story(flow_refs=flow_refs, primary=primary, journey=journey)
        if not repaired:
            continue
        out.append(repaired)
        created += 1
        slots -= 1

    # If no slots left, merge remaining missing non-critical flows into matching existing stories.
    if slots <= 0:
        for rec in non_critical:
            flow = str(rec.get("flow") or "").strip()
            journey = str(rec.get("journey") or "").strip()
            if not flow:
                continue
            for idx, story in enumerate(out):
                if journey and str(story.get("journey") or "").strip() != journey:
                    continue
                refs = [str(x or "").strip() for x in list(story.get("selected_flow_refs") or []) if str(x or "").strip()]
                ref_norms = {_normalize_primary_flow(x) for x in refs}
                if _normalize_primary_flow(flow) in ref_norms or len(refs) >= 3:
                    continue
                story = dict(story)
                story["selected_flow_refs"] = refs + [flow]
                out[idx] = story
                break

    coverage = _flow_coverage_summary(out, required_flows)
    coverage["repair_story_count"] = created
    return out, coverage, critical_created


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


def _default_title_action_object(story: dict[str, Any]) -> str:
    primary_flow = str((list(story.get("selected_flow_refs") or []) or [""])[0]).strip()
    if primary_flow:
        actor = str(story.get("persona") or "User").strip() or "User"
        journey = str(story.get("journey") or "workflow")
        return str(_realize_flow_phrase(primary_flow, actor, journey).get("business_object") or primary_flow).strip()
    primary_action = str(story.get("primary_action") or "").strip().lower()
    if primary_action:
        return f"{primary_action} {_journey_label(str(story.get('journey') or 'workflow')).lower()}"
    return f"manage {_journey_label(str(story.get('journey') or 'workflow')).lower()}"


def _sanitize_story_title(
    story: dict[str, Any],
    allowed_personas: list[str],
) -> tuple[dict[str, Any], bool]:
    out = dict(story or {})
    actor = str(out.get("persona") or "User").strip() or "User"
    title = str(out.get("title") or "").strip()
    primary_flow = str((list(out.get("selected_flow_refs") or []) or [""])[0]).strip()
    protected_tokens = {
        t.lower()
        for t in re.findall(r"[A-Za-z0-9]+", f"{primary_flow} {_default_title_action_object(out)}")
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
        title_rest = _default_title_action_object(out)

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
        fallback_tokens = _dedupe_title_tokens(re.findall(r"[A-Za-z0-9]+", _default_title_action_object(out)))
        fallback_tokens = [t for t in fallback_tokens if t.lower() not in persona_tokens] or fallback_tokens
        tokens = fallback_tokens if len(fallback_tokens) >= 2 else (fallback_tokens + [_journey_label(str(out.get("journey") or "workflow")).split(" ")[0]])
    cleaned_rest = " ".join(t.title() for t in tokens if t).strip()
    new_title = f"{actor} {cleaned_rest}".strip()
    changed = new_title != title
    out["title"] = new_title
    return out, changed


def _sanitize_story_text_persona(story: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    out = dict(story or {})
    actor = str(out.get("persona") or "User").strip() or "User"
    journey = str(out.get("journey") or "workflow").strip() or "workflow"
    primary_flow = str((list(out.get("selected_flow_refs") or []) or [""])[0]).strip()
    realized = _realize_flow_phrase(primary_flow, actor, journey) if primary_flow else {}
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
    )
    primary_flow: str = flows[0] if flows else cap_name.lower()
    realized = _realize_flow_phrase(primary_flow, persona, journey_slug)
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
    }

    original_persona = str(out.get("persona") or "").strip()
    if allowed_personas and original_persona not in set(allowed_personas):
        journey = str(out.get("journey") or "")
        out["persona"] = _preferred_persona_for_flow(
            flow_refs=list(out.get("selected_flow_refs") or []),
            allowed_personas=allowed_personas,
            journey=journey,
        )
        if out["persona"] != original_persona:
            summary["personas_repaired"] = 1

    before_value = str(out.get("business_value") or "")
    out = _repair_generic_story(out)
    after_value = str(out.get("business_value") or "")
    if before_value != after_value:
        summary["business_values_repaired"] = 1

    out, semantic_summary = _repair_story_semantics_all_fields(
        out,
        allowed_personas=allowed_personas,
        domain=domain,
    )
    summary["story_repairs"] = int(semantic_summary.get("story_repairs") or 0)
    summary["objective_repairs"] = int(semantic_summary.get("objective_repairs") or 0)
    summary["ac_repairs"] = int(semantic_summary.get("ac_repairs") or 0)
    summary["business_value_repairs"] = int(semantic_summary.get("business_value_repairs") or 0)
    summary["actor_language_repairs"] += int(semantic_summary.get("actor_language_repairs") or 0)
    if summary["business_value_repairs"] > 0:
        summary["business_values_repaired"] = 1

    out, role_repairs = _align_story_role_language(out, allowed_personas)
    if role_repairs > 0:
        summary["role_language_repairs"] = role_repairs
        summary["actor_language_repairs"] += role_repairs

    out, object_repairs = _repair_actor_object_placeholders(out, domain=domain)
    if object_repairs > 0:
        summary["object_placeholder_repairs"] = object_repairs

    primary_flow = str((list(out.get("selected_flow_refs") or []) or [""])[0]).strip()
    raw_flow_norm = _normalize_primary_flow(primary_flow)
    before_story_norm = _normalize_key(str(out.get("story") or ""))

    out, title_changed = _sanitize_story_title(out, allowed_personas)
    if title_changed:
        summary["titles_repaired"] = 1

    out, story_changed = _sanitize_story_text_persona(out)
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
        }
        _mock_polished: list[dict[str, Any]] = []
        for _s in list(_mock_stories or []):
            _p, _sum = _polish_af_story(
                _s,
                allowed_personas=_mock_allowed_personas,
                domain=str((context_pack or {}).get("domain") or "").strip().lower() or None,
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
        f"1. Generate exactly {_target_stories} stories total.\n"
        f"2. Every story MUST have a 'journey' field set to one of the canonical journey IDs below.\n"
        f"3. Distribute stories ACROSS ALL {_n_journeys} journeys - at most 3 stories per journey.\n"
        "4. Each story MUST use a different 'persona' from the personas list where possible.\n"
        "5. NEVER use domain_pack.journey ('labs' etc.) as the sole journey - use context_pack.core_journeys.\n"
        "6. The `persona` field MUST exactly match the role in 'As a <persona>, I want...' in the `story` field.\n"
        "   e.g. story='As a Lab Technician, I want...' -> persona='Lab Technician' (not 'Doctor' or 'User').\n\n"
        "## REQUIRED JOURNEY COVERAGE (MANDATORY)\n"
        "You must produce at least one story for each required journey listed below.\n"
        "Do not omit any journey.\n"
        "Required journeys:\n"
        f"{_required_journeys_block}\n\n"
        "## CANONICAL JOURNEY CATALOG\n"
        "The 'journey' field must be exactly one catalog id below. "
        "Do NOT create new journey names, do NOT use '<capability>_management', "
        "and do NOT use capability/module labels as journeys. "
        "Capability/module labels belong in capability_name, never in journey.\n"
        f"{_journey_catalog_block}\n\n"
        "## EVIDENCE GROUNDING CONTRACT (MANDATORY)\n"
        "Every story must visibly align to at least one retrieved evidence item.\n"
        "Reuse domain terminology from evidence where appropriate.\n"
        "Each story must include 1-3 evidence_ids via links.rag_hit_ids.\n"
        "If no evidence supports a story, do not generate that story.\n\n"
        f"{_evidence_prompt_block}\n\n"
        "## STORY QUALITY CONTRACT (MANDATORY)\n"
        "1. Title format: '<Persona> <Business Action> <Business Object>' (non-generic, no placeholders).\n"
        "2. Story format: 'As a <persona>, I want <concrete action>, so that <business outcome>.'\n"
        "3. Objective must be concrete and operational (avoid vague lines like improve efficiency/help users).\n"
        "4. Flow must represent realistic operational workflow steps, not generic UI statements.\n"
        "5. Every AC must be measurable and testable with role/validation/state/audit/SLA signals.\n"
        "6. Do NOT emit NFR-only stories (availability, backup, recovery, performance, scalability, uptime).\n\n"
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
        f"required_journeys: {_core_journeys}\n"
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
    _domain_id = str((context_pack or {}).get("domain") or "").strip() or None
    _journey_seen: dict[str, int] = {}
    _persona_out_of_set = 0
    _journey_persona_rewrites = 0

    if _allowed_personas:
        for _s in stories_list:
            _journey = str(_s.get("journey") or "").strip()
            _raw_persona = str(_s.get("persona") or "").strip()
            _resolved, _mapped, _reason = resolve_persona_to_canonical(
                raw_role=_raw_persona,
                allowed_roles=sorted(_allowed_personas),
                domain_id=_domain_id,
            )
            if _resolved not in _allowed_personas:
                _persona_out_of_set += 1
                _allowed_for_j = _journey_allowed_personas_for_af(_journey, _allowed_personas)
                _idx = _journey_seen.get(_journey, 0)
                _resolved = _allowed_for_j[_idx % len(_allowed_for_j)] if _allowed_for_j else _allowed_personas[0]

            _allowed_for_j = _journey_allowed_personas_for_af(_journey, _allowed_personas)
            if _allowed_for_j and _resolved not in _allowed_for_j:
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
                _allowed_for_j = _journey_allowed_personas_for_af(_journey, _allowed_personas)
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
        )

        for _idx, _s in enumerate(stories_list):
            _journey = str(_s.get("journey") or "").strip()
            if _journey:
                _s["journey"] = canonicalize_journeys([_journey])[0]
            if _core_journeys and str(_s.get("journey") or "").strip() not in _core_journeys:
                _s["journey"] = _core_journeys[_idx % len(_core_journeys)]
            if _allowed_personas:
                _allowed_for_j = _journey_allowed_personas_for_af(str(_s.get("journey") or ""), _allowed_personas)
                _persona = str(_s.get("persona") or "").strip()
                if _persona not in _allowed_for_j:
                    _s["persona"] = _allowed_for_j[_idx % len(_allowed_for_j)] if _allowed_for_j else _allowed_personas[0]
            stories_list[_idx] = _repair_story_shape_for_journey(
                _s,
                journey=str(_s.get("journey") or ""),
                persona=str(_s.get("persona") or ""),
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
    stories_list = [_ensure_story_trace_hints(_s) for _s in stories_list]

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
    stories_list = [_ensure_story_trace_hints(_s) for _s in stories_list]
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
    _cap_journey_map = _build_capability_journey_map(rich_capabilities, _journey_catalog)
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
                    _fallback = _story_from_capability(_cap_info, _allowed_personas)
                    _fallback = _attach_story_evidence(_fallback, _rag_hits, k=2)
                    _fallback = _ensure_story_trace_hints(_fallback)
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
    _required_flows = _build_required_flow_catalog(rich_capabilities, _journey_catalog)
    _flow_coverage_pre = _flow_coverage_summary(stories_list, _required_flows)
    stories_list, _flow_coverage_post, _critical_flow_story_repairs = _complete_missing_flows_with_repair_stories(
        stories=stories_list,
        required_flows=_required_flows,
        allowed_personas=_allowed_personas,
        target_story_count=int(max_stories or _target_stories),
        core_journeys=_core_journeys,
        context_pack=context_pack,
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
    stories_list = [_ensure_story_trace_hints(_s) for _s in stories_list]
    _final_polished: list[dict[str, Any]] = []
    for _s in list(stories_list or []):
        _p, _ = _polish_af_story(
            _s,
            allowed_personas=_allowed_personas,
            domain=str((context_pack or {}).get("domain") or "").strip().lower() or None,
        )
        _final_polished.append(_p)
    stories_list = _final_polished
    for _s in stories_list:
        _spec_score, _spec_flags = score_story_specificity(_s)
        _s["specificity_score"] = _spec_score
        _s["genericity_flags"] = _spec_flags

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
    }
    _polished_stories: list[dict[str, Any]] = []
    for _s in list(stories_list or []):
        _polished, _summary = _polish_af_story(
            _s,
            allowed_personas=_allowed_personas,
            domain=str((context_pack or {}).get("domain") or "").strip().lower() or None,
        )
        _polished_stories.append(_polished)
        for _k in list(_story_polish_summary.keys()):
            _story_polish_summary[_k] += int(_summary.get(_k) or 0)
    stories_list = _polished_stories

    stories_list, _ba_af_duplicate_summary = _collapse_duplicate_stories(stories_list)
    stories_list = _priority_trim_stories(
        stories=stories_list,
        required_flows=_required_flows,
        target_story_count=int(max_stories or _target_stories),
    )
    _flow_coverage_post = _flow_coverage_summary(stories_list, _required_flows)
    _flow_coverage_post["repair_story_count"] = int(_flow_repair_story_count or 0)
    _ba_af_flow_stability_summary = _build_flow_stability_summary(
        required_flows=_required_flows,
        coverage=_flow_coverage_post,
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
    stories_list = [_ensure_story_trace_hints(_s) for _s in stories_list]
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
