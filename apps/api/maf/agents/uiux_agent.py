# -*- coding: utf-8 -*-
from __future__ import annotations

import logging
from time import perf_counter
from typing import Any

from orchestrator.trace import emit_trace

from maf.state.contracts import UIUXPack, InformationArchitecture, IASection, ScreenSpec, DesignTokens, UIContract
from maf.agents.story_selector import select_screens_round_robin, UIUX_MAX_SCREENS
from maf.agents._schema_guard import stable_screen_id, stable_contract_id
from maf.agents.normalize_guard import resolve_persona_to_canonical

logger = logging.getLogger(__name__)


def _stable_unique(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for s in items:
        k = s.strip()
        if not k:
            continue
        kk = k.lower()
        if kk in seen:
            continue
        seen.add(kk)
        out.append(k)
    return out


def _evidence_ids_from_story(story: dict[str, Any]) -> list[str]:
    raw = list(story.get("evidence_ids") or (story.get("links") or {}).get("rag_hit_ids") or [])
    seen: set[str] = set()
    out: list[str] = []
    for item in raw:
        v = str(item).strip()
        if not v or v in seen:
            continue
        seen.add(v)
        out.append(v)
    return out


def _grounding_status(evidence_ids: list[str], explicit: str | None = None) -> str:
    status = str(explicit or "").strip().lower()
    if status in {"supported", "unverified", "unsupported"}:
        return status
    return "supported" if evidence_ids else "unverified"


def _build_components_from_story(story: dict[str, Any]) -> list[str]:
    """
    Infer useful UI components from story text, journey, flow, and ACs.

    This stays deterministic and does not call any LLM.
    """
    text = " ".join([
        str(story.get("title") or ""),
        str(story.get("journey") or ""),
        str(story.get("objective") or ""),
        str(story.get("story") or ""),
        " ".join(str(x) for x in list(story.get("flow") or [])),
        " ".join(str(x) for x in list(story.get("ac") or [])),
    ]).lower()

    components: list[str] = ["Page Header"]

    if any(k in text for k in ["appointment", "schedule", "booking", "queue", "token"]):
        components += [
            "Appointment Calendar",
            "Availability Panel",
            "Queue Status Badge",
            "Reschedule Modal",
        ]

    if any(k in text for k in ["patient", "record", "profile", "history", "consent"]):
        components += [
            "Patient Lookup",
            "Record Summary Card",
            "History Timeline",
            "Consent Indicator",
        ]

    if any(k in text for k in ["doctor", "clinical", "diagnosis", "consultation"]):
        components += [
            "Clinical Notes Panel",
            "Diagnosis Field",
            "Treatment Plan Section",
            "Follow-up Recommendation Panel",
        ]

    if any(k in text for k in ["lab", "test", "result", "specimen", "critical"]):
        components += [
            "Lab Order Table",
            "Specimen Status Badge",
            "Result Upload Panel",
            "Critical Result Alert",
        ]

    if any(k in text for k in ["pharmacy", "prescription", "medicine", "dispense", "stock"]):
        components += [
            "Prescription Queue",
            "Medication Search",
            "Stock Availability Indicator",
            "Dispense Confirmation",
        ]

    if any(k in text for k in ["billing", "invoice", "payment", "claim", "finance"]):
        components += [
            "Invoice Line Items",
            "Payment Status Badge",
            "Discount or Insurance Panel",
            "Receipt Export Button",
        ]

    if any(k in text for k in ["admin", "role", "permission", "access", "rbac"]):
        components += [
            "Role Matrix",
            "Permission Toggle",
            "Audit Trail Viewer",
            "Confirmation Modal",
        ]

    if any(k in text for k in ["search", "lookup", "filter", "find", "list"]):
        components += [
            "Search Bar",
            "Filter Panel",
            "Data Table",
            "Pagination Controls",
        ]

    if any(k in text for k in ["create", "register", "submit", "update", "record", "generate"]):
        components += [
            "Form Fields",
            "Inline Validation Messages",
            "Submit Button",
            "Cancel Button",
        ]

    if any(k in text for k in ["report", "dashboard", "analytics", "summary"]):
        components += [
            "Metric Cards",
            "Chart Panel",
            "Export Button",
            "Date Range Filter",
        ]

    if len(components) == 1:
        components += [
            "Summary Card",
            "Action Panel",
            "Status Indicator",
        ]

    return _stable_unique(components)[:8]


def _derive_uiux_risks(
    *,
    stories: list[dict[str, Any]],
    screens: list[ScreenSpec],
    allowed_roles: list[str],
) -> list[str]:
    risks: list[str] = [
        "Navigation may not cover all journeys; ensure IA includes missing flows.",
        "Accessibility requirements may be under-specified; add measurable ACs.",
    ]

    story_ids = {
        str(story.get("id")).strip()
        for story in stories
        if str(story.get("id")).strip()
    }

    mapped_story_ids = {
        str(story_id).strip()
        for screen in screens
        for story_id in list(screen.derived_from_story_ids or [])
        if str(story_id).strip()
    }

    unmapped = sorted(story_ids - mapped_story_ids)
    if unmapped:
        risks.append(
            "UIUX mapping gap: some stories are not mapped to screens: "
            + ", ".join(unmapped[:10])
        )

    roles_with_screens = {
        str(role).strip()
        for screen in screens
        for role in list(screen.permissions_required or [])
        if str(role).strip()
    }

    missing_roles = sorted(set(allowed_roles or []) - roles_with_screens)
    if missing_roles:
        risks.append(
            "UIUX actor coverage gap: no screen was generated for roles: "
            + ", ".join(missing_roles)
        )

    return sorted(_stable_unique(risks), key=lambda x: x.lower())


def _screens_from_stories(
    stories: list[dict[str, Any]],
    *,
    allowed_roles: list[str] | None = None,
    domain_id: str | None = None,
) -> list[ScreenSpec]:
    """Build one ScreenSpec per story, tagged with its journey, capped at UIUX_MAX_SCREENS round-robin.

    Each screen now carries:
      - derived_from_story_ids  (traceability)
      - ui_acceptance_criteria  (per-screen, testable + RBAC-aware)
      - states                  (loading / empty / error / success)
      - permissions_required    (from story persona → role needed)
    """
    raw: list[ScreenSpec] = []
    seen_names: set[str] = set()
    for s in stories:
        title = str(s.get("title") or "").strip()
        journey = str(s.get("journey") or "").strip() or None
        raw_persona = str(s.get("persona") or "User").strip()
        persona, was_mapped, reason = resolve_persona_to_canonical(
            raw_role=raw_persona,
            allowed_roles=allowed_roles,
            domain_id=domain_id,
        )
        if was_mapped:
            logger.info(
                "uiux_permission_role_canonicalized: story=%s '%s' -> '%s' reason=%s",
                s.get("id"),
                raw_persona,
                persona,
                reason,
            )
        elif allowed_roles and persona == raw_persona and reason.startswith("unresolved"):
            logger.warning(
                "uiux_permission_role_unresolved: story=%s role=%s allowed=%s",
                s.get("id"),
                raw_persona,
                sorted(set(allowed_roles)),
            )
        story_id = str(s.get("id") or "").strip()
        jn = (journey or "this module").replace("_", " ")
        if not title or title.lower() in seen_names:
            continue
        seen_names.add(title.lower())

        # Per-screen UI acceptance criteria derived from story ACs + RBAC
        story_acs = list(s.get("ac") or [])
        ui_acs = [
            f"Screen layout matches the described flow steps for {title}.",
            f"Only users with {persona} role can access this screen (RBAC enforced).",
            f"All form inputs include client-side validation with inline error messages.",
            f"Empty state displays a descriptive message when no {jn} data exists.",
            f"Loading state shows a skeleton/spinner within 200 ms of navigation.",
            f"Error state shows actionable guidance with a retry option.",
        ]
        # Carry over the first 2 strongest story ACs that mention audit/state/validation
        _strong_kw = ("audit", "log", "timestamp", "status", "validated", "rejected", "rbac", "role")
        for ac in story_acs:
            if any(kw in ac.lower() for kw in _strong_kw):
                ui_acs.append(ac)
                if len(ui_acs) >= 8:
                    break

        # Phase 2 — stable screen_id + derived dimension lists
        sc_id = stable_screen_id(title, journey or "", [story_id] if story_id else [])
        entity_hints = list(s.get("entities") or [])
        if not entity_hints:
            entity_hints = list((s.get("trace_hints") or {}).get("entity_hints") or [])
        evidence_ids = _evidence_ids_from_story(s)
        grounding_status = _grounding_status(evidence_ids, str(s.get("grounding_status") or ""))

        raw.append(
            ScreenSpec(
                name=title,
                purpose=str(s.get("objective") or s.get("story") or f"Screen for {title}")[:200],
                journey=journey,
                screen_id=sc_id,
                derived_from_story_ids=[story_id] if story_id else [],
                derived_from_journeys=[journey] if journey else [],
                derived_from_personas=[persona],
                linked_entity_hints=entity_hints,
                priority="medium",
                evidence_ids=evidence_ids,
                grounding_status=grounding_status,
                components=_build_components_from_story(s),
                ui_acceptance_criteria=ui_acs,
                states={
                    "loading": f"Skeleton placeholder shown while {jn} data loads.",
                    "empty": f"Informational message displayed when no {jn} records exist.",
                    "validation_error": "Inline field errors are shown beside invalid or missing inputs before submission.",
                    "permission_denied": f"Access is blocked unless the user has the {persona} role.",
                    "error": "Error banner with description and retry action shown when the request fails.",
                    "success": f"{jn.title()} action completed; confirmation toast with summary displayed.",
                },
                permissions_required=[persona],
            )
        )
    return select_screens_round_robin(raw, max_screens=UIUX_MAX_SCREENS)


def _build_components(screen: ScreenSpec) -> list[str]:
    """Derive a sensible component list from the screen name when the LLM leaves it empty."""
    name_lower = screen.name.lower()
    comps: list[str] = ["Page Header"]

    # Form-oriented / write screens
    if any(kw in name_lower for kw in (
        "register", "create", "add", "new", "configure",
        "update", "edit", "dispense", "send", "record",
        "archive", "schedule", "order",
    )):
        comps += ["Form", "Input Fields", "Validation Messages", "Submit Button"]

    # List / search / table screens
    if any(kw in name_lower for kw in (
        "search", "list", "viewer", "log", "manage",
        "accounts", "records", "inventory", "history",
    )):
        comps += ["Search Bar", "Data Table", "Pagination Controls", "Filter Panel"]

    # Report / analytics screens
    if any(kw in name_lower for kw in ("report", "analytics", "dashboard")):
        comps += ["Report Parameters", "Chart / Data Visualization", "Export Button"]

    # Notification / alert screens
    if any(kw in name_lower for kw in ("notification", "alert")):
        comps += ["Recipient Selector", "Message Composer", "Send Button"]

    # Fallback — always have at least something beyond the header
    if len(comps) == 1:
        comps += ["Content Area", "Primary Action"]

    return comps


def summarize_uiux_pack(pack: Any) -> dict[str, Any]:
    """
    Compact deterministic summary for traces/debug.

    Used by runner to show:
    - native output summary
    - AF output summary
    - selected output summary
    """
    if pack is None:
        return {
            "present": False,
            "screen_count": 0,
            "contract_count": 0,
            "mapped_story_count": 0,
            "actors": [],
            "states_present": [],
            "generic_component_screen_count": 0,
        }

    if hasattr(pack, "model_dump"):
        pack_d = pack.model_dump()
    elif isinstance(pack, dict):
        pack_d = dict(pack)
    else:
        pack_d = {}

    screens = list(pack_d.get("screens") or [])
    contracts = list(pack_d.get("ui_contracts") or [])

    mapped_story_ids = sorted({
        str(story_id).strip()
        for screen in screens
        for story_id in list((screen or {}).get("derived_from_story_ids") or [])
        if str(story_id).strip()
    })

    actors = sorted({
        str(role).strip()
        for screen in screens
        for role in list((screen or {}).get("permissions_required") or [])
        if str(role).strip()
    })

    state_names = sorted({
        str(state_key).strip()
        for screen in screens
        for state_key in dict((screen or {}).get("states") or {}).keys()
        if str(state_key).strip()
    })

    generic_component_screens = []
    generic_set = {"Header", "Content", "Primary Action"}

    for screen in screens:
        components = {
            str(item).strip()
            for item in list((screen or {}).get("components") or [])
            if str(item).strip()
        }
        if components and components <= generic_set:
            generic_component_screens.append(
                str((screen or {}).get("screen_id") or (screen or {}).get("name") or "")
            )

    return {
        "present": True,
        "screen_count": len(screens),
        "contract_count": len(contracts),
        "mapped_story_count": len(mapped_story_ids),
        "mapped_story_ids_sample": mapped_story_ids[:10],
        "actors": actors,
        "states_present": state_names,
        "generic_component_screen_count": len(generic_component_screens),
        "generic_component_screens_sample": generic_component_screens[:5],
    }


def _build_ui_contracts(screens: list[ScreenSpec]) -> list[UIContract]:
    """Generate UIContract objects deterministically from each screen spec."""
    contracts: list[UIContract] = []
    for sc in screens:
        # Derive a snake-case resource name from the screen name
        resource = sc.name.lower().replace(" ", "_").replace("-", "_")
        api_calls = [
            {"method": "GET",  "path": f"/{resource}",       "purpose": f"List {sc.name} records"},
            {"method": "POST", "path": f"/{resource}",       "purpose": f"Create a new {sc.name} entry"},
            {"method": "PUT",  "path": f"/{resource}/{{id}}", "purpose": f"Update an existing {sc.name} entry"},
        ]
        audit_events = [
            f"{resource}.viewed",
            f"{resource}.created",
            f"{resource}.updated",
        ]
        # Phase 2 — stamp stable contract_id and screen_id
        ctr_id = stable_contract_id(sc.screen_id, list(sc.derived_from_story_ids or []))
        contracts.append(UIContract(
            screen_name=sc.name,
            contract_id=ctr_id,
            screen_id=sc.screen_id,
            derived_from_story_ids=list(sc.derived_from_story_ids or []),
            api_calls=api_calls,
            permissions_required=list(sc.permissions_required or []),
            audit_events_emitted=audit_events,
            evidence_ids=list(sc.evidence_ids or []),
            grounding_status=str(sc.grounding_status or "unverified"),
        ))
    return contracts


def build_uiux_pack(
    *,
    stories: list[dict[str, Any]] | None,
    context_pack: dict[str, Any] | None,
    domain_pack: dict[str, Any] | None,
) -> dict[str, Any]:
    stories = list(stories or [])
    _allowed_roles = list((context_pack or {}).get("key_personas") or [])
    _domain_id = str((context_pack or {}).get("domain") or "").strip() or None

    journeys = []
    for s in stories:
        j = str(s.get("journey") or "").strip()
        if j:
            journeys.append(j)
    journeys = sorted({j.lower(): j for j in journeys}.values(), key=lambda x: x.lower())

    sections = [IASection(name="Home", purpose="Entry point for the product")]
    for j in journeys[:10]:
        sections.append(IASection(name=j.replace("_", " ").title(), purpose=f"Journey: {j}"))

    nav = ["Home", *[s.name for s in sections[1:]]]

    screens = _screens_from_stories(
        stories,
        allowed_roles=_allowed_roles or None,
        domain_id=_domain_id,
    )

    # Simple deterministic tokens; do not invent branding.
    tokens = DesignTokens(
        colors=["neutral", "primary", "danger"],
        typography=["base", "heading"],
        spacing=["xs", "sm", "md", "lg"],
    )

    # Pack-level ui_acceptance_criteria — screen-name-keyed index that mirrors
    # each ScreenSpec's ui_acceptance_criteria for quick lookup by consumers.
    ui_ac: dict[str, list[str]] = {}
    for sc in screens:
        ui_ac[sc.name] = list(sc.ui_acceptance_criteria) if sc.ui_acceptance_criteria else [
            f"Screen '{sc.name}' layout matches the described flow steps.",
            "All form inputs include client-side validation with inline error messages.",
            "Error state shows actionable guidance with a retry option.",
        ]

    risks = _derive_uiux_risks(
        stories=stories,
        screens=screens,
        allowed_roles=_allowed_roles,
    )

    ui_contracts = _build_ui_contracts(screens)

    # Phase 5: validate screen permissions_required against context_pack.key_personas
    _allowed_set: set[str] = set(_allowed_roles or [])
    if _allowed_set:
        for sc in screens:
            for perm_role in (sc.permissions_required or []):
                if perm_role not in _allowed_set:
                    logger.warning(
                        "uiux_invalid_permission_role: screen=%s role=%s allowed=%s",
                        sc.screen_id, perm_role, sorted(_allowed_set),
                    )

    pack = UIUXPack(
        information_architecture=InformationArchitecture(sections=sections, navigation=nav),
        screens=screens,
        design_tokens=tokens,
        ui_acceptance_criteria={k: ui_ac[k] for k in sorted(ui_ac.keys())},
        ui_contracts=ui_contracts,
        risks=sorted(_stable_unique(risks), key=lambda x: x.lower()),
    )

    return pack.model_dump()


async def run_uiux_agent(
    *,
    db: Any,
    session_id: str,
    run_id: str,
    node_id: str,
    stories: list[dict[str, Any]] | None,
    context_pack: dict[str, Any] | None,
    domain_pack: dict[str, Any] | None,
    rag_hits: list[dict[str, Any]] | None = None,
    rag_manifest_hash: str | None = None,
) -> dict[str, Any]:
    t0 = perf_counter()

    await emit_trace(
        db=db,
        session_id=session_id,
        run_id=run_id,
        agent="uiux_agent",
        type="agent_started",
        data={
            "node_id": node_id,
            "story_count": len(list(stories or [])),
            "rag_hits_count": len(list(rag_hits or [])),
            "rag_manifest_hash": rag_manifest_hash,
        },
        node_id=node_id,
    )

    pack = build_uiux_pack(stories=stories, context_pack=context_pack, domain_pack=domain_pack)

    latency_ms = int((perf_counter() - t0) * 1000)

    await emit_trace(
        db=db,
        session_id=session_id,
        run_id=run_id,
        agent="uiux_agent",
        type="agent_completed",
        data={
            "node_id": node_id,
            "screen_count": len((pack.get("screens") or [])),
        },
        latency_ms=latency_ms,
        node_id=node_id,
    )

    return pack
