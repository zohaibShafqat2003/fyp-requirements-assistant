from __future__ import annotations

import json
from typing import Any

from orchestrator.trace import emit_trace

import af.runtime as af_runtime

from maf.agents.leaddev_agent import build_dev_plan
from maf.state.contracts import DevPlan

from .base import AgentResult, BaseAFAgent, af_mock_mode, run_with_schema, stable_json


class LeadDevAFAgent(BaseAFAgent):
    name = "leaddev_agent"

    def build_messages(
        self,
        *,
        brief: dict[str, Any],
        stories: list[dict[str, Any]],
        uiux_pack: dict[str, Any] | None,
        context_pack: dict[str, Any] | None,
    ) -> list[dict[str, str]]:
        return [
            {
                "role": "system",
                "content": "You are a Lead Developer Agent. Produce DevPlan as strict JSON.",
            },
            {
                "role": "user",
                "content": (
                    f"Title: {brief.get('title')}\n"
                    f"Scope: {brief.get('scope')}\n"
                    f"Domain: {(context_pack or {}).get('domain')}\n"
                    f"Story count: {len(list(stories or []))}\n"
                    f"UIUX present: {bool(uiux_pack)}\n"
                    "Return: a JSON object matching DevPlan schema."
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
        """Mock-mode only: deterministic DevPlan via build_dev_plan."""
        _ = messages, model_config
        payload = context_items[0] if context_items else {}
        stories = list(payload.get("stories") or [])
        uiux_pack = payload.get("uiux_pack")
        context_pack = payload.get("context_pack")
        domain_pack = payload.get("domain_pack")
        out = build_dev_plan(
            stories=stories,
            uiux_pack=uiux_pack,
            context_pack=context_pack,
            domain_pack=domain_pack,
        )
        return json.dumps(out, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


async def run_leaddev_agent_af(
    *,
    db: Any,
    session_id: str,
    run_id: str,
    node_id: str,
    brief: dict[str, Any] | None,
    stories: list[dict[str, Any]] | None,
    uiux_pack: dict[str, Any] | None,
    context_pack: dict[str, Any] | None,
    domain_pack: dict[str, Any] | None,
    rag_hits: list[dict[str, Any]] | None,
    rag_manifest_hash: str | None,
) -> AgentResult:
    brief_d = dict(brief or {})
    stories_d = list(stories or [])

    if af_mock_mode():
        # Unit-test / mock path: uses _forced_response_text via BaseAFAgent.
        agent = LeadDevAFAgent(runtime_module=af_runtime)
        messages = agent.build_messages(
            brief=brief_d,
            stories=stories_d,
            uiux_pack=uiux_pack,
            context_pack=context_pack,
        )
        context_items = [
            {
                "brief": brief_d,
                "stories": stories_d,
                "uiux_pack": uiux_pack,
                "context_pack": context_pack,
                "domain_pack": domain_pack,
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
            tools=[],
            middleware=[],
            model_config=model_config,
        )

    # ── Phase E path: run_with_schema ────────────────────────────────────────────
    _schema_json = json.dumps(DevPlan.model_json_schema(), ensure_ascii=False)
    instructions = (
        "You are the Lead Developer Agent.\n"
        "Return ONLY valid JSON matching this exact JSON Schema. "
        "No prose, no markdown, no code fences.\n"
        f"Schema: {_schema_json}"
    )
    messages = [
        {"role": "system", "content": instructions},
        {"role": "user", "content": f"brief={stable_json(brief_d)}"},
        {"role": "user", "content": f"stories={stable_json(stories_d)}"},
        {"role": "user", "content": f"uiux_pack={stable_json(uiux_pack or {})}"},
        {"role": "user", "content": f"context_pack={stable_json(context_pack or {})}"},
    ]

    result = await run_with_schema(
        agent_name="leaddev_agent",
        system_instructions=instructions,
        messages=messages,
        context_items=[],
        tools=[],
        allowlist=set(),
        output_model=DevPlan,
        max_retries=2,
    )

    if result.parse_errors:
        await emit_trace(
            db=db,
            session_id=session_id,
            run_id=run_id,
            agent="af",
            type="af.schema_parse_retries",
            data={
                "node_id": node_id,
                "agent": "leaddev_agent",
                "parse_errors": result.parse_errors,
            },
            node_id=node_id,
        )

    return AgentResult(
        output=result.value.model_dump() if result.value is not None else {},
        usage=result.usage,
        raw=result.raw_text,
    )
