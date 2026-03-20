# -*- coding: utf-8 -*-
from __future__ import annotations

from time import perf_counter
from typing import Any

from orchestrator.trace import emit_trace

from maf.agents._schema_guard import canonicalize_stories
from maf.agents.normalize_guard import ROLE_ALIAS_MAP
from validate.nfr_linker import auto_link_nfrs


import logging


logger = logging.getLogger(__name__)

# ── Phase 3: Journey → persona whitelist ──────────────────────────────────────
# Used to detect journey/persona contradictions in generated stories.
# Keys are canonical journey IDs; values are the personas authorised for that journey.
JOURNEY_PERSONA_MAP: dict[str, list[str]] = {
    "patient_onboarding":           ["Patient", "Clerk", "Admin"],
    "appointment_management":       ["Patient", "Doctor", "Clerk", "Admin"],
    "clinical_recording":           ["Doctor", "Nurse", "Lab Technician"],
    "lab_management":               ["Lab Technician", "Doctor", "Nurse"],
    "prescription_management":      ["Pharmacist", "Doctor", "Nurse"],
    "transaction_processing":       ["Billing Operator", "Admin", "Patient"],
    "record_management":            ["Clerk", "Admin", "Doctor", "Nurse"],
    "audit_and_compliance":         ["Auditor", "Compliance Officer", "Admin"],
    "identity_and_access_management": ["Admin"],
    "system_administration":        ["Admin"],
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
    alias_map: dict[str, str],
) -> str | None:
    """Resolve a role string to a canonical role present in brief_roles."""
    role = str(raw_role or "").strip()
    if not role:
        return None
    if role in brief_roles:
        return role

    # Case-insensitive exact match to preserve brief display casing.
    low = role.lower()
    for br in brief_roles:
        if br.lower() == low:
            return br

    aliased = alias_map.get(low)
    if aliased and aliased in brief_roles:
        return aliased
    return None


def _journey_allowed_personas(
    journey: str,
    brief_roles: set[str],
    alias_map: dict[str, str],
) -> list[str]:
    """Build a journey-specific allowlist projected onto canonical brief roles."""
    projected: list[str] = []
    seen: set[str] = set()

    def _add(candidate: str) -> None:
        resolved = _canonical_brief_role(candidate, brief_roles, alias_map)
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
    if "appointment" in low_journey:
        for p in ["Patient", "Doctor", "Nurse", "Care Coordinator", "Admin", "Clerk"]:
            _add(p)
    if "audit" in low_journey or "compliance" in low_journey:
        for p in ["Auditor", "Admin", "Compliance Officer"]:
            _add(p)
    if "clinical" in low_journey:
        for p in ["Doctor", "Nurse", "Lab Technician"]:
            _add(p)
    if "lab" in low_journey:
        for p in ["Lab Technician", "Doctor", "Nurse"]:
            _add(p)
    if "prescription" in low_journey or "pharmacy" in low_journey:
        for p in ["Pharmacist", "Doctor", "Nurse"]:
            _add(p)
    if any(tok in low_journey for tok in ["iot", "device", "remote", "telemedicine"]):
        for p in ["IoT Device Technician", "Care Coordinator", "Doctor", "Nurse", "Patient", "Admin"]:
            _add(p)

    # If no journey-specific projection exists, defer to all canonical brief roles.
    if not projected:
        return sorted(brief_roles)
    return projected


def _validate_story_persona(
    story: dict,
    brief_roles: set[str],
    alias_map: dict[str, str],
) -> dict | None:
    """Phase 3 persona validation.

    Resolution order:
      1. Exact match against brief roles → accept as-is.
      2. Explicit alias_map (case-insensitive) → remap and log.
      3. Reject — no silent catalog/ontology fallback.

    Also logs a warning if the resolved persona is not in JOURNEY_PERSONA_MAP
    for that story's journey (contradiction check — non-blocking).
    """
    persona = str(story.get("persona") or "").strip()

    # 1. Exact match (case-sensitive)
    if persona in brief_roles:
        resolved = persona
    else:
        # 2. Alias map (case-insensitive)
        aliased = alias_map.get(persona.lower().strip())
        if aliased and aliased in brief_roles:
            logger.info("persona_alias_applied: '%s' -> '%s'", persona, aliased)
            resolved = aliased
        else:
            # 3. Reject
            logger.warning("persona_rejected_not_in_brief_or_alias: '%s'", persona)
            return None

    story = {**story, "persona": resolved}

    # Contradiction check (non-blocking)
    journey = str(story.get("journey") or "").strip()
    journey_allowed = _journey_allowed_personas(journey, brief_roles, alias_map)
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


