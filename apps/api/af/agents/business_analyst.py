from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, Field

from orchestrator.trace import emit_trace

import af.runtime as af_runtime

from maf.agents.business_analyst import generate_stories

from .base import AgentResult, BaseAFAgent, af_mock_mode, run_with_schema, stable_json


class StorySchema(BaseModel):
    """Per-story shape Gemini must produce — mirrors StoryForValidation."""

    id: str = Field(..., description="Stable story ID, e.g. MAF-HW-1")
    title: str = Field(..., min_length=3)
    story: str = Field(
        ...,
        description='User story in format: As a <persona>, I want <goal>, so that <value>.',
    )
    persona: str | None = None
    journey: str | None = None
    objective: str | None = None
    flow: list[str] = Field(
        default_factory=list,
        description="Step-by-step happy-path workflow (2-5 bullet actions).",
    )
    ac: list[str] = Field(default_factory=list, description="Acceptance criteria lines")
    tags: list[str] = Field(default_factory=list)


class StoriesBundle(BaseModel):
    """Pydantic wrapper: AF business analyst must return {\"stories\": [...]}"""

    stories: list[StorySchema]


class BusinessAnalystAFAgent(BaseAFAgent):
    name = "business_analyst"

    def build_messages(
        self,
        *,
        brief: dict[str, Any],
        context_pack: dict[str, Any] | None,
        domain_pack: dict[str, Any] | None,
    ) -> list[dict[str, str]]:
        _ = domain_pack
        return [
            {
                "role": "system",
                "content": "You are a Business Analyst. Produce user stories as strict JSON list.",
            },
            {
                "role": "user",
                "content": (
                    f"Title: {brief.get('title')}\n"
                    f"Scope: {brief.get('scope')}\n"
                    f"Domain: {(context_pack or {}).get('domain')}\n"
                    f"Journeys: {(context_pack or {}).get('core_journeys')}\n"
                    "Return: a JSON array of stories with deterministic ids."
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
        """Mock-mode only: deterministic stories list via generate_stories."""
        _ = messages, model_config
        payload = context_items[0] if context_items else {}
        context_pack = payload.get("context_pack")
        agent_kit = payload.get("agent_kit")
        rag_hits = list(payload.get("rag_hits") or [])
        rag_hit_ids = [str(h.get("id")) for h in rag_hits if h.get("id")]
        out = generate_stories(
            context_pack=context_pack,
            agent_kit=agent_kit,
            rag_hit_ids=rag_hit_ids,
        )
        # Return JSON list directly (maf/runner.py checks isinstance(af_out.output, list)).
        return json.dumps(out, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


async def run_business_analyst_agent_af(
    *,
    db: Any,
    session_id: str,
    run_id: str,
    node_id: str,
    brief: dict[str, Any] | None,
    context_pack: dict[str, Any] | None,
    domain_pack: dict[str, Any] | None,
    agent_kit: dict[str, Any] | None,
    rag_hits: list[dict[str, Any]] | None,
    rag_manifest_hash: str | None,
) -> AgentResult:
    brief_d = dict(brief or {})

    if af_mock_mode():
        # Unit-test / mock path: uses _forced_response_text via BaseAFAgent.
        agent = BusinessAnalystAFAgent(runtime_module=af_runtime)
        messages = agent.build_messages(
            brief=brief_d, context_pack=context_pack, domain_pack=domain_pack
        )
        context_items = [
            {
                "brief": brief_d,
                "context_pack": context_pack,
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
            tools=[],
            middleware=[],
            model_config=model_config,
        )

    # ── Phase E path: run_with_schema ────────────────────────────────────────────
    _schema_json = json.dumps(StoriesBundle.model_json_schema(), ensure_ascii=False)
    instructions = (
        "You are the Business Analyst.\n"
        "Return ONLY valid JSON matching this exact JSON Schema. "
        "No prose, no markdown, no code fences.\n"
        f"Schema: {_schema_json}"
    )
    messages = [
        {"role": "system", "content": instructions},
        {"role": "user", "content": f"brief={stable_json(brief_d)}"},
        {"role": "user", "content": f"context_pack={stable_json(context_pack or {})}"},
        {"role": "user", "content": f"domain_pack={stable_json(domain_pack or {})}"},
        {"role": "user", "content": f"rag_hits={stable_json(rag_hits or [])}"},
    ]

    result = await run_with_schema(
        agent_name="business_analyst",
        system_instructions=instructions,
        messages=messages,
        context_items=[],
        tools=[],
        allowlist=set(),
        output_model=StoriesBundle,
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
                "agent": "business_analyst",
                "parse_errors": result.parse_errors,
            },
            node_id=node_id,
        )

    # maf/runner.py checks isinstance(af_out.output, list) for shadow compare.
    stories_list: list[dict[str, Any]] = (
        [s.model_dump() for s in result.value.stories] if result.value is not None else []
    )
    return AgentResult(output=stories_list, usage=result.usage, raw=result.raw_text)
