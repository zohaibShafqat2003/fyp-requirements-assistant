from __future__ import annotations

from typing import Any

from af.tools._decorators import ai_function
from af.tools._trace import af_tool_trace
from af.tools.policies import assert_tool_allowed
from maf.tools import compose as maf_compose


@ai_function(name="tool_compose_bundle")
async def tool_compose_bundle(
    *,
    db: Any,
    session_id: str,
    run_id: str,
    node_id: str,
    state: dict[str, Any],
) -> dict[str, Any]:
    """AF wrapper for bundle composition.

    Contract must match `maf.tools.compose.tool_compose_bundle` exactly.
    """

    tool_name = "tool_compose_bundle"
    assert_tool_allowed(tool_name)

    context_pack_dict = state.get("context_pack") or {}
    stories = list(state.get("stories") or [])
    quality_report_dict = state.get("quality_report") or {}
    gap_report_dict = state.get("gap_report") or {}

    args = {
        "has_context_pack": bool(context_pack_dict),
        "story_count": len(stories),
        "has_quality": bool(quality_report_dict),
        "has_gaps": bool(gap_report_dict),
    }

    async def _call() -> dict[str, Any]:
        return await maf_compose._compose_bundle_impl(
            db=db,
            session_id=session_id,
            run_id=run_id,
            node_id=node_id,
            state=state,
        )

    def _out_summary(res: dict[str, Any]) -> dict[str, Any]:
        counts = res.get("counts") or {}
        return {
            "artifacts": counts.get("artifacts"),
            "stories": counts.get("stories"),
        }

    return await af_tool_trace(
        db=db,
        session_id=session_id,
        run_id=run_id,
        node_id=node_id,
        tool_name=tool_name,
        tool_args=args,
        input_summary={"story_count": len(stories), "has_context_pack": bool(context_pack_dict)},
        call=_call,
        output_summary_fn=_out_summary,
    )
