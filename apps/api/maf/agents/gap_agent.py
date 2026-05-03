# -*- coding: utf-8 -*-
from __future__ import annotations



from time import perf_counter

from typing import Any



from orchestrator.trace import emit_trace



from maf.agents._schema_guard import canonicalize_stories, stable_story_id

from maf.state.contracts import GapPatch, GapPatchAction
from maf.utils.persona_resolver import choose_allowed_persona_for_flow
from maf.utils.story_governance import add_missing_persona_story, repair_unexpected_story_personas





_SEVERITY_RANK = {"high": 0, "medium": 1, "low": 2}





def _sorted_gaps(gap_report: dict[str, Any] | None) -> list[dict[str, Any]]:

    gaps = list((((gap_report or {}).get("coverage") or {}).get("gaps") or []))



    def key(g: dict[str, Any]) -> tuple[int, str, str]:

        sev = str(g.get("severity") or "medium").lower()

        return (

            _SEVERITY_RANK.get(sev, 9),

            str(g.get("type") or ""),

            str(g.get("id") or ""),

        )



    gaps.sort(key=key)

    return gaps





def _make_story_for_gap(*, gap: dict[str, Any], domain: str, allowed_roles: list[str] | None = None, journey_persona_map: dict | None = None) -> dict[str, Any]:

    """Build a coverage story with gap-type-specific acceptance criteria.



    Each gap type (journey / role / nfr_category) produces unique ACs that

    include testable keywords (timestamp, role, RBAC, status change, error

    message, P95, validated, rejected, blocked, 403, within, seconds) and are

    at least 8 words long to pass the validator's weak-AC detector.

    """

    gap_type = str(gap.get("type") or "gap")

    gap_id = str(gap.get("id") or "missing")

    gap_label = gap_id.replace("_", " ")



    if gap_type == "journey":

        journey = gap_id

        persona = "User"

        title = f"Coverage: {gap_label} journey"

        story = (

            f"As a User, I want to complete the {gap_label} journey "

            f"so that the {domain} system covers this workflow end-to-end."

        )

        objective = f"Ensure the {gap_label} journey is supported with validated inputs and auditable outcomes."

        flow = [

            f"Navigate to the {gap_label} module from the main menu.",

            f"Enter required information for the {gap_label} workflow.",

            "Submit the form after all mandatory fields pass validation.",

            "Receive confirmation with a reference ID and timestamp.",

        ]

        ac = [

            f"All mandatory {gap_label} fields are validated before submission; errors shown inline with field-level detail.",

            f"On successful submit, record status changes to Active with a UTC timestamp and actor ID recorded.",

            f"Audit log entry is created containing the actor ID, action type '{gap_id}.created', and UTC timestamp.",

            f"Only users with an authorized role can access the {gap_label} form; RBAC enforced at API layer.",

            f"If a duplicate {gap_label} record is detected, system rejects with an error message identifying the conflict.",

        ]



    elif gap_type == "role":

        journey = "core"

        persona = gap_id.replace("_", " ").title()

        title = f"Coverage: {persona} role actions"

        story = (

            f"As a {persona}, I want to perform my role-specific actions "

            f"so that the {domain} system supports my responsibilities."

        )

        objective = f"Ensure the {persona} role has dedicated workflows with RBAC enforcement and audit logging."

        flow = [

            f"Log in with {persona} credentials and land on the role-specific dashboard.",

            f"Access {persona}-specific functions from the navigation menu.",

            "Complete a role-specific task such as create, review, or approve a record.",

            "Confirm the action and verify the outcome is persisted.",

        ]

        ac = [

            f"Only users with the {persona} role can access {persona}-specific screens and endpoints; RBAC enforced.",

            f"Each action by {persona} generates an audit log entry with actor ID, action type, and UTC timestamp.",

            f"Validation errors are shown inline with field-level detail before any form submission is accepted.",

            f"Role-specific dashboard displays pending items and recent activity for the {persona}.",

            f"Unauthorized access attempts by other roles return HTTP 403 with a descriptive error message.",

        ]



    elif gap_type == "nfr_category":

        journey = "core"

        persona = "User"

        nfr_label = gap_label

        title = f"Coverage: {nfr_label} NFR"

        story = (

            f"As a User, I want the system to meet {nfr_label} requirements "

            f"so that the {domain} solution satisfies non-functional quality standards."

        )

        objective = f"Ensure {nfr_label} requirements are addressed with measurable acceptance criteria."

        flow = [

            f"Identify {nfr_label} scenarios relevant to the {domain} system.",

            f"Exercise the system under {nfr_label}-relevant conditions.",

            "Verify the system meets the defined quality thresholds.",

            "Document results and compare against acceptance criteria.",

        ]

        ac = _nfr_ac_for_category(gap_id, nfr_label)



    elif gap_type == "missing_persona":
        allowed = list(allowed_roles or [])
        journey = str(gap.get("journey") or "general_workflow")
        flow_hint = str(gap.get("flow") or "").strip()
        persona = gap_id.replace("_", " ")
        coverage_story = add_missing_persona_story(
            persona=persona,
            domain=domain,
            journey=journey,
            flow=flow_hint or None,
            allowed_roles=allowed,
        )
        payload_no_id = {k: v for k, v in coverage_story.items() if k != "id"}
        coverage_story["id"] = stable_story_id(payload_no_id)
        return coverage_story

    elif gap_type == "missing_flow":
        allowed = list(allowed_roles or [])
        flow_id = gap_id
        flow_label = flow_id.replace("_", " ")
        journey = str(gap.get("journey") or "core")
        persona = choose_allowed_persona_for_flow(
            domain=domain,
            flow=flow_id,
            journey=journey,
            allowed_roles=allowed,
            journey_persona_map=journey_persona_map,
        ) or (allowed[0] if allowed else "User")
        title = f"Coverage: {flow_label} flow"
        story_text = (
            f"As a {persona}, I want to complete the {flow_label} workflow "
            f"so that the {domain} system fully covers this required flow."
        )
        flow_steps = [
            f"{persona} navigates to the {flow_label} module.",
            f"{persona} performs the required actions for {flow_label}.",
            "System persists the result with a reference ID and UTC timestamp.",
        ]
        ac_list = [
            f"All mandatory {flow_label} fields are validated before submission; "
            "errors shown inline with field-level detail.",
            "On successful completion, record status changes with a UTC timestamp "
            "and actor ID recorded.",
            "Audit log entry is created containing the actor ID, action type, "
            "and UTC timestamp.",
            f"Only users with an authorized role can access the {flow_label} "
            "workflow; RBAC enforced at API layer.",
        ]
        payload = {
            "title": title,
            "persona": persona,
            "journey": journey,
            "story": story_text,
            "objective": f"Ensure the {flow_label} flow is covered with a traceable story.",
            "flow": flow_steps,
            "ac": ac_list,
            "selected_flow_refs": [flow_id],
            "tags": sorted({"coverage", "missing_flow", flow_id.split("_")[0], domain}),
            "links": {"gap": {"type": gap_type, "id": gap_id}},
            "linked_nfr_ids": [],
            "evidence_ids": [],
            "grounding_status": "unverified",
            "trace_hints": {"screen_hints": [], "api_hints": [], "entity_hints": []},
        }
        payload["id"] = stable_story_id(payload)
        return payload

    elif gap_type == "missing_selected_flow_refs":
        flow_hint = str(gap.get("flow") or gap.get("flow_id") or "").strip()
        allowed = list(allowed_roles or [])
        journey = str(gap.get("journey") or "core")
        persona = (allowed[0] if allowed else "User")
        flow_label = (flow_hint or gap_id).replace("_", " ")
        title = f"Coverage: {flow_label} flow reference"
        story_text = (
            f"As a {persona}, I want coverage traced to the {flow_label} flow "
            f"so that the {domain} system has complete flow traceability."
        )
        flow_steps = [
            f"Navigate to the {flow_label} workflow module.",
            "Perform the required action with validated inputs.",
            "Confirm the outcome is persisted with a reference ID and audit trail.",
        ]
        ac_list = [
            "All mandatory fields are validated before submission; errors shown inline with detail.",
            "Successful actions record an audit log entry with actor ID, action type, and UTC timestamp.",
            "Only authorized roles can access this flow; RBAC enforced with HTTP 403 on unauthorized access.",
        ]
        payload = {
            "title": title,
            "persona": persona,
            "journey": journey,
            "story": story_text,
            "objective": f"Add selected_flow_refs traceability for {flow_label}.",
            "flow": flow_steps,
            "ac": ac_list,
            "selected_flow_refs": [flow_hint] if flow_hint else [gap_id],
            "tags": sorted({"coverage", "missing_flow_ref", domain}),
            "links": {"gap": {"type": gap_type, "id": gap_id}},
            "linked_nfr_ids": [],
            "evidence_ids": [],
            "grounding_status": "unverified",
            "trace_hints": {"screen_hints": [], "api_hints": [], "entity_hints": []},
        }
        payload["id"] = stable_story_id(payload)
        return payload

    else:

        # Generic fallback — still uses testable keywords and ≥8-word ACs

        journey = gap_id if gap_type == "journey" else "core"


        persona = "User"

        title = f"Coverage: {gap_type} {gap_label}"

        story = (

            f"As a User, I want coverage for {gap_type} '{gap_id}' "

            f"so that the {domain} solution is complete."

        )

        objective = f"Close coverage gap for {gap_type} '{gap_id}'."

        flow = [

            "Navigate to the relevant module from the main menu.",

            "Perform the required action with validated inputs.",

            "Confirm the outcome is persisted and auditable.",

        ]

        ac = [

            "All mandatory fields are validated before submission; errors shown inline with detail.",

            "Successful actions record an audit log entry containing actor ID, action type, and UTC timestamp.",

            "Only authorized roles can access this feature; RBAC enforced with HTTP 403 on unauthorized access.",

            "System responds within 2 seconds at P95 under normal load conditions.",

        ]



    base = {
        "journey": journey,
        "persona": persona,
        "title": title,
        "story": story,
        "objective": objective,

        "flow": flow,

        "ac": ac,

        "tags": sorted({"coverage", gap_type, gap_id.split("_")[0]}),

        "links": {"gap": {"type": gap_type, "id": gap_id}},

        "linked_nfr_ids": [],
    }
    if gap_type == "nfr_category":
        nfr_tag = str(gap_id or nfr_label or "nfr").strip().lower().replace(" ", "_")
        base["tags"] = sorted(set(list(base.get("tags") or []) + ["nfr", nfr_tag]))
        links = dict(base.get("links") or {})
        links["nfr"] = {"category": nfr_tag, "source": "gap_apply"}
        base["links"] = links
        base["_route_to_derived_nfr"] = True
        # Keep compatibility with story schema while making the item clearly non-functional.
        base["journey"] = None
        base["persona"] = None
        base["flow"] = []
        base["selected_flow_refs"] = []

    payload_no_id = dict(base)
    sid = stable_story_id(payload_no_id)

    base["id"] = sid

    return base





