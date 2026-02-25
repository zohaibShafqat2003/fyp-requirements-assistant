from __future__ import annotations

from time import perf_counter
from typing import Any

from orchestrator.trace import emit_trace

from maf.agents._schema_guard import canonicalize_stories, stable_story_id
from maf.state.contracts import GapPatch, GapPatchAction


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


def _make_story_for_gap(*, gap: dict[str, Any], domain: str) -> dict[str, Any]:
    gap_type = str(gap.get("type") or "gap")
    gap_id = str(gap.get("id") or "missing")

    base = {
        "journey": gap_id if gap_type == "journey" else "core",
        "persona": "User",
        "title": f"Coverage: address {gap_type} {gap_id}",
        "story": f"As a User, I want coverage for {gap_type} '{gap_id}' so that the {domain} solution is complete.",
        "objective": f"Close coverage gap for {gap_type} '{gap_id}'.",
        "flow": ["Open the relevant screen", "Perform the action", "Confirm the outcome"],
        "ac": [
            "The system supports the described journey end-to-end.",
            "Validation errors are shown with actionable messages.",
            "Actions are logged for auditing.",
        ],
        "tags": ["coverage"],
        "links": {"gap": {"type": gap_type, "id": gap_id}},
        "linked_nfr_ids": [],
    }

    payload_no_id = dict(base)
    sid = stable_story_id(payload_no_id)
    base["id"] = sid
    return base


def apply_gap_patches(
    *,
    gap_report: dict[str, Any] | None,
    quality_report: dict[str, Any] | None,
    stories: list[dict[str, Any]] | None,
    domain_pack: dict[str, Any] | None,
    max_patches: int = 5,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    stories = list(stories or [])
    domain = str((domain_pack or {}).get("domain") or "generic")

    gaps = _sorted_gaps(gap_report)
    selected = gaps[: max(0, int(max_patches))]

    patches: list[GapPatchAction] = []
    rationale: list[str] = []

    # Deterministically add a story per selected gap (bounded).
    for g in selected:
        story = _make_story_for_gap(gap=g, domain=domain)
        patches.append(GapPatchAction(action="add_story", story=story))
        rationale.append(str(g.get("message") or f"Close gap: {g.get('type')} {g.get('id')}"))

    new_stories = list(stories)
    for p in patches:
        if p.action == "add_story" and p.story:
            new_stories.append(dict(p.story))

    # Enforce global limits and stable ordering/IDs.
    new_stories = canonicalize_stories(new_stories)

    expected_impact = {
        "gaps_targeted": [
            {"type": str(g.get("type") or ""), "id": str(g.get("id") or ""), "severity": str(g.get("severity") or "")}
            for g in selected
        ],
        "predicted_score_delta": 0.1 if selected else 0.0,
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
    rag_hits: list[dict[str, Any]] | None = None,
    rag_manifest_hash: str | None = None,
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
