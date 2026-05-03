from __future__ import annotations

from typing import Any

from maf.agents._schema_guard import stable_story_id
from maf.utils.persona_resolver import choose_allowed_persona_for_flow


def repair_unexpected_story_personas(
    *,
    stories: list[dict[str, Any]],
    allowed_roles: list[str],
    domain: str,
    journey_persona_map: dict[str, list[str]] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Replace unexpected story personas with allowed alternatives.

    For each story whose persona is not in allowed_roles, resolves the best
    allowed persona using flow/journey keyword rules.  Returns the repaired
    story list and a repair report.
    """
    allowed_set = set(allowed_roles)
    repaired: list[dict[str, Any]] = []
    changes: list[dict[str, Any]] = []

    for story in (stories or []):
        s = dict(story)
        persona = str(s.get("persona") or "").strip()

        if persona and persona not in allowed_set:
            flow_refs = list(s.get("selected_flow_refs") or [])
            journey = str(s.get("journey") or "")
            replacement = None

            for flow in flow_refs:
                replacement = choose_allowed_persona_for_flow(
                    domain=domain,
                    flow=str(flow),
                    journey=journey,
                    allowed_roles=allowed_roles,
                    journey_persona_map=journey_persona_map,
                )
                if replacement:
                    break

            if not replacement:
                replacement = choose_allowed_persona_for_flow(
                    domain=domain,
                    flow=str(s.get("title") or ""),
                    journey=journey,
                    allowed_roles=allowed_roles,
                    journey_persona_map=journey_persona_map,
                )

            if replacement and replacement in allowed_set:
                changes.append({
                    "story_id": s.get("id"),
                    "from": persona,
                    "to": replacement,
                })
                s["persona"] = replacement

        repaired.append(s)

    return repaired, {
        "repaired_count": len(changes),
        "changes": changes,
    }


def add_missing_persona_story(
    *,
    persona: str,
    domain: str,
    journey: str,
    flow: str | None,
    allowed_roles: list[str],
) -> dict[str, Any]:
    """Generate a minimal but valid coverage story for a missing persona.

    The story is grounded in the provided flow (if any) and tagged for
    traceability.  A stable ID is derived from the payload so re-runs are
    deterministic.
    """
    flow_clean = str(flow or "").strip()
    flow_label = (flow_clean or journey).replace("_", " ")
    journey_clean = str(journey or "general_workflow").strip()

    story_text = (
        f"As a {persona}, I want to review and complete {flow_label}, "
        f"so that my responsibility is represented with traceable accountability."
    )
    flow_steps = [
        f"{persona} opens the relevant work queue for {flow_label}.",
        f"{persona} reviews pending records and validation messages.",
        f"{persona} completes the required action with full audit logging.",
    ]
    acs = [
        f"Given {persona} has the required permission, when the queue is opened, "
        f"then only authorized records are visible.",
        "Given the action is completed, when the record is saved, then actor ID, "
        "timestamp, and correlation ID are audit logged.",
        "Given required fields are missing, when submission is attempted, then the "
        "system blocks completion and displays validation errors.",
    ]

    payload_no_id = {
        "title": f"{persona} Review {flow_label.title()}",
        "persona": persona,
        "journey": journey_clean,
        "story": story_text,
    }
    sid = stable_story_id(payload_no_id)

    return {
        "id": sid,
        "title": f"{persona} Review {flow_label.title()}",
        "persona": persona,
        "journey": journey_clean,
        "story": story_text,
        "objective": f"Ensure {persona} has explicit workflow coverage for {flow_label}.",
        "flow": flow_steps,
        "ac": acs,
        "selected_flow_refs": [flow_clean] if flow_clean else [],
        "capability_name": None,
        "tags": ["persona_coverage", domain],
        "evidence_ids": [],
        "grounding_status": "unverified",
        "trace_hints": {
            "screen_hints": [],
            "api_hints": [],
            "entity_hints": [],
        },
    }
