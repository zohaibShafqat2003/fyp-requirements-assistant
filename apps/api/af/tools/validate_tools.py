from __future__ import annotations

from typing import Any

from af.tools._decorators import ai_function
from af.tools._trace import af_tool_trace
from af.tools.policies import assert_tool_allowed
from validate.ambiguity import detect_ambiguities
from validate.coverage import compute_coverage
from validate.dedupe import dedupe_stories
from validate.rules import score_invest, score_iso, aggregate_scores


@ai_function(name="tool_validate_quality")
async def tool_validate_quality(
    *,
    db: Any,
    session_id: str,
    run_id: str,
    node_id: str,
    stories: list[dict[str, Any]],
    invest_threshold: float = 4.3,
    iso_threshold: float = 3.5,
) -> dict[str, Any]:
    """AF wrapper for rule-based validation (INVEST/ISO + gaps).

    Not wired into the MAF runner in Phase B; provided for future AF agents.
    """

    tool_name = "tool_validate_quality"
    assert_tool_allowed(tool_name)

    args = {
        "stories": stories,
        "invest_threshold": invest_threshold,
        "iso_threshold": iso_threshold,
    }

    async def _call() -> dict[str, Any]:
        invest_scores = []
        iso_scores = []
        story_scores = []
        for story in list(stories or []):
            inv = score_invest(story)
            iso = score_iso(story)
            invest_scores.append(inv)
            iso_scores.append(iso)
            story_scores.append(
                {
                    "story_id": story.get("id"),
                    "invest": inv.model_dump(),
                    "iso": iso.model_dump(),
                }
            )

        avg_invest, avg_iso, status, thresholds_met = aggregate_scores(
            invest_scores,
            iso_scores,
            invest_threshold=invest_threshold,
            iso_threshold=iso_threshold,
        )

        ambiguity_findings = detect_ambiguities(stories)
        dedupe = dedupe_stories(stories)
        coverage = compute_coverage(stories)

        return {
            "story_scores": story_scores,
            "global_summary": {
                "avg_invest": avg_invest,
                "avg_iso": avg_iso,
                "status": status,
                "thresholds_met": thresholds_met,
                "total_stories": len(list(stories or [])),
            },
            "ambiguity_findings": ambiguity_findings,
            "dedupe": dedupe,
            "coverage": coverage,
        }

    def _out_summary(res: dict[str, Any]) -> dict[str, Any]:
        gs = res.get("global_summary") or {}
        return {
            "total_stories": gs.get("total_stories"),
            "status": gs.get("status"),
            "thresholds_met": gs.get("thresholds_met"),
        }

    return await af_tool_trace(
        db=db,
        session_id=session_id,
        run_id=run_id,
        node_id=node_id,
        tool_name=tool_name,
        tool_args=args,
        input_summary={"stories": len(list(stories or []))},
        call=_call,
        output_summary_fn=_out_summary,
    )