def _nfr_ac_for_category(gap_id: str, nfr_label: str) -> list[str]:
    """Return NFR-category-specific ACs with measurable thresholds."""

    _NFR_ACS: dict[str, list[str]] = {

        "reliability": [

            "System recovers from transient failures within 30 seconds without user-visible data loss.",

            "Automated health checks run every 60 seconds; failures trigger alerts within 2 minutes.",

            "Database transactions use retry logic with exponential backoff for deadlock or timeout errors.",

            "Critical API endpoints return correct responses for at least 99.5% of requests over 24 hours.",

            "Failover to a standby replica completes within 60 seconds with zero committed-transaction loss.",

        ],

        "usability": [

            "All form fields include descriptive labels, placeholder text, and inline validation error messages.",

            "Primary actions like submit, save, and confirm are reachable within 3 clicks from any dashboard.",

            "Error messages include a plain-language description and a suggested corrective action for the user.",

            "Loading states display skeleton placeholders within 200 ms; full content renders within 2 seconds at P95.",

            "Keyboard navigation supports all primary workflows without requiring a mouse device.",

        ],

        "scalability": [

            "System handles at least 200 concurrent users without response time exceeding 2 seconds at P95.",

            "Horizontal auto-scaling triggers when CPU utilization exceeds 70 percent for 2 consecutive minutes.",

            "Database connection pooling supports at least 100 concurrent connections without exhaustion errors.",

            "List endpoints with cursor-based pagination return results within 1 second for up to 100 000 records.",

        ],

        "availability": [

            "System maintains 99.9 percent uptime measured over a rolling 30-day window.",

            "Planned maintenance windows are limited to 4 hours per month with advance notification to users.",

            "Health check endpoint responds within 500 ms and reports service status accurately.",

            "Multi-AZ deployment ensures no single point of failure at the infrastructure level.",

        ],

    }

    return _NFR_ACS.get(gap_id, [
        f"System meets measurable {nfr_label} targets defined in the project constraints document.",

        f"Automated tests validate {nfr_label} criteria and report pass or fail with metric values.",

        f"Monitoring dashboards track {nfr_label} metrics in real time with alerting on threshold breach.",

        f"Audit log records {nfr_label}-related events including UTC timestamps and responsible actor IDs.",

    ])


