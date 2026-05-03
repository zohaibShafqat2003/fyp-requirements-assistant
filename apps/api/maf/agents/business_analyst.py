# -*- coding: utf-8 -*-
from __future__ import annotations

from time import perf_counter
from typing import Any

from orchestrator.trace import emit_trace

from maf.agents._schema_guard import canonicalize_stories
from maf.agents.normalize_guard import resolve_persona_to_canonical
from maf.utils.nfr_quarantine import looks_like_nfr_story as quarantine_looks_like_nfr_story
from validate.nfr_linker import auto_link_nfrs


import logging


logger = logging.getLogger(__name__)

NFR_KEYWORDS: set[str] = {
    "availability",
    "performance",
    "latency",
    "uptime",
    "backup",
    "recovery",
    "scalability",
    "throughput",
    "resilience",
    "monitoring",
    "reliability",
    "response time",
    "p95",
    "p99",
    "redundancy",
    "concurrent",
    "concurrent load",
    "throughput",
    "system monitoring",
}

_NFR_STRONG_PHRASES: tuple[str, ...] = (
    "response time",
    "p95",
    "p99",
    "scalability",
    "uptime",
    "redundancy",
    "concurrent load",
    "concurrent users",
    "throughput",
    "system monitoring",
    "availability monitoring",
    "notification redundancy",
)

_NFR_JOURNEY_BLOCKLIST: set[str] = {
    "availability",
    "performance",
    "backup",
    "recovery",
}

GENERIC_PATTERNS: list[str] = [
    "utc timestamp",
    "actor id",
    "unauthorized attempts return 403",
    "reason code",
    "audit log",
]

# Sprint 5F — specificity scoring constants
MIN_SPECIFICITY_SCORE: float = 0.75

SPECIFIC_VERBS: frozenset[str] = frozenset({
    "admit", "discharge", "triage", "dispense", "prescribe", "schedule", "escalate",
    "authorize", "reconcile", "invoice", "reimburse", "enrol", "allocate", "transfer",
    "process", "verify", "validate", "submit", "review", "approve", "flag",
    "book", "cancel", "enter", "generate", "monitor", "update", "view", "access",
    "register", "track", "download", "reschedule", "record", "configure",
})

GENERIC_TITLE_PATTERNS: tuple[str, ...] = (
    "manage ", "view ", "access ", "handle ", "work with ", "use ",
    "interact with ", "deal with ", "perform ", "do ",
)

GENERIC_VALUE_PATTERNS: tuple[str, ...] = (
    "operations stay reliable", "outcomes remain reliable", "things work",
    "process is smooth", "work is done", "tasks are completed",
    "workflow is supported", "users are helped",
)


def _is_nfr_topic(title: str, story_text: str) -> bool:
    low_title = str(title or "").strip().lower()
    low_story = str(story_text or "").strip().lower()
    merged = f"{low_title} {low_story}".strip()
    if any(p in merged for p in _NFR_STRONG_PHRASES):
        operational_verbs = (
            "schedule an appointment",
            "book an appointment",
            "record clinical",
            "enter lab",
            "dispense medication",
            "generate an invoice",
            "register patient",
        )
        if not any(v in merged for v in operational_verbs):
            return True
    if any(k in merged for k in NFR_KEYWORDS):
        infra = ("system", "infrastructure", "server", "database", "service", "platform", "runtime")
        business = (
            "appointment",
            "admission",
            "patient",
            "billing",
            "invoice",
            "prescription",
            "dispens",
            "lab",
            "clinical",
            "triage",
            "bed",
            "dashboard",
            "report",
            "analytics",
            "workflow",
            "operations",
        )
        # Business analytics stories may legitimately mention "performance".
        if "performance dashboard" in merged or "performance report" in merged:
            return False
        # NFR leakage usually has infra language and weak business workflow signal.
        return any(i in merged for i in infra) and not any(b in merged for b in business)
    return False


def looks_like_nfr_story(title: str, journey: str, tags: list[str], story: str) -> bool:
    merged = " ".join(
        [
            str(title or ""),
            str(journey or ""),
            str(story or ""),
            " ".join(str(t) for t in list(tags or [])),
        ]
    ).strip().lower()
    if str(journey or "").strip().lower() in _NFR_JOURNEY_BLOCKLIST:
        return True
    if any(k in merged for k in NFR_KEYWORDS):
        # Keep journey/business-heavy operational stories in stories[].
        return _is_nfr_topic(title, story)
    return False


def _looks_like_nfr_story_record(
    story: dict[str, Any],
    *,
    allowed_journeys: set[str] | None = None,
) -> tuple[bool, str | None]:
    return quarantine_looks_like_nfr_story(story, allowed_journeys=allowed_journeys)


def _is_valid_story(story_text: str) -> bool:
    low = str(story_text or "").strip().lower()
    return low.startswith("as a ") and " i want to " in low and " so that " in low


def _rewrite_story(*, persona: str, action_phrase: str, value: str) -> str:
    actor = str(persona or "User").strip() or "User"
    action = str(action_phrase or "manage operations").strip().lower()
    business_value = str(value or "operations stay reliable").strip().lower()
    return f"As a {actor}, I want to {action}, so that {business_value}."


def _enrich_story_goal(goal: str, journey: str) -> str:
    base = str(goal or "").strip()
    if not base:
        return base
    if journey == "appointment_management" and "emergency override" not in base.lower():
        return f"{base} with slot conflict validation and emergency override handling"
    if journey == "lab_management" and "critical result escalation" not in base.lower():
        return f"{base} with sample mismatch checks and critical result escalation"
    if journey == "transaction_processing" and "settlement exception" not in base.lower():
        return f"{base} with settlement exception handling and payment authorization checks"
    return base


def _normalize_persona(raw_persona: str) -> str:
    return str(raw_persona or "").strip().lower()


def _normalize_journey(raw_journey: str) -> str:
    return _normalize_rag_journey_id(str(raw_journey or ""))


def normalize_ac(ac: str) -> str:
    return str(ac or "").strip().lower()