def _story_for_journey_role(
    *,
    journey: str,
    role: str,
    domain: str,
    slot: int,
    rag_ids: list[str],
) -> dict[str, Any]:
    """Produce one deterministic story for a (journey, role, slot) triple."""
    journey_label = journey.replace("_", " ").title()
    verb = "manage" if slot == 0 else "review"
    title = f"{journey_label}: {role} – {verb}"
    story_text = (
        f"As a {role}, I want to {verb} {journey.replace('_', ' ')} "
        f"so that I can fulfil my responsibilities in the {domain} system."
    )
    objective = (
        f"Enable {role} to {verb} {journey.replace('_', ' ')} "
        f"end-to-end within the {domain} domain."
    )
    jn = journey.replace('_', ' ')
    if slot == 0:
        flow = [
            f"Navigate to {journey_label} module.",
            "Enter or update required information.",
            "Submit and receive confirmation.",
            "Outcome is persisted and available for audit.",
        ]
        ac = [
            f"All mandatory {jn} fields are validated; submission is blocked until errors are resolved.",
            f"On successful submit, record status changes to 'Active' with timestamp and {role} ID stored.",
            f"Audit log entry is created containing {role} ID, action type, and UTC timestamp.",
            f"If a duplicate {jn} record is detected, system rejects with an inline error message.",
            f"Only users with the {role} role can access the {jn} create/update form (RBAC enforced).",
            f"End-to-end response time for {jn} submission is < 2 s at P95 under normal load.",
        ]
    else:
        flow = [
            f"Open {journey_label} summary view.",
            "Apply filters or search criteria.",
            "Inspect detail records.",
            "Export or escalate as needed.",
        ]
        ac = [
            f"{role} can list {jn} records filtered by date range, status, and assigned persona.",
            f"Filters return results within 1 s; empty results show a descriptive 'no data' message.",
            f"Detail view displays full audit trail including actor ID, action, and timestamp per entry.",
            f"Export generates a well-formed PDF/CSV containing all visible columns plus generation timestamp.",
            f"Read-only views enforce no-mutation: all write endpoints return 403 for viewer role.",
            f"Paginated results load within 2 s per page at P95 for up to 10 000 records.",
        ]
    # Deterministic traceability hints derived from journey + role
    entity = journey.replace("_", " ").title().replace(" ", "")
    entities = sorted({entity, "AuditLog", "User"})
    screen_hint = f"{journey_label} Screen"
    api_hint = f"/{journey.replace('_', '-')}"
    if slot == 0:
        preconditions = [f"{role} is authenticated and has {role} role.", f"{jn.title()} module is accessible."]
        postconditions = [f"{jn.title()} record is persisted with timestamp and actor ID.", "Audit log entry created."]
    else:
        preconditions = [f"{role} is authenticated.", f"At least one {jn} record exists."]
        postconditions = [f"Requested {jn} data is returned to {role}.", "No state mutation has occurred."]
    evidence_ids = _evidence_ids_from_rag_ids(rag_ids[:8])
    grounding_status = _grounding_status_for_evidence(evidence_ids)

    return {
        "journey": journey,
        "persona": role,
        "title": title,
        "story": story_text,
        "objective": objective,
        "flow": flow,
        "ac": ac,
        "tags": sorted({"usability", "security", journey.split("_")[0]}),
        "links": {"rag_hit_ids": rag_ids[:8]},
        "linked_nfr_ids": [],
        "primary_action": verb,
        "business_value": f"Enables {role} to {verb} {jn} efficiently.",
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
    }


