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
                components=["Header", "Content", "Primary Action"],
                ui_acceptance_criteria=ui_acs,
                states={
                    "loading": f"Skeleton placeholder shown while {jn} data loads.",
                    "empty": f"Informational message displayed when no {jn} records exist.",
                    "error": f"Error banner with description and retry action shown on failure.",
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

    risks = [
        "Navigation may not cover all journeys; ensure IA includes missing flows.",
        "Accessibility requirements may be under-specified; add measurable ACs.",
    ]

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
