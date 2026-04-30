# -*- coding: utf-8 -*-
from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, Field

from orchestrator.trace import emit_trace

from maf.agents.validator import validate_outputs

from .base import AgentResult, BaseAFAgent, af_mock_mode, run_with_schema, stable_json


class ValidatorAdviceOut(BaseModel):
    """AF validator output contract: advisory only."""

    repair_advice: dict[str, Any] = Field(default_factory=dict)


class ValidatorAFAgent(BaseAFAgent):
    """Back-compat shim for callers importing ValidatorAFAgent."""

    name = "validator"


_FORBIDDEN_ADVICE_KEYS = {
    "global_summary",
    "story_scores",
    "coverage",
    "dedupe",
    "status",
    "thresholds_met",
    "decision",
    "severity",
}


def _coerce_repair_advice_shape(value: Any) -> dict[str, Any]:
    """Coerce common AF drift shapes into a repair_advice object."""
    if isinstance(value, dict):
        return value

    if isinstance(value, list):
        # AF sometimes emits a top-level list of fix items. Convert deterministically.
        story_items: list[dict[str, Any]] = []
        gap_items: list[dict[str, Any]] = []
        for item in value:
            if not isinstance(item, dict):
                continue
            if item.get("story_id"):
                story_items.append(item)
                continue
            if item.get("gap_type") or item.get("gap_id") or item.get("recommended_action"):
                gap_items.append(item)
                continue
            # Action-shaped items usually belong to gap plan guidance.
            if item.get("action") or item.get("op"):
                gap_items.append(item)
        out: dict[str, Any] = {}
        if story_items:
            out["story_fix_plan"] = story_items
        if gap_items:
            out["gap_fix_plan"] = gap_items
        if not out:
            out["gap_fix_plan"] = [x for x in value if isinstance(x, dict)]
        return out

    return {}


def _coerce_repair_advice_from_raw_text(raw_text: str | None) -> dict[str, Any]:
    if not str(raw_text or "").strip():
        return {}
    try:
        payload = json.loads(str(raw_text))
    except Exception:
        return {}
    if isinstance(payload, dict):
        return _coerce_repair_advice_shape(payload.get("repair_advice"))
    return _coerce_repair_advice_shape(payload)


def _sanitize_repair_advice(value: Any) -> dict[str, Any]:
    """Drop forbidden override-like keys from AF advice payload."""

    def _clean(obj: Any) -> Any:
        if isinstance(obj, dict):
            out: dict[str, Any] = {}
            for k, v in obj.items():
                if str(k) in _FORBIDDEN_ADVICE_KEYS:
                    continue
                out[str(k)] = _clean(v)
            return out
        if isinstance(obj, list):
            return [_clean(x) for x in obj]
        return obj

    cleaned = _clean(_coerce_repair_advice_shape(value))
    return cleaned if isinstance(cleaned, dict) else {}


def _merge_repair_advice(
    *,
    deterministic_advice: dict[str, Any],
    llm_advice: dict[str, Any],
) -> dict[str, Any]:
    base = dict(deterministic_advice or {})
    if not llm_advice:
        return base

    merged = dict(base)
    det_story = list(base.get("story_fix_plan") or [])
    det_gap = list(base.get("gap_fix_plan") or [])
    merged["story_fix_plan"] = det_story
    merged["gap_fix_plan"] = det_gap

    existing_priority = list(base.get("priority_fixes") or [])
    llm_priority = [str(x) for x in list(llm_advice.get("priority_fixes") or []) if str(x).strip()]
    merged["priority_fixes"] = existing_priority + [x for x in llm_priority if x not in existing_priority]

    if str(llm_advice.get("summary") or "").strip():
        merged["advisor_summary"] = str(llm_advice.get("summary"))
    if not str(merged.get("summary") or "").strip():
        merged["summary"] = str(base.get("summary") or "")
    return merged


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

    # Deterministic baseline is always authoritative.
    quality_report, gap_report = validate_outputs(
        stories=stories_d,
        domain=domain,
        ontology_ref=ontology_ref,
    )
    quality_report = dict(quality_report or {})
    deterministic_advice = dict(quality_report.get("repair_advice") or {})

    # Mock path: keep deterministic report ownership and deterministic advice.
    if af_mock_mode():
        quality_report["repair_advice"] = deterministic_advice
        _vg = dict(quality_report.get("validator_governance") or {})
        _vg["af_advice_used"] = False
        quality_report["validator_governance"] = _vg
        return AgentResult(
            output={"quality_report": quality_report, "gap_report": gap_report},
            usage={},
            raw=None,
        )

    instructions = (
        "You are a Validation Advisor.\n"
        "You are NOT allowed to change scores, statuses, thresholds, gap severity, routing, or coverage counts.\n"
        "Use the official deterministic quality_report and gap_report as read-only truth.\n"
        "Return JSON with a single key: repair_advice.\n"
        "repair_advice should suggest actionable fixes only."
    )
    messages = [
        {"role": "system", "content": instructions},
        {"role": "user", "content": f"brief={stable_json(brief_d)}"},
        {"role": "user", "content": f"official_quality_report={stable_json(quality_report)}"},
        {"role": "user", "content": f"official_gap_report={stable_json(gap_report or {})}"},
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
        output_model=ValidatorAdviceOut,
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

    advice_raw = (result.value.repair_advice if result.value is not None else {})
    if not advice_raw and result.value is None and result.parse_errors:
        advice_raw = _coerce_repair_advice_from_raw_text(getattr(result, "raw_text", None))
    llm_advice = _sanitize_repair_advice(advice_raw)
    merged = _merge_repair_advice(
        deterministic_advice=deterministic_advice,
        llm_advice=llm_advice,
    )
    quality_report["repair_advice"] = merged
    _vg = dict(quality_report.get("validator_governance") or {})
    _vg["af_advice_used"] = bool(llm_advice)
    _vg["repair_advice_source"] = "deterministic_plus_af_advisor" if llm_advice else "deterministic"
    quality_report["validator_governance"] = _vg

    return AgentResult(
        output={"quality_report": quality_report, "gap_report": gap_report},
        usage=result.usage,
        raw=result.raw_text,
    )
