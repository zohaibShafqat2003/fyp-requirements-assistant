from __future__ import annotations

from typing import Any

from dda.factory import prepare_agentkit
from dda.models import BriefInput
from maf.tools.trace_bridge import tool_trace


async def _dda_prepare_impl(*, brief: dict[str, Any]) -> dict[str, Any]:
    brief_obj = BriefInput(**brief)
    kit = prepare_agentkit(brief_obj)
    return {
        "domain_pack": kit.domain_pack.model_dump(),
        "agent_kit": kit.model_dump(),
        "counts": {"agents": len(kit.agents)},
    }


async def tool_dda_prepare(
    *,
    db: Any,
    session_id: str,
    run_id: str,
    node_id: str,
    brief: dict[str, Any],
) -> dict[str, Any]:
    """Prepare DDA AgentKit + DomainPack, with trace emission."""
    args = {"brief": brief}

    async def _call() -> dict[str, Any]:
        return await _dda_prepare_impl(brief=brief)

    def _out_summary(res: dict[str, Any]) -> dict[str, Any]:
        return {
            "agents": (res.get("counts") or {}).get("agents"),
            "domain_pack_keys": sorted(list((res.get("domain_pack") or {}).keys()))[:20],
        }

    return await tool_trace(
        db=db,
        session_id=session_id,
        run_id=run_id,
        node_id=node_id,
        tool_name="tool_dda_prepare",
        tool_args=args,
        input_summary={"brief_keys": sorted(list(brief.keys()))[:30]},
        call=_call,
        output_summary_fn=_out_summary,
    )
