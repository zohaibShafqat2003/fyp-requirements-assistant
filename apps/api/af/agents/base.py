# -*- coding: utf-8 -*-
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
import logging
import os
from time import perf_counter
from typing import Any, Sequence, Type

from pydantic import BaseModel, ValidationError

from orchestrator.trace import emit_trace

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Phase E - environment helpers
# ---------------------------------------------------------------------------

def af_mock_mode() -> bool:
    """Return True when AF_MOCK_MODE=1 (unit-test / forced-response path).

    When True, BaseAFAgent subclasses may use _forced_response_text() to return
    deterministic output without a real LLM provider.
    In shadow/active mode this MUST be False so real AF output is produced.
    """
    return os.getenv("AF_MOCK_MODE", "0") == "1"


def replay_mode() -> bool:
    """Return True when REPLAY_MODE=1.

    Blocks live AF agent calls so that tests can replay from saved traces.
    """
    return os.getenv("REPLAY_MODE", "0") == "1"


def stable_json(obj: Any) -> str:
    """Deterministic JSON serialization - safe for AF message construction."""
    if hasattr(obj, "model_dump"):
        obj = obj.model_dump()
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _sha256_json(obj: Any) -> str:
    raw = json.dumps(
        obj,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        default=str,
    ).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _tool_name(tool: Any) -> str:
    name = getattr(tool, "__name__", None)
    if name:
        return str(name)
    return str(getattr(tool, "name", None) or str(tool))


def _summarize_output(output: Any) -> dict[str, Any]:
    if isinstance(output, dict):
        keys = sorted([str(k) for k in output.keys()])
        return {"type": "dict", "keys": keys[:40], "key_count": len(keys)}
    if isinstance(output, list):
        return {"type": "list", "len": len(output)}
    if isinstance(output, str):
        return {"type": "str", "chars": len(output)}
    return {"type": type(output).__name__}


@dataclass(frozen=True)
class AgentResult:
    output: Any
    usage: dict[str, Any]
    raw: Any


# ---------------------------------------------------------------------------
# Phase E - run_with_schema (single source of truth, lives here)
# ---------------------------------------------------------------------------

def _extract_json_text(raw: str) -> str:
    """Extract the first valid JSON object or array from a raw LLM response.

    Handles:
    - Markdown code fences (```json ... ``` or ``` ... ```)
    - Trailing garbage / extra closing brackets after the valid JSON token
    - Leading prose before the first { or [
    - Internally broken JSON (missing commas, colons, unclosed brackets) via
      json-repair fallback

    Strategy:
      1. Clean markdown fences, find first { or [
      2. Try json.JSONDecoder.raw_decode() - handles trailing garbage.
      3. On failure, try json_repair.repair_json() - fixes missing commas,
         colons, unclosed strings/brackets that LLMs produce in long outputs.
      4. Final fallback: return cleaned text and let Pydantic report the error.
    """
    # 1. Strip markdown code fences line-by-line
    cleaned_lines = [
        ln for ln in raw.strip().splitlines()
        if not ln.strip().startswith("```")
    ]
    cleaned = "\n".join(cleaned_lines).strip()

    # 2. Find first JSON start character
    start = -1
    for i, ch in enumerate(cleaned):
        if ch in ("{", "["):
            start = i
            break
    if start == -1:
        # No JSON structure found - return as-is and let Pydantic report the error
        return cleaned

    candidate = cleaned[start:]

    # 3. Try raw_decode first (fast, handles trailing chars)
    decoder = json.JSONDecoder()
    try:
        obj, _ = decoder.raw_decode(cleaned, start)
        # Re-serialise to guarantee clean JSON string (no trailing garbage)
        return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    except json.JSONDecodeError:
        pass

    # 4. Fallback: use json-repair to fix internally broken JSON
    try:
        from json_repair import repair_json  # type: ignore[import-untyped]
        repaired = repair_json(candidate, return_objects=False)
        if isinstance(repaired, str) and repaired.strip():
            # Re-parse and re-serialise via json.dumps to produce clean canonical
            # JSON - Pydantic's Rust-based model_validate_json is stricter than
            # Python's json.loads and rejects some repaired-but-non-canonical forms.
            repaired_obj = json.loads(repaired)
            clean = json.dumps(repaired_obj, ensure_ascii=False, separators=(",", ":"))
            logger.info(
                "json-repair rescued malformed JSON (input %d chars \u2192 repaired %d chars)",
                len(candidate), len(clean),
            )
            return clean
    except Exception as repair_exc:
        logger.debug("json-repair fallback also failed: %s", repair_exc)

    # 5. Check for obvious truncation (no matching closing bracket)
    open_ch = candidate[0]
    close_ch = "}" if open_ch == "{" else "]"
    if candidate.rstrip()[-1:] != close_ch:
        logger.warning(
            "JSON appears truncated (%d chars, last=%r) - will fail parse",
            len(candidate), candidate[-20:],
        )

    # 6. Final fallback: return as-is, let Pydantic report the error
    return candidate

