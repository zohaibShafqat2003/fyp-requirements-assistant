from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel

from orchestrator.trace import emit_trace

import af.runtime as af_runtime

from maf.agents.gap_agent import apply_gap_patches

from .base import AgentResult, BaseAFAgent, af_mock_mode, run_with_schema, stable_json


class GapAgentOut(BaseModel):
    """Pydantic wrapper: AF gap agent returns {\"stories\": [...], \"patch\": {...}}"""

    stories: list[dict[str, Any]]
    patch: dict[str, Any]


class GapAFAgent(BaseAFAgent):
    name = "gap_agent"

    def build_messages(
        self,
        *,
        brief: dict[str, Any],
        domain_pack: dict[str, Any] | None,
        max_patches: int,
    ) -> list[dict[str, str]]:
        return [
            {
                "role": "system",
                "content": "You are a Gap Remediation Agent. Produce patched stories as strict JSON.",
            },
            {
                "role": "user",
                "content": (
                    f"Title: {brief.get('title')}\n"
                    f"Domain: {(domain_pack or {}).get('domain')}\n"
                    f"Max patches: {int(max_patches)}\n"
                    "Return a JSON object with keys: stories, patch."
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
        """Mock-mode only: deterministic gap patches via apply_gap_patches."""
        _ = messages, model_config
        payload = context_items[0] if context_items else {}
        gap_report = payload.get("gap_report")
        quality_report = payload.get("quality_report")
        stories = list(payload.get("stories") or [])
        domain_pack = payload.get("domain_pack")
        max_patches = int(payload.get("max_patches") or 5)
        new_stories, patch = apply_gap_patches(
            gap_report=gap_report,
            quality_report=quality_report,
            stories=stories,
            domain_pack=domain_pack,
            max_patches=max_patches,
        )
        out = {"stories": new_stories, "patch": patch}
        return json.dumps(out, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


async def run_gap_agent_af(
    *,
    db: Any,
    session_id: str,
    run_id: str,
    node_id: str,
    brief: dict[str, Any] | None,
    gap_report: dict[str, Any] | None,
    quality_report: dict[str, Any] | None,
    stories: list[dict[str, Any]] | None,
    domain_pack: dict[str, Any] | None,
    max_patches: int,
    rag_hits: list[dict[str, Any]] | None,
    rag_manifest_hash: str | None,
) -> AgentResult:
    brief_d = dict(brief or {})

    if af_mock_mode():
        # Unit-test / mock path: uses _forced_response_text via BaseAFAgent.
        agent = GapAFAgent(runtime_module=af_runtime)
        messages = agent.build_messages(
            brief=brief_d, domain_pack=domain_pack, max_patches=int(max_patches)
        )
        context_items = [
            {
                "brief": brief_d,
                "gap_report": gap_report,
                "quality_report": quality_report,
                "stories": list(stories or []),
                "domain_pack": domain_pack,
                "max_patches": int(max_patches),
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
    _schema_json = json.dumps(GapAgentOut.model_json_schema(), ensure_ascii=False)
    instructions = (
        "You are the Gap Remediation Agent.\n"
        "Return ONLY valid JSON matching this exact JSON Schema. "
        "No prose, no markdown, no code fences.\n"
        f"Schema: {_schema_json}"
    )
    messages = [
        {"role": "system", "content": instructions},
        {"role": "user", "content": f"brief={stable_json(brief_d)}"},
        {"role": "user", "content": f"gap_report={stable_json(gap_report or {})}"},
        {"role": "user", "content": f"quality_report={stable_json(quality_report or {})}"},
        {"role": "user", "content": f"stories={stable_json(stories or [])}"},
        {"role": "user", "content": f"domain_pack={stable_json(domain_pack or {})}"},
        {"role": "user", "content": f"max_patches={int(max_patches)}"},
    ]

    result = await run_with_schema(
        agent_name="gap_agent",
        system_instructions=instructions,
        messages=messages,
        context_items=[],
        tools=[],
        allowlist=set(),
        output_model=GapAgentOut,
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
                "agent": "gap_agent",
                "parse_errors": result.parse_errors,
            },
            node_id=node_id,
        )

    # maf/runner.py active mode: af_out.output.get("stories")
    return AgentResult(
        output=result.value.model_dump() if result.value is not None else {},
        usage=result.usage,
        raw=result.raw_text,
    )