def generate_stories(
    *,
    context_pack: dict[str, Any] | None,
    agent_kit: dict[str, Any] | None,
    rag_hit_ids: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Generate user stories spread across ALL core_journeys (round-robin roles).

    Coverage contract:
      - Exactly STORIES_PER_JOURNEY stories per journey.
      - Roles are cycled round-robin so no journey collapses to a single persona.
      - Total capped at BA_MAX_STORIES (24) with stable deterministic ordering.
    """
    domain = str((context_pack or {}).get("domain") or "generic")
    roles = _roles_from_agent_kit(agent_kit) or ["User"]
    role_set = set(roles)
    journeys = _journeys(context_pack)[:MAX_JOURNEYS]
    rag_ids = list(rag_hit_ids or (context_pack or {}).get("rag_hit_ids") or [])

    stories: list[dict[str, Any]] = []
    for j_idx, journey in enumerate(journeys):
        journey_roles = _journey_allowed_personas(journey, role_set, ROLE_ALIAS_MAP) or roles
        for slot in range(STORIES_PER_JOURNEY):
            # Cycle through journey-constrained roles deterministically.
            role = journey_roles[(j_idx + slot) % len(journey_roles)]
            stories.append(
                _story_for_journey_role(
                    journey=journey,
                    role=role,
                    domain=domain,
                    slot=slot,
                    rag_ids=rag_ids,
                )
            )

    # ── Deterministic fill-to-target pass ──────────────────────────────────────
    # If the initial round-robin under-fills the target (e.g. 6 journeys × 2 = 12
    # but target is 24), add extra stories from untouched (journey, role) pairs.
    _FILL_VERBS = ["configure", "audit", "track"]
    _target = min(max(len(journeys) * 2, 12), BA_MAX_STORIES)
    _used_pairs: set[tuple[str, str]] = {
        (s["journey"], s["persona"]) for s in stories
    }
    _fill_slot = STORIES_PER_JOURNEY  # next slot index for verb selection
    for journey in journeys:
        if len(stories) >= _target:
            break
        _journey_roles = _journey_allowed_personas(journey, role_set, ROLE_ALIAS_MAP) or roles
        for role in _journey_roles:
            if len(stories) >= _target:
                break
            if (journey, role) in _used_pairs:
                continue
            _used_pairs.add((journey, role))
            _verb = _FILL_VERBS[_fill_slot % len(_FILL_VERBS)]
            journey_label = journey.replace("_", " ").title()
            _jn = journey.replace("_", " ")
            _entity = journey.replace("_", " ").title().replace(" ", "")
            _entities = sorted({_entity, "AuditLog", "User"})
            evidence_ids = _evidence_ids_from_rag_ids(rag_ids[:8])
            grounding_status = _grounding_status_for_evidence(evidence_ids)
            stories.append({
                "journey": journey,
                "persona": role,
                "title": f"{journey_label}: {role} – {_verb}",
                "story": (
                    f"As a {role}, I want to {_verb} {_jn} "
                    f"so that I can fulfil my responsibilities in the {domain} system."
                ),
                "objective": (
                    f"Enable {role} to {_verb} {_jn} "
                    f"end-to-end within the {domain} domain."
                ),
                "flow": [
                    f"Open {journey_label} module.",
                    f"Select the {_verb} action.",
                    "Complete required inputs.",
                    "Confirm and receive feedback.",
                ],
                "ac": [
                    f"{role} can {_verb} {_jn} records; changes are persisted with status and timestamp.",
                    f"Audit log entry is created with {role} ID, action '{_verb}', and UTC timestamp.",
                    f"Validation errors are shown inline before submission; invalid records cannot be saved.",
                    f"Only users with {role} role can perform the {_verb} action (RBAC enforced at API layer).",
                ],
                "tags": sorted({"usability", "security", journey.split("_")[0]}),
                "links": {"rag_hit_ids": rag_ids[:8]},
                "linked_nfr_ids": [],
                "primary_action": _verb,
                "business_value": f"Enables {role} to {_verb} {_jn} efficiently.",
                "preconditions": [f"{role} is authenticated and has {role} role."],
                "postconditions": [f"{_jn.title()} record updated and audit log entry created."],
                "entities": _entities,
                "trace_hints": {
                    "screen_hints": [f"{journey_label} Screen"],
                    "api_hints": [f"/{journey.replace('_', '-')}"],
                    "entity_hints": _entities,
                    "nfr_hint_ids": [],
                },
                "evidence_ids": evidence_ids,
                "grounding_status": grounding_status,
            })
            _fill_slot += 1

    # Auto-link compliance NFRs based on journey + story text.
    constraints = list((context_pack or {}).get("constraints") or [])
    auto_link_nfrs(stories, constraints=constraints)

    # Phase 3: validate story personas against brief roles
    brief_roles: set[str] = set(_roles_from_agent_kit(agent_kit))
    if brief_roles:
        validated: list[dict] = []
        for _s in stories:
            _vs = _validate_story_persona(_s, brief_roles, ROLE_ALIAS_MAP)
            if _vs is not None:
                validated.append(_vs)
            else:
                logger.warning(
                    "story_dropped_invalid_persona: journey=%s persona=%s",
                    _s.get("journey"), _s.get("persona"),
                )
        stories = validated

    # Stable ids + dedup; raise max_stories so the clamp never collapses journeys.
    return canonicalize_stories(stories, max_stories=BA_MAX_STORIES)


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
) -> list[dict[str, Any]]:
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
    stories = generate_stories(context_pack=context_pack, agent_kit=agent_kit, rag_hit_ids=rag_hit_ids)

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
            "avg_ac": round(avg_ac, 2),
            "roles_used": roles_used[:10],
        },
        latency_ms=latency_ms,
        node_id=node_id,
    )

    return stories