@dataclass
class AgentRunResult:
    """Normalized result from an AF agent run (schema-validated)."""

    value: Any
    usage: dict[str, Any]
    raw_text: str | None = None
    parse_errors: list[str] = field(default_factory=list)


async def run_with_schema(
    *,
    agent_name: str,
    system_instructions: str,
    messages: Sequence[Any],
    context_items: Sequence[Any],
    tools: Sequence[Any],
    allowlist: set[str],
    output_model: Type[BaseModel],
    max_retries: int = 2,
    strict_allowlist: bool = True,
    fail_on_schema_error: bool = True,
    max_output_tokens: int | None = None,
) -> AgentRunResult:
    """Run an AF agent with schema validation and automatic retry.

    Steps:
    1. Enforce tool allowlist (hard gate when strict_allowlist=True).
    2. Build AF agent via runtime (stub or real provider).
    3. Call run_agent(); parse JSON into output_model.
    4. On parse failure append a repair message and retry up to max_retries.
    5. Raise RuntimeError when all attempts fail and fail_on_schema_error=True.
    """
    if replay_mode():
        raise RuntimeError("REPLAY_MODE=1: AF agent calls are blocked")

    from af.runtime import get_agent, run_agent, extract_usage
    from af.tools.policies import enforce_allowlist

    if strict_allowlist:
        enforce_allowlist(tools, allowlist)

    parse_errors: list[str] = []
    msgs = list(messages)

    af_agent = get_agent(
        name=agent_name,
        tools=list(tools),
        middleware=[],
        model_config={
            "instructions": system_instructions,
            **(({"max_output_tokens": max_output_tokens}) if max_output_tokens is not None else {}),
        },
    )

    last_text: str | None = None
    last_usage: dict[str, Any] = {}

    for attempt in range(max_retries + 1):
        resp = await run_agent(af_agent, messages=msgs, context_items=list(context_items))
        last_usage = extract_usage(resp)
        last_text = getattr(resp, "text", None)

        candidate = getattr(resp, "value", None) or getattr(resp, "output", None)

        try:
            if isinstance(candidate, dict):
                return AgentRunResult(
                    value=output_model.model_validate(candidate),
                    usage=last_usage,
                    raw_text=last_text,
                    parse_errors=parse_errors,
                )

            if isinstance(last_text, str) and last_text.strip():
                inner = _extract_json_text(last_text)
                return AgentRunResult(
                    value=output_model.model_validate_json(inner),
                    usage=last_usage,
                    raw_text=last_text,
                    parse_errors=parse_errors,
                )

        except (ValidationError, Exception) as exc:
            err = f"attempt={attempt}: {type(exc).__name__}: {str(exc)[:300]}"
            parse_errors.append(err)
            logger.warning("AF schema parse failed [%s] %s", agent_name, err)

        if attempt < max_retries:
            _is_truncation = any(
                kw in err for kw in ("EOF", "truncat", "Unterminated", "Expecting", "Invalid JSON")
            )
            if _is_truncation:
                # EOF / truncation - ask for shorter output on retry
                repair_hint = (
                    f"Your previous response was TRUNCATED (parse error: {err[:120]}).\n"
                    "On this retry you MUST produce SHORTER output:\n"
                    "- Max 4 acceptance criteria per story (each ? 12 words).\n"
                    "- Max 3 flow steps per story (each ? 12 words).\n"
                    "- Objective ? 1 short sentence.\n"
                    "- Omit optional fields. Return ONLY valid JSON. No prose."
                )
            else:
                repair_hint = (
                    f"Your previous response could not be parsed as {output_model.__name__}."
                    " Return ONLY valid JSON matching the schema. No prose, no markdown."
                )
            msgs = list(msgs) + [{"role": "system", "content": repair_hint}]

    if fail_on_schema_error:
        raise RuntimeError(
            f"AF schema parse failed after {max_retries + 1} attempts "
            f"[{agent_name}]: {parse_errors}"
        )

    return AgentRunResult(value=None, usage=last_usage, raw_text=last_text, parse_errors=parse_errors)