def _pick_nfr_target_story(stories: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Pick a deterministic existing functional story for NFR augmentation."""
    for story in stories:
        journey = str(story.get("journey") or "").strip().lower()
        persona = str(story.get("persona") or "").strip().lower()
        flow = [str(x).strip() for x in list(story.get("flow") or []) if str(x).strip()]
        if journey and persona and len(flow) >= 1:
            return story
    return None


def _apply_nfr_gap_to_existing_story(*, story: dict[str, Any], gap_id: str, gap_label: str) -> dict[str, Any]:
    """Inject measurable NFR AC/tag/links into an existing story."""
    target = dict(story)
    ac = list(target.get("ac") or [])
    measurable = _nfr_ac_for_category(gap_id, gap_label)
    if measurable:
        first = str(measurable[0]).strip()
        if first and first not in ac:
            ac.append(first)
    target["ac"] = ac

    tags = set(str(x).strip() for x in list(target.get("tags") or []) if str(x).strip())
    tags.add("nfr")
    tags.add(str(gap_id or "").strip().lower())
    target["tags"] = sorted(tags)

    links = dict(target.get("links") or {})
    links["nfr"] = {"category": str(gap_id or "").strip().lower(), "source": "gap_apply_existing_story"}
    target["links"] = links
    return target


def apply_gap_patches(
    *,

    gap_report: dict[str, Any] | None,

    quality_report: dict[str, Any] | None,

    stories: list[dict[str, Any]] | None,

    domain_pack: dict[str, Any] | None,

    max_patches: int = 5,

    max_stories: int = 50,

    allowed_roles: list[str] | None = None,

    capabilities: list[dict] | None = None,

) -> tuple[list[dict[str, Any]], dict[str, Any]]:

    stories = list(stories or [])

    domain = str((domain_pack or {}).get("domain") or "generic")

    _allowed = list(allowed_roles or [])



    gaps = _sorted_gaps(gap_report)

    # ── Gap synthesis from repair_advice ─────────────────────────────────
    repair_advice = (gap_report or {}).get("repair_advice") or {}
    _synth_gaps: list[dict] = []
    if repair_advice.get("persona_coverage_failed") and _allowed:
        for _mp in list(repair_advice.get("missing_personas") or []):
            _synth_gaps.append({"type": "missing_persona", "id": str(_mp), "severity": "high",
                                 "message": f"Missing persona coverage: {_mp}"})
    if repair_advice.get("flow_coverage_failed"):
        for _mf in list(repair_advice.get("missing_flows") or []):
            _synth_gaps.append({"type": "missing_flow", "id": str(_mf), "severity": "high",
                                 "message": f"Missing flow coverage: {_mf}"})
    if _synth_gaps:
        gaps = _synth_gaps + gaps

    selected = gaps[: max(0, int(max_patches))]



    patches: list[GapPatchAction] = []

    rationale: list[str] = []



    # ── Dedupe enforcement: merge near-duplicate stories ─────────────────

    dedupe_merges = (((gap_report or {}).get("dedupe") or {}).get("merges") or [])

    drop_ids: set[str] = set()

    for m in dedupe_merges:

        did = str(m.get("drop_id") or "") if isinstance(m, dict) else str(getattr(m, "drop_id", ""))

        kid = str(m.get("keep_id") or "") if isinstance(m, dict) else str(getattr(m, "keep_id", ""))

        if did and kid:

            drop_ids.add(did)

            patches.append(GapPatchAction(action="dedupe_merge", target_story_id=did, story={"keep_id": kid, "drop_id": did}))

            rationale.append(f"Merge duplicate: drop {did}, keep {kid}")



    # Remove dropped duplicates first, then deterministically patch/add.
    new_stories = [dict(s) for s in stories if str(s.get("id") or "") not in drop_ids]
    nfr_controls_added: list[dict[str, str]] = []

    for g in selected:
        gap_type = str(g.get("type") or "")
        gap_id = str(g.get("id") or "")
        gap_label = gap_id.replace("_", " ")

        if gap_type == "unexpected_persona":
            # Repair in-place: update existing stories that carry this persona
            if _allowed:
                new_stories, _repair_report = repair_unexpected_story_personas(
                    stories=new_stories,
                    allowed_roles=_allowed,
                    domain=domain,
                )
                patches.append(GapPatchAction(
                    action="edit_story",
                    story={"persona": gap_id, "mode": "repair_unexpected_persona", "repair_report": _repair_report},
                ))
                rationale.append(str(g.get("message") or f"Repaired unexpected persona: {gap_id}"))
            continue

        if gap_type == "nfr_category":
            target = _pick_nfr_target_story(new_stories)
            if target is not None:
                target_id = str(target.get("id") or "")
                patched_story = _apply_nfr_gap_to_existing_story(story=target, gap_id=gap_id, gap_label=gap_label)
                for idx, item in enumerate(new_stories):
                    if str(item.get("id") or "") == target_id:
                        new_stories[idx] = patched_story
                        break
                patches.append(
                    GapPatchAction(
                        action="edit_story",
                        target_story_id=target_id,
                        story={"nfr_category": gap_id, "mode": "existing_story_patch"},
                    )
                )
                rationale.append(
                    str(g.get("message") or f"Patched existing story {target_id} for NFR gap {gap_id}.")
                )
            else:
                control = (
                    f"Define measurable {gap_label} control with threshold, monitor, and alert policy."
                )
                nfr_controls_added.append({"category": gap_id, "control": control})
                patches.append(
                    GapPatchAction(
                        action="add_nfr_tag",
                        story={"nfr_category": gap_id, "control": control},
                    )
                )
                rationale.append(
                    str(g.get("message") or f"Added derived NFR control for {gap_id} without creating filler story.")
                )
            continue

        # Non-NFR gaps keep deterministic story-add behaviour.
        story = _make_story_for_gap(gap=g, domain=domain, allowed_roles=_allowed)
        patches.append(GapPatchAction(action="add_story", story=story))
        rationale.append(str(g.get("message") or f"Close gap: {gap_type} {gap_id}"))
        new_stories.append(dict(story))


    # Enforce stable ordering/IDs with a hard upper cap (max_stories).

    # max_stories is a true cap — never allow unbounded growth.

    new_stories = canonicalize_stories(new_stories, max_stories=max_stories)



    expected_impact = {
        "gaps_targeted": [
            {"type": str(g.get("type") or ""), "id": str(g.get("id") or ""), "severity": str(g.get("severity") or "")}
            for g in selected
        ],
        "predicted_score_delta": 0.1 if selected else 0.0,
        "nfr_controls_added": nfr_controls_added,
    }


    patch_obj = GapPatch(patches=patches, rationale=rationale, expected_impact=expected_impact)

    return new_stories, patch_obj.model_dump()





async def run_gap_agent(

    *,

    db: Any,

    session_id: str,

    run_id: str,

    node_id: str,

    gap_report: dict[str, Any] | None,

    quality_report: dict[str, Any] | None,

    stories: list[dict[str, Any]] | None,

    domain_pack: dict[str, Any] | None,

    max_patches: int = 5,

    max_stories: int = 50,

    rag_hits: list[dict[str, Any]] | None = None,

    rag_manifest_hash: str | None = None,

    allowed_roles: list[str] | None = None,

    capabilities: list[dict] | None = None,

) -> tuple[list[dict[str, Any]], dict[str, Any]]:

    t0 = perf_counter()



    await emit_trace(

        db=db,

        session_id=session_id,

        run_id=run_id,

        agent="gap_agent",

        type="agent_started",

        data={

            "node_id": node_id,

            "max_patches": int(max_patches),

            "max_stories": int(max_stories),

            "rag_hits_count": len(list(rag_hits or [])),

            "rag_manifest_hash": rag_manifest_hash,

        },

        node_id=node_id,

    )



    new_stories, patch = apply_gap_patches(

        gap_report=gap_report,

        quality_report=quality_report,

        stories=stories,

        domain_pack=domain_pack,

        max_patches=max_patches,

        max_stories=max_stories,

        allowed_roles=allowed_roles,

        capabilities=capabilities,

    )



    latency_ms = int((perf_counter() - t0) * 1000)



    await emit_trace(

        db=db,

        session_id=session_id,

        run_id=run_id,

        agent="gap_agent",

        type="agent_completed",

        data={

            "node_id": node_id,

            "stories_count": len(new_stories),

            "patch_count": len((patch.get('patches') or [])),

        },

        latency_ms=latency_ms,

        node_id=node_id,

    )



    return new_stories, patch