def dedupe_acs(acs: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for ac in list(acs or []):
        norm = normalize_ac(ac)
        if not norm or norm in seen:
            continue
        seen.add(norm)
        out.append(str(ac).strip())
    return out


def generic_pattern_count(acs: list[str]) -> int:
    text = " ".join(str(a) for a in list(acs or [])).lower()
    return sum(1 for p in GENERIC_PATTERNS if p in text)


def _reduce_generic_ac_density(acs: list[str], *, journey: str, min_keep: int = 3) -> list[str]:
    out = dedupe_acs(acs)
    if len(out) <= min_keep:
        return out

    # Compliance-heavy journeys can legitimately carry denser controls.
    if journey in {"audit_and_compliance", "record_management"}:
        return out

    while len(out) > min_keep and generic_pattern_count(out) > 2:
        remove_idx = None
        for idx in range(len(out) - 1, -1, -1):
            low = out[idx].lower()
            if any(p in low for p in GENERIC_PATTERNS):
                remove_idx = idx
                break
        if remove_idx is None:
            break
        out.pop(remove_idx)
    return out


def _nfr_category_from_story(story: dict[str, Any]) -> str:
    merged = " ".join(
        [
            str(story.get("journey") or ""),
            str(story.get("title") or ""),
            str(story.get("story") or ""),
        ]
    ).lower()
    if "availability" in merged or "uptime" in merged:
        return "availability"
    if "performance" in merged or "latency" in merged or "throughput" in merged or "response time" in merged or "p95" in merged or "p99" in merged:
        return "performance"
    if "backup" in merged or "recovery" in merged or "redundancy" in merged:
        return "reliability"
    if "scalability" in merged or "concurrent" in merged:
        return "scalability"
    return "reliability"


def convert_story_to_nfr(story: dict[str, Any]) -> dict[str, Any]:
    category = _nfr_category_from_story(story)
    evidence_ids = list((story.get("links") or {}).get("rag_hit_ids") or [])[:3]
    title = str(story.get("title") or "").strip() or "Derived Non-Functional Requirement"
    statement = (
        "The system shall enforce non-functional controls with measurable thresholds "
        "for reliability, monitoring, and operational resilience."
    )
    if category == "availability":
        statement = (
            "The system shall monitor availability of critical services and alert "
            "on downtime exceeding configured thresholds."
        )
    elif category == "performance":
        statement = (
            "The system shall maintain response-time and throughput targets under "
            "normal operating load with alerting for threshold breaches."
        )
    elif category == "scalability":
        statement = (
            "The system shall scale critical workflows without service degradation "
            "beyond approved response-time thresholds."
        )

    nfr_id = f"NFR-{category.upper()}-{abs(hash((title.lower(), category))) % 10000:04d}"
    return {
        "id": nfr_id,
        "category": category,
        "title": title,
        "statement": statement,
        "metrics": [
            "Monthly uptime >= 99.95%",
            "Critical outage alert <= 5 minutes",
            "P95 response time < 500 ms for key endpoints",
        ],
        "source": "business_analyst",
        "linked_story_ids": [str(story.get("id") or "")] if story.get("id") else [],
        "evidence_ids": evidence_ids,
    }


def validate_story_journey(story: dict[str, Any], allowed_journeys: set[str]) -> bool:
    journey = str(story.get("journey") or "").strip()
    return journey in allowed_journeys


def repair_persona_flow_incoherence(story: dict[str, Any]) -> dict[str, Any]:
    persona = str(story.get("persona") or "").strip()
    title = str(story.get("title") or "").lower()
    flow_text = " ".join(str(x) for x in story.get("flow") or []).lower()
    if persona == "Nurse" and "identity" in title:
        if "patient initiates" in flow_text or "patient provides" in flow_text:
            repaired = dict(story)
            repaired["title"] = "Nurse Identity Verification"
            repaired["story"] = (
                "As a Nurse, I want to verify patient identity, so that patient monitoring "
                "and care actions are performed against the correct patient record."
            )
            repaired["flow"] = [
                "Nurse opens the patient monitoring or intake workspace.",
                "Nurse searches for the patient using MRN, CNIC, wristband, or encounter ID.",
                "System displays matching patient identity details and flags mismatches.",
                "Nurse confirms the patient identity before continuing care actions.",
                "System records the verification event with actor ID, patient ID, UTC timestamp, and correlation ID.",
            ]
            repaired["primary_action"] = "verify"
            repaired["selected_flow_refs"] = ["identity verification"]
            repaired["_repair_key"] = "patient_monitoring|identity verification|nurse"
            return repaired
    return story


def remap_story_to_allowed_journey(story: dict[str, Any], allowed_journeys: set[str]) -> dict[str, Any]:
    if not allowed_journeys:
        return story
    current = str(story.get("journey") or "").strip()
    if current in allowed_journeys:
        return story

    sorted_allowed = sorted(allowed_journeys)
    tags = [str(t).lower() for t in list(story.get("tags") or [])]
    title_story = f"{story.get('title', '')} {story.get('story', '')}".lower()

    for candidate in sorted_allowed:
        c_low = candidate.lower()
        if c_low in title_story:
            return {**story, "journey": candidate}
        if any(c_low.split("_")[0] in tag for tag in tags):
            return {**story, "journey": candidate}
    return {**story, "journey": sorted_allowed[0]}


def lint_ba_story(story: dict[str, Any], allowed_journeys: set[str]) -> list[str]:
    errors: list[str] = []
    if not validate_story_journey(story, allowed_journeys):
        errors.append("invalid_journey")

    text = str(story.get("story") or "")
    if not _is_valid_story(text):
        errors.append("invalid_story_grammar")

    _is_nfr, _ = _looks_like_nfr_story_record(story, allowed_journeys=allowed_journeys)
    if _is_nfr:
        errors.append("nfr_leakage")

    if story.get("journey") in allowed_journeys and not list(story.get("flow") or []):
        errors.append("missing_flow")

    if len(list(story.get("ac") or [])) == 0:
        errors.append("missing_ac")

    return errors

# ── Phase 3: Journey → persona whitelist ──────────────────────────────────────
# Used to detect journey/persona contradictions in generated stories.
# Keys are canonical journey IDs; values are the personas authorised for that journey.
JOURNEY_PERSONA_MAP: dict[str, list[str]] = {
    # hospital
    "appointment_management":       ["Patient", "Receptionist", "Doctor"],
    "audit_and_compliance":         ["Hospital Admin", "Doctor"],
    "clinical_recording":           ["Doctor", "Nurse"],
    "lab_management":               ["Doctor", "Lab Technician", "Nurse"],
    "patient_monitoring":           ["Nurse"],
    "patient_onboarding":           ["Receptionist", "Nurse", "Patient"],
    "prescription_management":      ["Doctor", "Pharmacist", "Nurse"],
    "record_management":            ["Doctor", "Patient", "Hospital Admin"],
    "reporting_analytics":          ["Hospital Admin"],
    "transaction_processing":       ["Billing Officer", "Patient", "Hospital Admin"],
    # generic ops journeys
    "identity_and_access_management": ["Hospital Admin"],
    "system_administration":        ["Hospital Admin"],
    # school
    "academics":                    ["Student", "Teacher", "SchoolAdmin"],
    "admissions":                   ["Student", "SchoolAdmin"],
    "fees":                         ["Student", "SchoolAdmin"],
    # ecommerce
    "browsing":                     ["Customer", "Guest"],
    "checkout":                     ["Customer"],
    "postpurchase":                 ["Customer", "Support", "Seller"],
    "seller_management":            ["Seller", "Support"],
}


def _canonical_brief_role(
    raw_role: str,
    brief_roles: set[str],
    domain_id: str | None = None,
) -> str | None:
    """Resolve a role string to a canonical role present in brief_roles."""
    role = str(raw_role or "").strip()
    if not role:
        return None

    resolved, _mapped, _reason = resolve_persona_to_canonical(
        raw_role=role,
        allowed_roles=sorted(brief_roles),
        domain_id=domain_id,
    )
    return resolved if resolved in brief_roles else None


def _journey_allowed_personas(
    journey: str,
    brief_roles: set[str],
    domain_id: str | None = None,
) -> list[str]:
    """Build a journey-specific allowlist projected onto canonical brief roles."""
    projected: list[str] = []
    seen: set[str] = set()

    def _add(candidate: str) -> None:
        resolved = _canonical_brief_role(candidate, brief_roles, domain_id=domain_id)
        if not resolved:
            return
        key = resolved.lower()
        if key in seen:
            return
        seen.add(key)
        projected.append(resolved)

    for p in JOURNEY_PERSONA_MAP.get(journey, []):
        _add(p)

    low_journey = str(journey or "").lower()
    # Only apply loose keyword hints when explicit journey mapping did not project
    # any persona. This avoids over-broad role lists that dilute coverage quality.
    if not projected:
        if "appointment" in low_journey:
            for p in ["Patient", "Receptionist", "Doctor"]:
                _add(p)
        if "audit" in low_journey or "compliance" in low_journey:
            for p in ["Hospital Admin", "Doctor"]:
                _add(p)
        if "clinical" in low_journey:
            for p in ["Doctor", "Nurse"]:
                _add(p)
        if "lab" in low_journey:
            for p in ["Doctor", "Lab Technician", "Nurse"]:
                _add(p)
        if "monitor" in low_journey:
            for p in ["Nurse", "Doctor"]:
                _add(p)
        if "onboard" in low_journey or "admission" in low_journey:
            for p in ["Receptionist", "Nurse", "Patient"]:
                _add(p)
        if "prescription" in low_journey or "pharmacy" in low_journey:
            for p in ["Doctor", "Pharmacist", "Nurse"]:
                _add(p)
        if "record" in low_journey:
            for p in ["Doctor", "Patient", "Hospital Admin"]:
                _add(p)
        if "report" in low_journey or "analytics" in low_journey:
            for p in ["Hospital Admin"]:
                _add(p)
        if "transaction" in low_journey or "billing" in low_journey:
            for p in ["Billing Officer", "Patient", "Hospital Admin"]:
                _add(p)

    # If no journey-specific projection exists, defer to all canonical brief roles.
    if not projected:
        return sorted(brief_roles)
    return projected


def _validate_story_persona(
    story: dict,
    brief_roles: set[str],
    domain_id: str | None = None,
) -> dict | None:
    """Phase 3 persona validation.

        Resolution order:
            1. Exact match against brief roles → accept as-is.
            2. Central canonical resolver (alias to allowed role) → remap and log.
            3. Reject — no silent catalog/ontology fallback.

    Also logs a warning if the resolved persona is not in JOURNEY_PERSONA_MAP
    for that story's journey (contradiction check — non-blocking).
    """
    persona = str(story.get("persona") or "").strip()
    resolved, was_mapped, reason = resolve_persona_to_canonical(
        raw_role=persona,
        allowed_roles=sorted(brief_roles),
        domain_id=domain_id,
    )
    if resolved not in brief_roles:
        logger.warning("story_persona_unresolved: '%s' reason=%s", persona, reason)
        return None
    if was_mapped:
        logger.info("story_persona_canonicalized: '%s' -> '%s' reason=%s", persona, resolved, reason)

    story = {**story, "persona": resolved}

    # Contradiction check (non-blocking)
    journey = str(story.get("journey") or "").strip()
    journey_allowed = _journey_allowed_personas(journey, brief_roles, domain_id=domain_id)
    if journey_allowed and resolved not in journey_allowed:
        logger.warning(
            "story_journey_persona_conflict: journey=%s persona=%s allowed=%s",
            journey, resolved, journey_allowed,
        )

    return story


# ── Coverage contract ──────────────────────────────────────────────────────────
# BA must spread stories across ALL core_journeys.
# Generating more per journey then clamping causes alphabetic collapse.
# Instead we generate exactly STORIES_PER_JOURNEY per journey (round-robin roles)
# up to MAX_JOURNEYS, giving STORIES_PER_JOURNEY * MAX_JOURNEYS total stories.
STORIES_PER_JOURNEY: int = 2   # 2 stories per journey
MAX_JOURNEYS: int = 12         # cap at 12 journeys  → max 24 stories total
BA_MAX_STORIES: int = STORIES_PER_JOURNEY * MAX_JOURNEYS

REQUIRED_STORY_SLOTS: list[dict[str, str]] = [
    {"journey": "patient_onboarding", "persona": "Nurse", "theme": "triage"},
    {"journey": "patient_onboarding", "persona": "Receptionist", "theme": "bed_allocation"},
    {"journey": "transaction_processing", "persona": "Billing Officer", "theme": "insurance_claim"},
    {"journey": "prescription_management", "persona": "Pharmacist", "theme": "dispensing"},
]


def _is_benchmark_mode(context_pack: dict[str, Any] | None) -> bool:
    cp = dict(context_pack or {})
    explicit = cp.get("benchmark_mode")
    if isinstance(explicit, bool):
        return explicit
    title = str(cp.get("title") or "").strip().lower()
    scope = str(cp.get("scope") or "").strip().lower()
    return ("benchmark" in title) or ("benchmark" in scope)


def _roles_from_agent_kit(agent_kit: dict[str, Any] | None) -> list[str]:
    roles: list[str] = []
    if not agent_kit:
        return roles
    for a in (agent_kit.get("agents") or []):
        r = (a.get("role") or "").strip()
        if r:
            roles.append(r)

    out: list[str] = []
    seen: set[str] = set()
    for r in roles:
        k = r.lower()
        if k in seen:
            continue
        seen.add(k)
        out.append(r)
    return out


def _journeys(context_pack: dict[str, Any] | None) -> list[str]:
    """Return canonical journey list from context_pack, never from domain_pack."""
    journeys = list((context_pack or {}).get("core_journeys") or [])
    journeys = [str(j).strip() for j in journeys if str(j).strip()]
    return journeys or ["core_workflow"]


def _evidence_ids_from_rag_ids(rag_ids: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for rid in rag_ids:
        v = str(rid).strip()
        if not v or v in seen:
            continue
        seen.add(v)
        out.append(v)
    return out


def _grounding_status_for_evidence(evidence_ids: list[str]) -> str:
    return "supported" if evidence_ids else "unverified"


_RAG_JOURNEY_ALIAS_MAP: dict[str, str] = {
    "opd_consultation": "appointment_management",
    "approvals_compliance": "audit_and_compliance",
    "doctor_consultation_record": "clinical_recording",
    "diagnostics_lab": "lab_management",
    "lab_sample_collection": "lab_management",
    "insurance_claim_processing": "transaction_processing",
    "emergency_intake": "patient_onboarding",
    "ipd": "patient_onboarding",
}


_RAG_SIGNAL_KEYWORDS: dict[str, tuple[str, ...]] = {
    "compliance": ("compliance", "policy", "regulated", "hipaa", "audit"),
    "rbac": ("rbac", "role-based", "permission", "authorized", "access control"),
    "validation": ("validate", "validation", "verify", "verification", "duplicate", "constraint"),
    "alert": ("critical", "alert", "flag", "escalat", "abnormal"),
    "sla": ("latency", "p95", "p99", "seconds", "within", "turnaround"),
    "insurance": ("insurance", "claim", "coverage", "adjudication"),
    "allergy": ("allergy", "interaction", "contraindication"),
    "queue": ("queue", "waitlist", "triage", "priority"),
    "payment": ("payment", "invoice", "settlement", "refund"),
}


def _normalize_rag_journey_id(raw_journey: str) -> str:
    value = str(raw_journey or "").strip().lower().replace("-", "_").replace(" ", "_")
    return _RAG_JOURNEY_ALIAS_MAP.get(value, value)


def _text_from_rag_hit(hit: dict[str, Any]) -> str:
    tags = " ".join(str(t) for t in list(hit.get("tags") or []))
    return " ".join(
        [
            str(hit.get("title") or ""),
            str(hit.get("snippet") or ""),
            tags,
            str(hit.get("journey") or ""),
            str(hit.get("persona") or ""),
        ]
    ).strip().lower()


def _signal_flags_for_text(text: str) -> set[str]:
    flags: set[str] = set()
    for name, keywords in _RAG_SIGNAL_KEYWORDS.items():
        if any(k in text for k in keywords):
            flags.add(name)
    return flags


def _build_rag_refinement_profiles(rag_hits: list[dict[str, Any]]) -> tuple[dict[str, set[str]], set[str]]:
    by_journey: dict[str, set[str]] = {}
    global_flags: set[str] = set()

    for hit in rag_hits:
        text = _text_from_rag_hit(hit)
        if not text:
            continue

        flags = _signal_flags_for_text(text)
        if not flags:
            continue

        global_flags.update(flags)
        journey = _normalize_rag_journey_id(str(hit.get("journey") or ""))
        if journey:
            by_journey.setdefault(journey, set()).update(flags)

    return by_journey, global_flags


def _stable_hit_sort_key(hit: dict[str, Any]) -> tuple[float, str]:
    score = float(hit.get("score") or 0.0)
    hit_id = str(hit.get("id") or "")
    # descending score, stable ascending id tie-break
    return (-score, hit_id)


def diversify_hits(hits: list[dict[str, Any]], k: int) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    seen_titles: set[str] = set()
    seen_sources: set[str] = set()

    for hit in sorted(list(hits or []), key=_stable_hit_sort_key):
        title = str(hit.get("title") or "").strip().lower()
        source = str(hit.get("source") or "").strip().lower()
        hit_id = str(hit.get("id") or "").strip()
        if not hit_id:
            continue
        if title in seen_titles and source in seen_sources:
            continue
        out.append(hit)
        seen_titles.add(title)
        seen_sources.add(source)
        if len(out) == k:
            break
    return out


def select_story_rag_hits(
    all_hits: list[dict[str, Any]],
    journey: str,
    persona: str,
    k: int = 3,
) -> list[dict[str, Any]]:
    n_journey = _normalize_journey(journey)
    n_persona = _normalize_persona(persona)

    exact = [
        h for h in list(all_hits or [])
        if _normalize_journey(str(h.get("journey") or "")) == n_journey
        or _normalize_persona(str(h.get("persona") or "")) == n_persona
    ]

    chosen = diversify_hits(exact, k=k)
    if len(chosen) < k:
        fallback = diversify_hits(list(all_hits or []), k=10)
        chosen_ids = {str(h.get("id") or "") for h in chosen}
        for hit in fallback:
            hit_id = str(hit.get("id") or "")
            if not hit_id or hit_id in chosen_ids:
                continue
            chosen.append(hit)
            chosen_ids.add(hit_id)
            if len(chosen) == k:
                break
    return chosen[:k]


def _merged_rag_flags(
    journey: str,
    rag_flags_by_journey: dict[str, set[str]] | None,
    rag_global_flags: set[str] | None,
) -> set[str]:
    flags: set[str] = set(rag_global_flags or set())
    if rag_flags_by_journey:
        flags.update(rag_flags_by_journey.get(journey, set()))
    return flags


def _apply_rag_objective_refinement(objective: str, flags: set[str]) -> str:
    refined = str(objective or "").strip()
    if "compliance" in flags and "compliance" not in refined.lower():
        refined += " aligned with retrieved compliance controls."
    elif "insurance" in flags and "insurance" not in refined.lower():
        refined += " including insurance and settlement constraints from grounded evidence."
    elif "alert" in flags and "alert" not in refined.lower():
        refined += " including critical-event alert and escalation behavior."
    return refined


def _apply_rag_flow_refinement(flow: list[str], *, journey: str, flags: set[str], slot: int) -> list[str]:
    refined = list(flow or [])
    if len(refined) < 3:
        return refined

    if "queue" in flags and journey == "appointment_management":
        refined[1] = "Apply queue priorities, waitlist, and triage rules."
    if "allergy" in flags and journey == "prescription_management":
        refined[1] = "Check allergy profile, interactions, and dosage limits."
    if "insurance" in flags and journey == "transaction_processing":
        refined[1] = "Validate insurance adjustments and settlement eligibility."
    if "alert" in flags and journey in {"lab_management", "patient_monitoring"}:
        refined[2] = "Trigger alert escalation path and log clinical handoff."
    if "compliance" in flags and slot == 1 and journey == "audit_and_compliance":
        refined[2] = "Record compliance decision with reason code and actor ID."

    return refined


def _rag_specific_ac_line(*, journey: str, role: str, flags: set[str]) -> str | None:
    if "insurance" in flags and journey == "transaction_processing":
        return (
            "Insurance claim status is validated before settlement and mismatches are blocked with error message."
        )
    if "allergy" in flags and journey == "prescription_management":
        return (
            "Prescription dispensing is blocked when allergy checks fail and rejection is stored with timestamp."
        )
    if "alert" in flags and journey in {"lab_management", "patient_monitoring"}:
        return (
            "Critical threshold breaches trigger alert notification within 60 seconds and create an audit log entry."
        )
    if "queue" in flags and journey in {"appointment_management", "patient_onboarding"}:
        return (
            "Queue and triage priority changes require role validation and are stored with timestamp and actor ID."
        )
    if "compliance" in flags:
        return (
            f"{role} actions require compliance reason code validation and are persisted in audit log with timestamp."
        )
    return None


JOURNEY_OPERATION_PROFILES: dict[str, dict[str, dict[str, Any]]] = {
    "appointment_management": {
        "primary": {
            "action": "Schedule",
            "object": "Appointment",
            "goal": "schedule appointments using available provider slots",
            "value": "patients receive timely consultations without queue conflicts",
            "flow": [
                "Search provider availability and slot capacity.",
                "Select patient, time slot, and visit reason.",
                "Confirm booking and send appointment notification.",
            ],
        },
        "secondary": {
            "action": "Review",
            "object": "Appointment Queue",
            "goal": "review appointment queues and resolve scheduling conflicts",
            "value": "front-desk teams reduce delays and avoid missed visits",
            "flow": [
                "Open appointment queue with date and provider filters.",
                "Review conflicts, waitlist requests, and slot utilization.",
                "Apply updates and notify impacted stakeholders.",
            ],
        },
    },
    "audit_and_compliance": {
        "primary": {
            "action": "Review",
            "object": "Audit Log",
            "goal": "review audit logs for high-risk and sensitive actions",
            "value": "security and compliance violations are detected early",
            "flow": [
                "Open audit log dashboard for the target period.",
                "Filter events by actor, action type, and risk level.",
                "Record findings and escalate policy violations.",
            ],
        },
        "secondary": {
            "action": "Approve",
            "object": "Compliance Exception",
            "goal": "approve compliance exceptions with documented justification",
            "value": "regulated operations remain traceable and policy aligned",
            "flow": [
                "Review exception request and supporting evidence.",
                "Validate policy criteria and compensating controls.",
                "Approve or reject request with reason code.",
            ],
        },
    },
    "clinical_recording": {
        "primary": {
            "action": "Record",
            "object": "Clinical Note",
            "goal": "record clinical findings and treatment plans accurately",
            "value": "care teams receive reliable encounter documentation",
            "flow": [
                "Open active encounter and verify patient identity.",
                "Capture symptoms, assessment, and treatment plan.",
                "Save note and publish for authorized care teams.",
            ],
        },
        "secondary": {
            "action": "Review",
            "object": "Clinical Encounter",
            "goal": "review encounter history before clinical decisions",
            "value": "diagnostic decisions use complete patient context",
            "flow": [
                "Open encounter history for selected patient.",
                "Review prior diagnoses, medications, and interventions.",
                "Finalize decision notes and follow-up actions.",
            ],
        },
    },
    "lab_management": {
        "primary": {
            "action": "Process",
            "object": "Lab Sample",
            "goal": "process laboratory samples according to test protocol",
            "value": "diagnostic turnaround is accurate and timely",
            "flow": [
                "Register sample with barcode and ordered test panel.",
                "Perform analysis and validate instrument output.",
                "Mark sample complete and queue result publication.",
            ],
        },
        "secondary": {
            "action": "Report",
            "object": "Lab Result",
            "goal": "report lab results with quality checks applied",
            "value": "clinicians receive actionable and trustworthy findings",
            "flow": [
                "Open completed tests pending result release.",
                "Validate critical thresholds and reference ranges.",
                "Release result and trigger clinical notification.",
            ],
        },
    },
    "patient_monitoring": {
        "primary": {
            "action": "Monitor",
            "object": "Patient Vital Signs",
            "goal": "monitor patient vital signs in near real time",
            "value": "care teams can intervene before patient deterioration",
            "flow": [
                "Open assigned patient monitoring dashboard.",
                "Review latest vital signs and trend indicators.",
                "Acknowledge alert and record intervention details.",
            ],
        },
        "secondary": {
            "action": "Acknowledge",
            "object": "Critical Vital Alert",
            "goal": "acknowledge critical alerts and escalate care promptly",
            "value": "high-risk events are handled within clinical SLA targets",
            "flow": [
                "Open active critical alert queue.",
                "Validate alert severity against patient context.",
                "Escalate to responsible clinician and log handoff.",
            ],
        },
    },
    "patient_onboarding": {
        "primary": {
            "action": "Register",
            "object": "Patient Admission",
            "goal": "register new admissions with complete demographic and care data",
            "value": "inpatient care starts with verified patient records",
            "flow": [
                "Capture patient demographics and admission order details.",
                "Verify insurance and emergency contact information.",
                "Create admission record and assign care location.",
            ],
        },
        "secondary": {
            "action": "Complete",
            "object": "Patient Discharge",
            "goal": "complete discharge workflow with validated instructions",
            "value": "patients transition safely to post-care follow-up",
            "flow": [
                "Review discharge criteria and pending clinical tasks.",
                "Finalize discharge summary and medication instructions.",
                "Confirm discharge and issue patient handover package.",
            ],
        },
    },
    "prescription_management": {
        "primary": {
            "action": "Verify",
            "object": "Prescription",
            "goal": "verify prescriptions against allergies and contraindications",
            "value": "medication is dispensed safely and correctly",
            "flow": [
                "Open prescription and patient medication history.",
                "Check allergies, interactions, and dosage limits.",
                "Approve prescription and notify dispensing team.",
            ],
        },
        "secondary": {
            "action": "Renew",
            "object": "Prescription Order",
            "goal": "renew eligible prescriptions with clinical safeguards",
            "value": "treatment continuity is maintained without unsafe overrides",
            "flow": [
                "Review refill eligibility and active treatment plan.",
                "Validate renewal against policy and safety rules.",
                "Issue renewal and notify patient and pharmacy.",
            ],
        },
    },
    "record_management": {
        "primary": {
            "action": "Access",
            "object": "Medical Record",
            "goal": "access complete medical records for authorized care decisions",
            "value": "clinical actions are based on complete patient history",
            "flow": [
                "Search patient using authorized identifier.",
                "Open medical record and validate access scope.",
                "Review required sections and capture outcomes.",
            ],
        },
        "secondary": {
            "action": "Update",
            "object": "Patient Record",
            "goal": "update patient records with verified and traceable changes",
            "value": "data integrity is preserved across departments",
            "flow": [
                "Open editable record sections for authorized role.",
                "Apply verified updates and resolve validation errors.",
                "Save changes and publish updated record version.",
            ],
        },
    },
    "reporting_analytics": {
        "primary": {
            "action": "Generate",
            "object": "Operational Report",
            "goal": "generate operational reports for performance tracking",
            "value": "management decisions use consistent and current metrics",
            "flow": [
                "Select report template and reporting period.",
                "Apply filters for department and service line.",
                "Generate report and publish stakeholder view.",
            ],
        },
        "secondary": {
            "action": "Review",
            "object": "Performance Dashboard",
            "goal": "review performance dashboard trends and anomalies",
            "value": "administrators can act on service bottlenecks quickly",
            "flow": [
                "Open dashboard with KPI trend panels.",
                "Inspect anomalies by department and date range.",
                "Create action item for underperforming indicators.",
            ],
        },
    },
    "transaction_processing": {
        "primary": {
            "action": "Generate",
            "object": "Patient Invoice",
            "goal": "generate invoices from completed and approved services",
            "value": "billing is accurate and ready for settlement",
            "flow": [
                "Select patient account and completed service bundle.",
                "Validate charge rules and insurance adjustments.",
                "Generate invoice and issue payment instructions.",
            ],
        },
        "secondary": {
            "action": "Process",
            "object": "Patient Payment",
            "goal": "process payments and reconcile account balances",
            "value": "outstanding balances are settled with full traceability",
            "flow": [
                "Open invoice and verify payable balance.",
                "Capture payment method and authorization reference.",
                "Post settlement and issue payment receipt.",
            ],
        },
    },
}


def _operation_profile(journey: str, slot: int) -> dict[str, Any]:
    key = "primary" if slot == 0 else "secondary"
    profile = dict((JOURNEY_OPERATION_PROFILES.get(journey) or {}).get(key) or {})
    if profile:
        return profile

    journey_label = journey.replace("_", " ")
    if slot == 0:
        return {
            "action": "Manage",
            "object": journey_label.title(),
            "goal": f"manage {journey_label} operations with validated inputs",
            "value": f"teams can execute {journey_label} tasks consistently",
            "flow": [
                f"Open {journey_label} workspace for assigned tasks.",
                "Capture required inputs and run validation checks.",
                "Submit action and confirm workflow completion.",
            ],
        }
    return {
        "action": "Review",
        "object": journey_label.title(),
        "goal": f"review {journey_label} activity and resolve open issues",
        "value": f"operations maintain quality across {journey_label} lifecycle",
        "flow": [
            f"Open {journey_label} dashboard with active records.",
            "Analyze pending items and exception indicators.",
            "Finalize decision and log action outcome.",
        ],
    }


COMMON_AC_FRAGMENTS: dict[str, str] = {
    "audit": "Action is recorded with actor ID, UTC timestamp, and correlation ID in audit log.",
    "rbac": "Only authorized roles can perform this action; unauthorized attempts return 403 error message.",
    "reason_code": "Exception or override actions are validated for reason code before completion, and missing reason code returns error message.",
}


JOURNEY_ACS: dict[str, dict[str, list[str]]] = {
    "appointment_management": {
        "primary": [
            "Slot availability is revalidated before confirmation and overlapping bookings are blocked.",
            "Queue conflicts are validated and trigger notification to impacted staff and patient.",
        ],
        "secondary": [
            "{role} can review queue priorities by provider and date within 2 seconds at P95.",
            "Queue reorder attempts without authorization are blocked and return 403 error message.",
        ],
    },
    "lab_management": {
        "primary": [
            "Sample barcode and patient identity are validated before processing and mismatches are rejected.",
            "Critical thresholds are validated and escalation alert is triggered within 60 seconds.",
        ],
        "secondary": [
            "Result release is blocked until quality checks are validated for required analytes.",
            "Read-only result views cannot mutate lab status and unauthorized updates return 403 error message.",
        ],
    },
    "patient_onboarding": {
        "primary": [
            "Admission is blocked until demographics and emergency contact fields are validated.",
            "Insurance or billing classification is validated before inpatient assignment is finalized.",
        ],
        "secondary": [
            "Bed or care-location assignment is recorded with status change and UTC timestamp before handoff.",
            "{role} can review onboarding exceptions by triage level and owner within 2 seconds at P95.",
        ],
    },
    "prescription_management": {
        "primary": [
            "Allergy and contraindication checks are validated before prescription approval is completed.",
            "Unsafe renewals are blocked pending pharmacist review with reason code.",
        ],
        "secondary": [
            "Medication substitutions require explicit pharmacist confirmation and actor ID in audit log.",
            "Dispensing confirmation updates prescription status with UTC timestamp and correlation ID.",
        ],
    },
    "transaction_processing": {
        "primary": [
            "Charge codes are validated before invoice generation and missing codes are rejected.",
            "Insurance-adjusted and self-pay amounts are validated separately before settlement posting.",
        ],
        "secondary": [
            "Payment settlement updates outstanding balance status immediately with UTC timestamp and actor ID.",
            "{role} can review claim exceptions by aging bucket within 2 seconds at P95.",
        ],
    },
    "clinical_recording": {
        "primary": [
            "Patient identity is validated before note entry and mismatched records are blocked.",
            "Mandatory clinical fields are validated before save and missing values return error message.",
        ],
        "secondary": [
            "Signed notes are read-only and amendments require role authorization with reason code.",
            "{role} review activity writes actor ID and UTC timestamp in audit log trail.",
        ],
    },
    "patient_monitoring": {
        "primary": [
            "Critical thresholds trigger alerts immediately and status changes are recorded with timestamp.",
            "Acknowledged alerts are validated with intervention note or escalation reason code before closure.",
        ],
        "secondary": [
            "Trend panels return latest clinically relevant values within 2 seconds at P95.",
            "Unauthorized monitoring write operations are blocked and return 403 error message.",
        ],
    },
    "record_management": {
        "primary": [
            "Before and after values are validated and retained for approved updates.",
            "Record version increments after authorized changes with actor ID and UTC timestamp.",
        ],
        "secondary": [
            "Role-restricted sections are masked for unauthorized viewers and return 403 error message.",
            "Approved update decisions capture reason code and correlation ID in audit log.",
        ],
    },
    "audit_and_compliance": {
        "primary": [
            "Exception approvals are validated with documented justification and reason code before completion.",
            "Sensitive audit views are restricted to approved roles and unauthorized access returns 403.",
        ],
        "secondary": [
            "High-risk events are filterable by actor, period, and category within 2 seconds at P95.",
            "Compliance review actions are recorded with UTC timestamp, actor ID, and correlation ID.",
        ],
    },
    "reporting_analytics": {
        "primary": [
            "Report filters are validated before generation and invalid criteria return error message.",
            "Published reports include freshness timestamp and actor ID in audit log.",
        ],
        "secondary": [
            "Restricted metrics are masked for unauthorized viewers and return 403 error message.",
            "{role} can generate trend reports within 2 seconds at P95 for default scope.",
        ],
    },
}


def _persona_refinement_ac(role: str, journey: str) -> str | None:
    low_role = str(role or "").lower()
    if "receptionist" in low_role:
        return "Receptionist captures demographics with validation and triage queue status update timestamp."
    if "billing" in low_role:
        return "Billing settlement and claim updates record actor ID, status change, and reason code."
    if "lab technician" in low_role or "lab tech" in low_role:
        return "Lab Technician verification records barcode match status and audit log actor ID."
    if "pharmacist" in low_role:
        return "Pharmacist dispensing or substitution confirmation updates status with UTC timestamp."
    if journey == "patient_onboarding":
        return "Onboarding handoff records assigned unit, bed placement status, and actor ID."
    return None


def _build_acceptance_criteria(
    *,
    journey: str,
    role: str,
    action: str,
    business_object: str,
    slot: int,
    rag_flags: set[str],
) -> list[str]:
    slot_key = "primary" if slot == 0 else "secondary"
    templates = list((JOURNEY_ACS.get(journey) or {}).get(slot_key) or [])
    jn = journey.replace("_", " ")
    action_l = str(action or "manage").strip().lower()
    object_l = str(business_object or "workflow item").strip().lower()

    if not templates:
        if slot == 0:
            role_constraint_clause = " with grounded role-policy checks" if ({"rbac", "compliance"} & rag_flags) else ""
            templates = [
                f"All mandatory {jn} fields are validated before submission and inline errors block completion.",
                f"Only users with the {role} role can execute {action_l} actions for {object_l} (RBAC enforced{role_constraint_clause}).",
                f"Successful {action_l} updates {object_l} status with UTC timestamp and actor ID for traceability.",
                f"Audit log entry captures {role} ID, action type, target {object_l}, and correlation ID.",
            ]
        else:
            templates = [
                f"{role} can filter {object_l} by date range, status, and owner within 2 seconds at P95.",
                f"Read-only {action_l} views cannot mutate state and unauthorized write attempts return 403 with error message.",
                f"Decision outcomes for {object_l} include reason code, UTC timestamp, and actor ID in audit records.",
                f"Critical exceptions discovered during {action_l} trigger alert notification and audit log entry.",
            ]

    ac = [str(line).format(role=role, action=action_l, business_object=object_l) for line in templates]
    persona_ac = _persona_refinement_ac(role, journey)
    if persona_ac:
        ac.append(persona_ac)

    # Layer shared controls sparingly by journey/slot.
    if journey in {"audit_and_compliance", "record_management", "transaction_processing"} or slot == 0:
        ac.append(COMMON_AC_FRAGMENTS["audit"])
    if slot == 0:
        ac.append(COMMON_AC_FRAGMENTS["rbac"])
    if journey in {"audit_and_compliance", "prescription_management", "transaction_processing"}:
        ac.append(COMMON_AC_FRAGMENTS["reason_code"])

    rag_specific = _rag_specific_ac_line(journey=journey, role=role, flags=rag_flags)
    if rag_specific and rag_specific not in ac:
        ac.append(rag_specific)
    ac = dedupe_acs(ac)
    ac = _reduce_generic_ac_density(ac, journey=journey, min_keep=3)
    if len(ac) < 3:
        fallback_pool = [
            "All mandatory fields are validated before submission and missing values return error message.",
            "Only authorized roles can perform this action and unauthorized attempts return 403 error message.",
            "Successful completion records actor ID and UTC timestamp in audit log.",
        ]
        for line in fallback_pool:
            if line not in ac:
                ac.append(line)
            if len(ac) >= 3:
                break
    return ac


def score_story_specificity(story: dict[str, Any]) -> tuple[float, list[str]]:
    """Compute a 0-1 specificity score for a story dict.

    Returns (score, flags) where flags names which generic dimensions triggered.
    Dimensions (max 1.0):
      +0.20  title or story contains a specific operational verb
      +0.15  entities list has >= 2 entries
      +0.25  selected_flow_refs is non-empty
      +0.15  flow has >= 3 steps
      +0.10  business_value does not match generic filler phrases
      +0.15  trace_hints has api_hints AND entity_hints AND screen_hints
    """
    score = 0.0
    flags: list[str] = []

    title = str(story.get("title") or "").lower()
    story_text = str(story.get("story") or "").lower()
    merged_text = f"{title} {story_text}"

    # +0.20 — specific verb
    if any(v in merged_text for v in SPECIFIC_VERBS):
        score += 0.20
    else:
        flags.append("no_specific_verb")

    # +0.15 — entities count
    entities = list(story.get("entities") or [])
    if len(entities) >= 2:
        score += 0.15
    else:
        flags.append("insufficient_entities")

    # +0.25 — flow refs present
    flow_refs = list(story.get("selected_flow_refs") or [])
    if flow_refs:
        score += 0.25
    else:
        flags.append("missing_flow_refs")

    # +0.15 — flow depth
    flow = list(story.get("flow") or [])
    if len(flow) >= 3:
        score += 0.15
    else:
        flags.append("shallow_flow")

    # +0.10 — non-generic business value
    bv = str(story.get("business_value") or "").lower()
    if bv and not any(p in bv for p in GENERIC_VALUE_PATTERNS):
        score += 0.10
    else:
        flags.append("generic_value")

    # +0.15 — trace richness
    th = story.get("trace_hints") or {}
    if isinstance(th, dict):
        has_api = bool(th.get("api_hints"))
        has_entity = bool(th.get("entity_hints"))
        has_screen = bool(th.get("screen_hints"))
    else:
        has_api = has_entity = has_screen = False
    if has_api and has_entity and has_screen:
        score += 0.15
    else:
        flags.append("weak_trace_hints")

    return round(min(score, 1.0), 4), flags


def _story_for_journey_role(
    *,
    journey: str,
    role: str,
    domain: str,
    slot: int,
    rag_ids: list[str],
    rag_flags_by_journey: dict[str, set[str]] | None = None,
    rag_global_flags: set[str] | None = None,
) -> dict[str, Any]:
    """Produce one deterministic story for a (journey, role, slot) triple."""
    profile = _operation_profile(journey, slot)
    rag_flags = _merged_rag_flags(journey, rag_flags_by_journey, rag_global_flags)
    action = str(profile.get("action") or "Manage").strip()
    business_object = str(profile.get("object") or journey.replace("_", " ").title()).strip()
    goal = str(profile.get("goal") or f"manage {journey.replace('_', ' ')} operations").strip()
    goal = _enrich_story_goal(goal, journey)
    business_value = str(profile.get("value") or f"{journey.replace('_', ' ')} outcomes remain reliable").strip()

    journey_label = journey.replace("_", " ").title()
    title = f"{role} {action} {business_object}"
    story_text = f"As a {role}, I want to {goal}, so that {business_value}."
    if not _is_valid_story(story_text):
        story_text = _rewrite_story(persona=role, action_phrase=goal, value=business_value)
    objective = (
        f"Enable {role} to {action.lower()} {business_object.lower()} with validated controls, "
        f"auditability, and reliable {domain} operations."
    )
    objective = _apply_rag_objective_refinement(objective, rag_flags)
    flow = list(profile.get("flow") or [])
    if not flow:
        flow = [
            f"Open {journey_label} workspace.",
            "Complete required workflow inputs.",
            "Submit and confirm final outcome.",
        ]
    flow = _apply_rag_flow_refinement(flow, journey=journey, flags=rag_flags, slot=slot)
    ac = _build_acceptance_criteria(
        journey=journey,
        role=role,
        action=action,
        business_object=business_object,
        slot=slot,
        rag_flags=rag_flags,
    )
    # Deterministic traceability hints derived from journey + role
    entity = journey.replace("_", " ").title().replace(" ", "")
    entities = sorted({entity, "AuditLog", "User"})
    screen_hint = f"{journey_label} Screen"
    api_hint = f"/{journey.replace('_', '-')}"
    if slot == 0:
        preconditions = [f"{role} is authenticated with {role} permissions.", f"{journey_label} module is available."]
        postconditions = [f"{business_object} transaction is committed with timestamp and actor ID.", "Audit log entry created."]
    else:
        preconditions = [f"{role} is authenticated.", f"At least one {business_object.lower()} record exists."]
        postconditions = [f"Requested {business_object.lower()} insights are returned to {role}.", "No state mutation has occurred."]
    evidence_ids = _evidence_ids_from_rag_ids(rag_ids[:3])
    grounding_status = _grounding_status_for_evidence(evidence_ids)

    return {
        "journey": journey,
        "persona": role,
        "title": title,
        "story": story_text,
        "objective": objective,
        "flow": flow,
        "ac": ac,
        "tags": sorted({"usability", "security", journey.split("_")[0], action.lower()}),
        "links": {"rag_hit_ids": rag_ids[:3]},
        "linked_nfr_ids": [],
        "primary_action": action.lower(),
        "business_value": business_value,
        "preconditions": preconditions,
        "postconditions": postconditions,
        "entities": entities,
        "trace_hints": {
            "screen_hints": [screen_hint],
            "api_hints": [api_hint],
            "entity_hints": entities,
            "nfr_hint_ids": [],
        },
        "evidence_ids": evidence_ids,
        "grounding_status": grounding_status,
        # Sprint 5F — structural parity fields (deterministic path has no rich_capabilities)
        "selected_flow_refs": [],
        "capability_name": "",
        "specificity_score": 0.0,
        "genericity_flags": [],
    }


def _theme_keywords(theme: str) -> tuple[str, ...]:
    if theme == "triage":
        return ("triage", "priority")
    if theme == "bed_allocation":
        return ("bed", "placement", "inpatient")
    if theme == "insurance_claim":
        return ("insurance", "claim")
    if theme == "dispensing":
        return ("dispens", "substitution", "pharmacist")
    return (theme.lower(),)


def _story_has_theme(story: dict[str, Any], theme: str) -> bool:
    hay = " ".join(
        [
            str(story.get("title") or ""),
            str(story.get("story") or ""),
            str(story.get("objective") or ""),
            " ".join(str(x) for x in list(story.get("ac") or [])),
            " ".join(str(x) for x in list(story.get("flow") or [])),
        ]
    ).lower()
    return any(k in hay for k in _theme_keywords(theme))


def _apply_theme_to_story(story: dict[str, Any], theme: str) -> dict[str, Any]:
    title = str(story.get("title") or "")
    objective = str(story.get("objective") or "")
    flow = list(story.get("flow") or [])
    ac = list(story.get("ac") or [])

    if theme == "triage":
        title = title.replace("Register", "Prioritize").replace("Complete", "Prioritize")
        objective = objective + " with triage prioritization controls for emergency intake."
        if flow:
            flow[0] = "Capture emergency intake and triage priority status."
        ac.append("Triage priority assignment is validated and status change is recorded with UTC timestamp.")
    elif theme == "bed_allocation":
        title = title + " Bed Allocation"
        objective = objective + " including inpatient bed allocation and placement validation."
        if len(flow) >= 2:
            flow[1] = "Validate bed availability and assign inpatient placement."
        ac.append("Bed allocation is blocked when capacity is unavailable and returns error message.")
    elif theme == "insurance_claim":
        title = title + " Insurance Claim Handling"
        objective = objective + " including insurance claim adjudication and settlement safeguards."
        if len(flow) >= 2:
            flow[1] = "Validate insurance claim eligibility and adjudication status."
        ac.append("Insurance claim mismatches are rejected with reason code and actor ID in audit log.")
    elif theme == "dispensing":
        title = title + " Dispensing Workflow"
        objective = objective + " including dispensing confirmation and substitution safety checks."
        if len(flow) >= 2:
            flow[1] = "Validate dispensing rules, substitutions, and pharmacist confirmation."
        ac.append("Medication substitution requires pharmacist confirmation and updates dispensing status timestamp.")

    story = {
        **story,
        "title": title.strip(),
        "objective": objective.strip(),
        "flow": flow,
        "ac": dedupe_acs(ac),
    }
    return story


def _enforce_required_story_slots(
    stories: list[dict[str, Any]],
    *,
    enabled: bool = True,
) -> list[dict[str, Any]]:
    out = list(stories or [])
    if not out:
        return out
    if not enabled:
        return out

    for slot in REQUIRED_STORY_SLOTS:
        journey = str(slot.get("journey") or "")
        persona = str(slot.get("persona") or "")
        theme = str(slot.get("theme") or "")

        if any(_story_has_theme(s, theme) for s in out):
            continue

        candidate_indexes = [
            idx for idx, s in enumerate(out)
            if str(s.get("journey") or "") == journey
            and str(s.get("persona") or "") == persona
        ]
        if not candidate_indexes:
            candidate_indexes = [
                idx for idx, s in enumerate(out)
                if str(s.get("journey") or "") == journey
            ]
        if not candidate_indexes:
            continue

        picked = sorted(candidate_indexes)[0]
        out[picked] = _apply_theme_to_story(out[picked], theme)

    return out


def separate_nfr_candidates(
    stories: list[dict[str, Any]],
    *,
    allowed_journeys: set[str],
    constraints: list[str] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    clean: list[dict[str, Any]] = []
    derived_nfrs: list[dict[str, Any]] = []
    constraints = list(constraints or [])

    for story in list(stories or []):
        s = repair_persona_flow_incoherence(dict(story))
        errors = lint_ba_story(s, allowed_journeys)

        if "invalid_journey" in errors:
            _is_nfr, _ = _looks_like_nfr_story_record(s, allowed_journeys=allowed_journeys)
            if _is_nfr:
                derived_nfrs.append(convert_story_to_nfr(s))
                continue
            s = remap_story_to_allowed_journey(s, allowed_journeys)
            errors = lint_ba_story(s, allowed_journeys)

        if "nfr_leakage" in errors:
            derived_nfrs.append(convert_story_to_nfr(s))
            continue

        if "invalid_story_grammar" in errors:
            s["story"] = _rewrite_story(
                persona=str(s.get("persona") or "User"),
                action_phrase=str(s.get("primary_action") or "manage operations"),
                value=str(s.get("business_value") or "operations stay reliable"),
            )

        if "missing_flow" in errors:
            j_label = str(s.get("journey") or "workflow").replace("_", " ").title()
            s["flow"] = [
                f"Open {j_label} workspace with authorized context.",
                "Complete required workflow inputs and validation checks.",
                "Submit action and confirm status update with timestamp.",
            ]

        if "missing_ac" in errors:
            s["ac"] = [
                "All mandatory fields are validated before submission and missing values return error message.",
                "Only authorized roles can perform this action and unauthorized attempts return 403 error message.",
                "Successful completion records actor ID and UTC timestamp in audit log.",
            ]

        s["ac"] = dedupe_acs(list(s.get("ac") or []))
        clean.append(s)

    auto_link_nfrs(clean, constraints=constraints)

    # Stable deterministic dedupe for derived NFRs.
    keyed: dict[tuple[str, str], dict[str, Any]] = {}
    for nfr in derived_nfrs:
        key = (str(nfr.get("category") or ""), str(nfr.get("title") or ""))
        if key not in keyed:
            keyed[key] = nfr
    derived = [keyed[k] for k in sorted(keyed.keys())]
    return clean, derived


def _generate_stories_and_derived_nfrs(
    *,
    context_pack: dict[str, Any] | None,
    agent_kit: dict[str, Any] | None,
    rag_hit_ids: list[str] | None = None,
    rag_hits: list[dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Generate user stories spread across ALL core_journeys (round-robin roles).

    Coverage contract:
      - Benchmark mode: fixed STORIES_PER_JOURNEY per journey with fixed cap.
      - Non-benchmark mode: derive story budget from context coverage hints.
      - Roles are cycled round-robin so no journey collapses to a single persona.
      - Total is capped deterministically for stable ordering.
    """
    domain = str((context_pack or {}).get("domain") or "generic")
    roles = _roles_from_agent_kit(agent_kit) or list((context_pack or {}).get("key_personas") or []) or ["User"]
    role_set = set(roles)
    benchmark_mode = _is_benchmark_mode(context_pack)
    journeys = _journeys(context_pack)[:MAX_JOURNEYS] if benchmark_mode else _journeys(context_pack)
    if benchmark_mode:
        stories_per_journey = STORIES_PER_JOURNEY
        max_story_cap = BA_MAX_STORIES
        min_story_floor = 12
    else:
        stories_per_journey = max(1, int((context_pack or {}).get("stories_per_journey") or STORIES_PER_JOURNEY))
        requested_cap = int((context_pack or {}).get("max_stories") or 0)
        computed_cap = max(len(journeys) * stories_per_journey, max(12, len(journeys)))
        max_story_cap = requested_cap if requested_cap > 0 else computed_cap
        max_story_cap = max(max_story_cap, len(journeys))
        min_story_floor = max(len(journeys), 6 if journeys else 0)
    rag_ids = list(rag_hit_ids or (context_pack or {}).get("rag_hit_ids") or [])
    rag_hits_list = list(rag_hits or [])
    rag_flags_by_journey, rag_global_flags = _build_rag_refinement_profiles(rag_hits_list)
    global_hits = list(rag_hits_list)
    if rag_ids and not global_hits:
        global_hits = [{"id": rid, "score": 0.0, "journey": "", "persona": "", "title": rid, "source": ""} for rid in rag_ids]

    # Step 6: build a deterministic journey coverage budget first.
    target_story_count = min(max(len(journeys) * stories_per_journey, min_story_floor), max_story_cap)
    story_budget_by_journey: dict[str, int] = {j: stories_per_journey for j in journeys}
    remaining = max(0, target_story_count - sum(story_budget_by_journey.values()))
    _cursor = 0
    while remaining > 0 and journeys:
        j = journeys[_cursor % len(journeys)]
        story_budget_by_journey[j] += 1
        remaining -= 1
        _cursor += 1

    # Step 7: deterministic persona-to-journey planning with balance-aware ranking.
    persona_counts: dict[str, int] = {r: 0 for r in roles}
    planned_pairs: list[tuple[str, str, int]] = []
    allowed_cache: dict[str, list[str]] = {}

    for journey in journeys:
        journey_roles = _journey_allowed_personas(journey, role_set, domain_id=domain) or roles
        allowed_cache[journey] = list(journey_roles)
        used_within_journey: set[str] = set()

        for slot in range(story_budget_by_journey[journey]):
            ranked = sorted(
                enumerate(journey_roles),
                key=lambda it: (
                    persona_counts.get(it[1], 0),
                    1 if it[1] in used_within_journey else 0,
                    it[0],
                ),
            )
            role = ranked[0][1]
            planned_pairs.append((journey, role, slot))
            persona_counts[role] = persona_counts.get(role, 0) + 1
            used_within_journey.add(role)

    # Ensure at least one story per canonical role when role can participate.
    missing_roles = [r for r in roles if persona_counts.get(r, 0) == 0]
    for missing in missing_roles:
        replacement_candidates: list[tuple[int, int, int]] = []
        for idx, (journey, role, slot) in enumerate(planned_pairs):
            allowed = allowed_cache.get(journey, roles)
            if missing not in allowed or role == missing:
                continue
            if persona_counts.get(role, 0) <= 1:
                continue
            replacement_candidates.append((-persona_counts.get(role, 0), idx, slot))

        if replacement_candidates:
            replacement_candidates.sort()
            _, picked_idx, _picked_slot = replacement_candidates[0]
            journey, old_role, slot = planned_pairs[picked_idx]
            planned_pairs[picked_idx] = (journey, missing, slot)
            persona_counts[old_role] = max(0, persona_counts.get(old_role, 0) - 1)
            persona_counts[missing] = persona_counts.get(missing, 0) + 1

    stories: list[dict[str, Any]] = []
    for journey, role, slot in planned_pairs[:max_story_cap]:
        selected_hits = select_story_rag_hits(global_hits, journey, role, k=3)
        story_rag_ids = [str(h.get("id") or "").strip() for h in selected_hits if str(h.get("id") or "").strip()]
        candidate = (
            _story_for_journey_role(
                journey=journey,
                role=role,
                domain=domain,
                slot=slot,
                rag_ids=story_rag_ids,
                rag_flags_by_journey=rag_flags_by_journey,
                rag_global_flags=rag_global_flags,
            )
        )
        stories.append(candidate)

    stories = _enforce_required_story_slots(stories, enabled=benchmark_mode)

    allowed_journeys = set(journeys)
    constraints = list((context_pack or {}).get("constraints") or [])
    stories, derived_nfrs = separate_nfr_candidates(
        stories,
        allowed_journeys=allowed_journeys,
        constraints=constraints,
    )

    # Phase 3: validate story personas against brief roles
    brief_roles: set[str] = set(_roles_from_agent_kit(agent_kit))
    if brief_roles:
        validated: list[dict] = []
        for _s in stories:
            _vs = _validate_story_persona(_s, brief_roles, domain_id=domain)
            if _vs is not None:
                validated.append(_vs)
            else:
                logger.warning(
                    "story_dropped_invalid_persona: journey=%s persona=%s",
                    _s.get("journey"), _s.get("persona"),
                )
        stories = validated

    # Stable ids + dedup; raise max_stories so the clamp never collapses journeys.
    stories = canonicalize_stories(stories, max_stories=max_story_cap)
    return stories, derived_nfrs


def generate_stories(
    *,
    context_pack: dict[str, Any] | None,
    agent_kit: dict[str, Any] | None,
    rag_hit_ids: list[str] | None = None,
    rag_hits: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    stories, _derived = _generate_stories_and_derived_nfrs(
        context_pack=context_pack,
        agent_kit=agent_kit,
        rag_hit_ids=rag_hit_ids,
        rag_hits=rag_hits,
    )
    return stories


async def run_business_analyst_agent(
    *,
    db: Any,
    session_id: str,
    run_id: str,
    node_id: str,
    context_pack: dict[str, Any] | None,
    agent_kit: dict[str, Any] | None,
    rag_hits: list[dict[str, Any]] | None = None,
    rag_manifest_hash: str | None = None,
) -> dict[str, Any]:
    t0 = perf_counter()

    await emit_trace(
        db=db,
        session_id=session_id,
        run_id=run_id,
        agent="business_analyst",
        type="agent_started",
        data={
            "node_id": node_id,
            "domain": (context_pack or {}).get("domain"),
            "rag_hits_count": len(list(rag_hits or [])),
            "rag_manifest_hash": rag_manifest_hash,
        },
        node_id=node_id,
    )

    rag_hit_ids = [str(h.get("id")) for h in (rag_hits or []) if h.get("id")]
    stories, derived_nfrs = _generate_stories_and_derived_nfrs(
        context_pack=context_pack,
        agent_kit=agent_kit,
        rag_hit_ids=rag_hit_ids,
        rag_hits=list(rag_hits or []),
    )

    # Drop stories whose persona is not in the canonical persona list.
    # This is a deterministic enforcement layer — when allowed_roles is explicit,
    # no story may use a persona outside that set.
    _allowed_personas = list((context_pack or {}).get("key_personas") or [])
    if _allowed_personas:
        _allowed_set = {str(p).strip().lower() for p in _allowed_personas}
        stories = [
            s for s in stories
            if str(s.get("persona") or "").strip().lower() in _allowed_set
        ]

    # Summaries
    roles_used = sorted({str(s.get("persona") or "") for s in stories if s.get("persona")})
    ac_counts = [len(s.get("ac") or []) for s in stories]
    avg_ac = (sum(ac_counts) / len(ac_counts)) if ac_counts else 0.0

    latency_ms = int((perf_counter() - t0) * 1000)

    await emit_trace(
        db=db,
        session_id=session_id,
        run_id=run_id,
        agent="business_analyst",
        type="agent_completed",
        data={
            "node_id": node_id,
            "stories_count": len(stories),
            "derived_nfrs_count": len(derived_nfrs),
            "avg_ac": round(avg_ac, 2),
            "roles_used": roles_used[:10],
        },
        latency_ms=latency_ms,
        node_id=node_id,
    )

    return {"stories": stories, "derived_nfrs": derived_nfrs}
