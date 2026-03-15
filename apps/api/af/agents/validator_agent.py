# -*- coding: utf-8 -*-
from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, Field

from orchestrator.trace import emit_trace

import af.runtime as af_runtime

from maf.agents.validator import validate_outputs

from .base import AgentResult, BaseAFAgent, af_mock_mode, run_with_schema, stable_json


class ValidatorOut(BaseModel):
    """Pydantic wrapper: AF validator returns {quality_report: ..., gap_report: ...}"""

    quality_report: dict[str, Any] = Field(default_factory=dict)
    gap_report: dict[str, Any] = Field(default_factory=dict)


class ValidatorAFAgent(BaseAFAgent):
    name = "validator"

    def build_messages(
        self,
        *,
        brief: dict[str, Any],
        stories: list[dict[str, Any]],
        domain: str | None,
        ontology_ref: str | None,
    ) -> list[dict[str, str]]:
        return [
            {
                "role": "system",
                "content": "You are a Validator Agent. Produce (quality_report, gap_report) as strict JSON.",
            },
            {
                "role": "user",
                "content": (
                    f"Title: {brief.get('title')}\n"
                    f"Domain: {domain}\n"
                    f"Ontology: {ontology_ref}\n"
                    f"Story count: {len(list(stories or []))}\n"
                    "Return a JSON object with keys: quality_report, gap_report."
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
        """Mock-mode only: deterministic quality/gap reports via validate_outputs."""
        _ = messages, model_config
        payload = context_items[0] if context_items else {}
        stories = list(payload.get("stories") or [])
        domain = payload.get("domain")
        ontology_ref = payload.get("ontology_ref")
        quality_report, gap_report = validate_outputs(
            stories=stories,
            domain=domain,
            ontology_ref=ontology_ref,
        )
        out = {"quality_report": quality_report, "gap_report": gap_report}
        return json.dumps(out, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


async def run_validator_agent_af(
    *,
    db: Any,
    session_id: str,
    run_id: str,
    node_id: str,
    brief: dict[str, Any] | None,
    stories: list[dict[str, Any]] | None,
    domain: str | None,
    ontology_ref: str | None,
    rag_hits: list[dict[str, Any]] | None,
    rag_manifest_hash: str | None,
) -> AgentResult:
    brief_d = dict(brief or {})
    stories_d = list(stories or [])

    if af_mock_mode():
        # Unit-test / mock path: uses _forced_response_text via BaseAFAgent.
        agent = ValidatorAFAgent(runtime_module=af_runtime)
        messages = agent.build_messages(
            brief=brief_d,
            stories=stories_d,
            domain=domain,
            ontology_ref=ontology_ref,
        )
        context_items = [
            {
                "brief": brief_d,
                "stories": stories_d,
                "domain": domain,
                "ontology_ref": ontology_ref,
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

    # ?? Phase E path: run_with_schema ????????????????????????????????????????????
    _schema_json = json.dumps(ValidatorOut.model_json_schema(), ensure_ascii=False)
    instructions = (
        "You are the Validator Agent.\n"
        "Return ONLY valid JSON matching this exact JSON Schema. "
        "No prose, no markdown, no code fences.\n\n"
        "## REQUIRED TOP-LEVEL STRUCTURE\n"
        "Your output MUST be a JSON object with exactly TWO keys:\n"
        "```\n"
        "{\n"
        '  "quality_report": { ... },\n'
        '  "gap_report": { ... }\n'
        "}\n"
        "```\n"
        "DO NOT return story IDs, NFR IDs, or any other keys at the top level.\n\n"
        "## quality_report STRUCTURE (required keys inside)\n"
        '  - "global_summary": {"avg_invest": float (0-6 scale, 6=best), '
        '"avg_iso": float (0-5 scale, 5=best), '
        '"status": "pass"|"warn"|"fail", "thresholds_met": bool, '
        '"passed": int, "warned": int, "failed": int}\n'
        '  - "story_scores": list of objects, each with '
        '{"story_id": str, "invest_score": float (0-6 scale), '
        '"iso_score": float (0-5 scale), '
        '"avg_score": float (0-1 scale), "status": "pass"|"warn"|"fail", '
        '"thresholds_met": bool, "issues": list[str]}\n\n'
        "## gap_report STRUCTURE (required keys inside)\n"
        '  - "coverage": {"summary": {"journeys_covered": [str], '
        '"journeys_missing": [str], "roles_covered": [str], '
        '"roles_missing": [str], "nfr_categories_covered": [str], '
        '"nfr_categories_missing": [str]}, "gaps": list of '
        '{"type": "journey"|"role"|"nfr_category"|"duplicate", '
        '"id": str, "message": str, '
        '"severity": "high"|"medium"|"low"}}\n'
        '  - "dedupe": {"merges": list, "clusters": list}\n\n'
        f"Schema: {_schema_json}"
    )
    messages = [
        {"role": "system", "content": instructions},
        {"role": "user", "content": f"brief={stable_json(brief_d)}"},
        {"role": "user", "content": f"stories={stable_json(stories_d)}"},
        {"role": "user", "content": f"domain={domain or 'unknown'}"},
        {"role": "user", "content": f"ontology_ref={ontology_ref or 'none'}"},
    ]

    result = await run_with_schema(
        agent_name="validator",
        system_instructions=instructions,
        messages=messages,
        context_items=[],
        tools=[],
        allowlist=set(),
        output_model=ValidatorOut,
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
                "agent": "validator",
                "parse_errors": result.parse_errors,
            },
            node_id=node_id,
        )

    # maf/runner.py active mode: af_out.output.get("quality_report") / .get("gap_report")
    return AgentResult(
        output=result.value.model_dump() if result.value is not None else {},
        usage=result.usage,
        raw=result.raw_text,
    )
