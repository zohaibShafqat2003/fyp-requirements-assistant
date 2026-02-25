from __future__ import annotations

import json
from typing import Any

from orchestrator.trace import emit_trace

import af.runtime as af_runtime

from maf.agents.system_analyst import build_context_pack
from maf.agents._schema_guard import ContextPackMaf

from af.tools.rag_tools import tool_rag_search

from .base import AgentResult, BaseAFAgent, af_mock_mode, run_with_schema, stable_json


class SystemAnalystAFAgent(BaseAFAgent):
    name = "system_analyst"

    def build_messages(
        self, *, brief: dict[str, Any], domain_pack: dict[str, Any] | None
    ) -> list[dict[str, str]]:
        constraints = brief.get("constraints")
        return [
            {
                "role": "system",
                "content": "You are a System Analyst. Produce structured system analysis as strict JSON.",
            },
            {
                "role": "user",
                "content": (
                    f"Title: {brief.get('title')}\n"
                    f"Scope: {brief.get('scope')}\n"
                    f"Constraints: {constraints}\n"
                    f"Domain: {(domain_pack or {}).get('domain')}\n"
                    f"Journey: {(domain_pack or {}).get('journey')}"
                ),
            },
        ]

    def _forced_response_text(
        self,
        *,
        messages: list[dict[str, str]],
        context_items: list[dict[str, Any]],
        model_config: dict[str, Any],
    ) -> str | None:
        """Mock-mode only: deterministic ContextPackMaf via build_context_pack."""
        _ = messages, model_config
        payload = context_items[0] if context_items else {}
        out = build_context_pack(
            brief=payload.get("brief"),
            domain_pack=payload.get("domain_pack"),
            agent_kit=payload.get("agent_kit"),
            rag_hits=list(payload.get("rag_hits") or []),
            rag_manifest_hash=payload.get("rag_manifest_hash"),
        )
        return json.dumps(out, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


async def run_system_analyst_agent_af(
    *,
    db: Any,
    session_id: str,
    run_id: str,
    node_id: str,
    brief: dict[str, Any] | None,
    domain_pack: dict[str, Any] | None,
    agent_kit: dict[str, Any] | None,
    rag_hits: list[dict[str, Any]],
    rag_manifest_hash: str | None,
) -> AgentResult:
    brief_d = dict(brief or {})

    if af_mock_mode():
        # Unit-test / mock path: uses _forced_response_text via BaseAFAgent.
        agent = SystemAnalystAFAgent(runtime_module=af_runtime)
        messages = agent.build_messages(brief=brief_d, domain_pack=domain_pack)
        context_items = [
            {
                "brief": brief_d,
                "domain_pack": domain_pack,
                "agent_kit": agent_kit,
                "rag_hits": list(rag_hits or []),
                "rag_manifest_hash": rag_manifest_hash,
            }
        ]
        model_config = dict(
            (brief_d.get("run_config") if isinstance(brief_d.get("run_config"), dict) else {}) or {}
        )
        return await agent.run(
            db=db,
            session_id=session_id,
            run_id=run_id,
            node_id=node_id,
            messages=messages,
            context_items=context_items,
            tools=[tool_rag_search],
            middleware=[],
            model_config=model_config,
        )

    # ── Phase E path: run_with_schema ────────────────────────────────────────
    _schema_json = json.dumps(ContextPackMaf.model_json_schema(), ensure_ascii=False)
    instructions = (
        "You are a System Analyst.\n"
        "Return ONLY valid JSON matching this exact JSON Schema. "
        "No prose, no markdown, no code fences.\n"
        f"Schema: {_schema_json}"
    )
    messages = [
        {"role": "system", "content": instructions},
        {"role": "user", "content": f"brief={stable_json(brief_d)}"},
        {"role": "user", "content": f"domain_pack={stable_json(domain_pack or {})}"},
        {"role": "user", "content": f"rag_hits={stable_json(rag_hits or [])}"},
    ]

    result = await run_with_schema(
        agent_name="system_analyst",
        system_instructions=instructions,
        messages=messages,
        context_items=[],
        tools=[tool_rag_search],
        allowlist={"tool_rag_search"},
        output_model=ContextPackMaf,
        max_retries=2,
        fail_on_schema_error=False,
    )

    # Emit per-attempt parse-error traces (backwards compat with phaseD retry test).
    for i, err in enumerate(result.parse_errors):
        await emit_trace(
            db=db,
            session_id=session_id,
            run_id=run_id,
            agent="af",
            type="af.schema_invalid",
            data={
                "node_id": node_id,
                "attempt": i + 1,
                "error": err[:1200],
                "output_type": "str",
            },
            node_id=node_id,
        )

    if result.value is None:
        await emit_trace(
            db=db,
            session_id=session_id,
            run_id=run_id,
            agent="af",
            type="af.retry_exhausted",
            data={
                "node_id": node_id,
                "error": (result.parse_errors[-1] if result.parse_errors else "unknown")[:1200],
            },
            node_id=node_id,
        )
        raise RuntimeError(
            f"AF SystemAnalyst failed schema validation after retries: {result.parse_errors}"
        )

    return AgentResult(
        output=result.value.model_dump(),
        usage=result.usage,
        raw=result.raw_text,
    )


