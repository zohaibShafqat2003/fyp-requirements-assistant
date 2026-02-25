from __future__ import annotations

from typing import Any

from af.tools._decorators import ai_function
from af.tools._trace import af_tool_trace
from af.tools.policies import assert_tool_allowed
from maf.tools import dda as maf_dda


@ai_function(name="tool_dda_prepare")
async def tool_dda_prepare(
    *,
    db: Any,
    session_id: str,
    run_id: str,
    node_id: str,
    brief: dict[str, Any],
) -> dict[str, Any]:
    """AF wrapper for DDA prepare.

    Contract must match `maf.tools.dda.tool_dda_prepare` exactly.
    """

    tool_name = "tool_dda_prepare"
    assert_tool_allowed(tool_name)

    args = {"brief": brief}

    async def _call() -> dict[str, Any]:
        return await maf_dda._dda_prepare_impl(brief=brief)

    def _out_summary(res: dict[str, Any]) -> dict[str, Any]:
        return {
            "agents": (res.get("counts") or {}).get("agents"),
            "domain_pack_keys": sorted(list((res.get("domain_pack") or {}).keys()))[:20],
        }

    return await af_tool_trace(
        db=db,
        session_id=session_id,
        run_id=run_id,
        node_id=node_id,
        tool_name=tool_name,
        tool_args=args,
        input_summary={"brief_keys": sorted(list(brief.keys()))[:30]},
        call=_call,
        output_summary_fn=_out_summary,
    )
