from __future__ import annotations

from typing import Any

from dda.factory import prepare_agentkit
from dda.models import BriefInput
from maf.tools.trace_bridge import tool_trace
from orchestrator.trace import emit_trace


async def _dda_prepare_impl(*, brief: dict[str, Any]) -> dict[str, Any]:
    return await _dda_prepare_impl_with_role_state(brief=brief, role_state=None)


async def _dda_prepare_impl_with_role_state(
    *,
    brief: dict[str, Any],
    role_state: dict[str, Any] | None,
) -> dict[str, Any]:
    brief_obj = BriefInput(**brief)
    requested_roles = [str(r).strip() for r in (brief.get("roles") or []) if str(r).strip()]
    canonical_roles = [str(r).strip() for r in ((role_state or {}).get("canonical_roles") or []) if str(r).strip()]
    source = str((role_state or {}).get("source") or ("brief" if requested_roles else "ontology_fallback"))
    selected_roles = canonical_roles or requested_roles
    kit = prepare_agentkit(brief_obj, brief_roles=selected_roles or None)
    resolved_roles = selected_roles if selected_roles else [str(a.role) for a in kit.agents]
    return {
        "domain_pack": kit.domain_pack.model_dump(),
        "agent_kit": kit.model_dump(),
        "rich_roles": resolved_roles,
        "requested_roles": requested_roles,
        "canonical_roles": canonical_roles,
        "role_source": source,
        "counts": {"agents": len(kit.agents)},
    }


async def tool_dda_prepare(
    *,
    db: Any,
    session_id: str,
    run_id: str,
    node_id: str,
    brief: dict[str, Any],
    role_state: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Prepare DDA AgentKit + DomainPack, with trace emission."""
    brief_roles = [str(r).strip() for r in (brief.get("roles") or []) if str(r).strip()]
    canonical_roles = [str(r).strip() for r in ((role_state or {}).get("canonical_roles") or []) if str(r).strip()]
    source = str((role_state or {}).get("source") or ("brief" if brief_roles else "ontology_fallback"))

    await emit_trace(
        db=db,
        session_id=session_id,
        run_id=run_id,
        agent="DDA_Prepare",
        type="canonical_roles.resolved",
        data={
            "requested_roles": brief_roles,
            "canonical_roles": canonical_roles or brief_roles,
            "source": source,
        },
        node_id=node_id,
    )

    args = {"brief": brief, "role_state": role_state}

    async def _call() -> dict[str, Any]:
        return await _dda_prepare_impl_with_role_state(brief=brief, role_state=role_state)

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