class BaseAFAgent:
    """Base class for AF agents.

    Important: AF agents run *inside* workflow nodes; the outer workflow remains
    the authority for transitions and determinism.
    """

    name: str

    def __init__(self, runtime_module: Any):
        self.runtime = runtime_module

    def _forced_response_text(
        self,
        *,
        messages: list[dict[str, str]],
        context_items: list[dict[str, Any]],
        model_config: dict[str, Any],
    ) -> str | None:
        """Optionally provide a deterministic fixed JSON response.

        Default: None (use real model provider if configured).
        """

        _ = messages, context_items, model_config
        return None

    async def run(
        self,
        *,
        db: Any,
        session_id: str,
        run_id: str,
        node_id: str,
        messages: list[dict[str, str]],
        context_items: list[dict[str, Any]],
        tools: list[Any] | None = None,
        middleware: list[Any] | None = None,
        model_config: dict[str, Any] | None = None,
    ) -> AgentResult:
        tools = list(tools or [])
        middleware = list(middleware or [])
        model_config = dict(model_config or {})

        tool_names = sorted({_tool_name(t) for t in tools})

        args_obj = {
            "agent": self.name,
            "node_id": node_id,
            "messages": messages,
            "context_items": context_items,
            "tools": tool_names,
            "model_config": model_config,
        }
        args_sha256 = _sha256_json(args_obj)

        await emit_trace(
            db=db,
            session_id=session_id,
            run_id=run_id,
            agent="af",
            type="af.agent_started",
            data={
                "node_id": node_id,
                "agent": self.name,
                "args_sha256": args_sha256,
                "tools_allowed_count": len(tool_names),
                "tools_allowed": tool_names[:20],
            },
            node_id=node_id,
        )

        t0 = perf_counter()
        # Phase E: _forced_response_text is only honoured in AF_MOCK_MODE=1.
        # In shadow/active mode forced text must not be used so real AF output
        # is produced and shadow-compared against native.
        forced = (
            self._forced_response_text(
                messages=messages,
                context_items=context_items,
                model_config=model_config,
            )
            if af_mock_mode()
            else None
        )

        instructions = str(
            model_config.get("instructions")
            or "Return JSON only. Do not include markdown, code fences, comments, or extra text."
        )

        try:
            agent = self.runtime.get_agent(
                name=self.name,
                tools=tools,
                middleware=middleware,
                model_config=model_config,
                instructions=instructions,
                forced_response_text=forced,
            )

            res = await self.runtime.run_agent(
                agent,
                messages=messages,
                context_items=context_items,
                session_id=session_id,
                run_id=run_id,
            )

            latency_ms = int((perf_counter() - t0) * 1000)

            output: Any = getattr(res, "output", None)
            if output is None:
                output = getattr(res, "text", None)

            # Attempt strict JSON parse when output is text.
            if isinstance(output, str):
                try:
                    output = json.loads(output)
                except Exception:
                    pass

            usage = dict(self.runtime.extract_usage(getattr(res, "raw", None) or res) or {})
            usage.setdefault("latency_ms", latency_ms)

            result_sha256 = _sha256_json(output)

            await emit_trace(
                db=db,
                session_id=session_id,
                run_id=run_id,
                agent="af",
                type="af.agent_completed",
                data={
                    "node_id": node_id,
                    "agent": self.name,
                    "args_sha256": args_sha256,
                    "result_sha256": result_sha256,
                    "usage": usage,
                    "output_summary": _summarize_output(output),
                },
                latency_ms=latency_ms,
                node_id=node_id,
            )

            # Phase E: run quality gate middleware (best-effort, non-blocking)
            try:
                from af.config import get_af_settings
                from af.middleware.quality_gate import run_post_call_hooks

                _cfg = get_af_settings()
                if _cfg.AF_MIDDLEWARE_ENABLED:
                    await run_post_call_hooks(
                        db=db,
                        session_id=session_id,
                        run_id=run_id,
                        node_id=node_id,
                        agent_name=self.name,
                        output=output,
                        usage=usage,
                        latency_ms=float(latency_ms),
                        enabled=True,
                    )
            except Exception:
                pass  # middleware failures must never break the run

            return AgentResult(output=output, usage=usage, raw=getattr(res, "raw", res))
        except Exception as e:
            latency_ms = int((perf_counter() - t0) * 1000)
            await emit_trace(
                db=db,
                session_id=session_id,
                run_id=run_id,
                agent="af",
                type="af.agent_failed",
                data={
                    "node_id": node_id,
                    "agent": self.name,
                    "args_sha256": args_sha256,
                    "latency_ms": latency_ms,
                    "error": f"{type(e).__name__}: {e}",
                },
                latency_ms=latency_ms,
                node_id=node_id,
            )
            raise
