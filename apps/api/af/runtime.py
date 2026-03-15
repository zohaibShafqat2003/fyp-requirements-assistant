from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable
import json
import logging
import os
import time

logger = logging.getLogger(__name__)


@dataclass
class AfRunResult:
    text: str
    output: Any
    raw: Any
    usage: dict[str, Any]
    latency_ms: float


class _StubAgent:
    def __init__(self, name: str, system_prompt: str | None = None):
        self.name = name
        self.system_prompt = system_prompt or ""


def _env(name: str) -> str | None:
    v = os.getenv(name)
    v = v.strip() if isinstance(v, str) else None
    return v or None


def _resolve_provider_and_model(model_config: dict[str, Any] | None) -> tuple[str | None, str | None]:
    cfg = model_config or {}
    provider = (cfg.get("provider") or _env("AF_MODEL_PROVIDER") or None)
    model_id = (cfg.get("model_id") or _env("AF_MODEL_ID") or None)
    provider_s = str(provider).strip().lower() if provider is not None else None
    model_id_s = str(model_id).strip() if model_id is not None else None
    return provider_s or None, model_id_s or None


def _try_build_client(provider: str | None, model_id: str | None, max_output_tokens: int | None = None):
    if provider is None:
        return None

    if provider == "gemini":
        from af.gemini import GeminiChatClient

        return GeminiChatClient(model_id=model_id, max_output_tokens=max_output_tokens)

    if provider == "openai":
        from agent_framework.openai import OpenAIChatClient

        return OpenAIChatClient(model_id=model_id)

    return None


def _fixed_response_client(*, text: str):
    from agent_framework import ChatResponse
    from agent_framework._types import ChatMessage, ChatResponseUpdate
    from agent_framework._clients import BaseChatClient

    class _FixedClient(BaseChatClient):
        async def _inner_get_response(self, *, messages, options: dict[str, Any], **kwargs):
            _ = messages, options, kwargs
            return ChatResponse(
                messages=[ChatMessage(role="assistant", text=text)],
                model_id="fixed",
                additional_properties={"mode": "fixed"},
                raw_representation={"mode": "fixed"},
            )

        async def _inner_get_streaming_response(self, *, messages, options: dict[str, Any], **kwargs):
            _ = messages, options, kwargs
            yield ChatResponseUpdate(model_id="fixed", text=text, additional_properties={})

    return _FixedClient()


def get_agent(
    name: str,
    tools: list[Any] | None = None,
    middleware: list[Any] | None = None,
    model_config: dict[str, Any] | None = None,
    instructions: str | None = None,
    forced_response_text: str | None = None,
):
    """Return an AF agent instance.

    Phase A rule: no business logic here, only adaptation.
    """
    tools = list(tools or [])
    middleware = list(middleware or [])
    model_config = dict(model_config or {})

    # Phase C safe default: deterministic fixed response (used by pilot agent).
    if forced_response_text is not None:
        try:
            from agent_framework import ChatAgent

            client = _fixed_response_client(text=str(forced_response_text))
            return ChatAgent(
                chat_client=client,
                instructions=instructions,
                name=name,
                tools=tools,
            )
        except Exception as exc:
            logger.error("AF runtime: failed to build fixed-response agent: %s", exc)
            return _StubAgent(name=name, system_prompt="Reply with 'agent ok'.")

    provider, model_id = _resolve_provider_and_model(model_config)
    _max_out_tok = model_config.get("max_output_tokens") if model_config else None
    client = None
    _build_error: Exception | None = None
    try:
        client = _try_build_client(provider, model_id, max_output_tokens=_max_out_tok)
    except Exception as exc:
        _build_error = exc
        client = None

    if client is None:
        mock_mode = os.getenv("AF_MOCK_MODE", "0") == "1"
        if not mock_mode:
            detail = str(_build_error) if _build_error else f"provider={provider!r}, model_id={model_id!r} resolved to None client"
            logger.error("AF runtime: failed to build LLM client: %s", detail)
            raise RuntimeError(
                f"AF runtime could not build LLM client (provider={provider!r}, model_id={model_id!r}). "
                f"Check AF_MODEL_PROVIDER / AF_MODEL_ID env vars and the provider SDK. Error: {detail}"
            )
        return _StubAgent(name=name, system_prompt="Reply with 'agent ok'.")

    from agent_framework import ChatAgent

    return ChatAgent(
        chat_client=client,
        instructions=instructions,
        name=name,
        tools=tools,
        middleware=middleware,
    )


def _cap_message_history(
    msgs: list[dict[str, Any]],
    *,
    max_messages: int,
    keep_tail: int,
) -> list[dict[str, Any]]:
    """Hard cap message history while preserving pinned messages.

    Pinned (always kept):
      - All system messages  (system instructions + schema/JSON-only contract)
      - Last user message    (latest brief)
      - Last assistant message (last agent output)
      - Last `keep_tail` messages (recent context window)

    Remaining slots are filled from the most-recent non-pinned messages.
    Deterministic: order is always preserved; selection is stable.

    Controlled by env vars:
      AF_MAX_HISTORY_MESSAGES  (default 18)
      AF_HISTORY_KEEP_TAIL     (default 8)
    """
    if max_messages <= 0:
        return msgs  # disabled
    if len(msgs) <= max_messages:
        return msgs

    def _role(m: dict[str, Any]) -> str:
        return str((m or {}).get("role") or "user").strip().lower()

    pinned_idxs: set[int] = set()

    # 1) Keep all system messages
    for i, m in enumerate(msgs):
        if _role(m) == "system":
            pinned_idxs.add(i)

    # 2) Keep last user message
    for i in range(len(msgs) - 1, -1, -1):
        if _role(msgs[i]) == "user":
            pinned_idxs.add(i)
            break

    # 3) Keep last assistant message
    for i in range(len(msgs) - 1, -1, -1):
        if _role(msgs[i]) == "assistant":
            pinned_idxs.add(i)
            break

    # 4) Add tail messages (recent context)
    tail_start = max(0, len(msgs) - max(keep_tail, 0))
    for i in range(tail_start, len(msgs)):
        pinned_idxs.add(i)

    pinned_sorted = sorted(pinned_idxs)

    # If pinned already exceeds max_messages, shrink deterministically
    if len(pinned_sorted) > max_messages:
        sys_idxs = [i for i in pinned_sorted if _role(msgs[i]) == "system"]
        rest = [i for i in pinned_sorted if i not in sys_idxs]
        remaining = max_messages - len(sys_idxs)
        if remaining <= 0:
            chosen = sys_idxs[:max_messages]
        else:
            chosen = sys_idxs + rest[-remaining:]
        return [msgs[i] for i in sorted(set(chosen))]

    # Fill remaining slots with most-recent non-pinned messages
    chosen = set(pinned_sorted)
    remaining_slots = max_messages - len(chosen)
    for i in range(len(msgs) - 1, -1, -1):
        if remaining_slots <= 0:
            break
        if i not in chosen:
            chosen.add(i)
            remaining_slots -= 1

    return [msgs[i] for i in sorted(chosen)]


async def run_agent(
    agent: Any,
    messages: Iterable[dict[str, Any]] | None = None,
    context_items: list[Any] | None = None,
    session_id: str | None = None,
    run_id: str | None = None,
) -> AfRunResult:
    """Run a single agent turn and normalize the result.

    Returns a standardized object with text/raw/usage/latency_ms.
    """
    _ = context_items
    start = time.perf_counter()

    # Normalize messages for agent-framework.
    msgs_in = list(messages or [])

    # Hard cap: prevent unbounded history growing with repeated runs.
    # Pins: all system msgs + last user + last assistant + tail.
    # Controlled by AF_MAX_HISTORY_MESSAGES / AF_HISTORY_KEEP_TAIL env vars.
    _orig_len = len(msgs_in)
    max_hist = int(os.getenv("AF_MAX_HISTORY_MESSAGES", "18"))
    keep_tail = int(os.getenv("AF_HISTORY_KEEP_TAIL", "8"))
    msgs_in = _cap_message_history(msgs_in, max_messages=max_hist, keep_tail=keep_tail)
    if _orig_len != len(msgs_in):
        logger.info(
            "AF history capped: before=%s after=%s max=%s keep_tail=%s",
            _orig_len, len(msgs_in), max_hist, keep_tail,
        )
    msgs = []
    try:
        from agent_framework._types import ChatMessage

        for m in msgs_in:
            role = str((m or {}).get("role") or "user")
            content = (m or {}).get("content")
            msgs.append(ChatMessage(role=role, text=(str(content) if content is not None else "")))
    except Exception:
        msgs = msgs_in  # best-effort fallback

    # Session support is optional in Phase C (AF_SESSION_ENABLED starts at 0).
    session = None
    _ = context_items, session_id, run_id

    if hasattr(agent, "run"):
        out = await agent.run(msgs)
        # agent_framework AgentResponse provides .text and .value.
        text = getattr(out, "text", None)
        value = getattr(out, "value", None)
        output = value if value is not None else text
        raw = out
    else:
        text = "agent ok"
        output = text
        raw = {
            "agent": getattr(agent, "name", None),
            "messages": msgs_in,
            "mode": "stub",
        }

    latency_ms = (time.perf_counter() - start) * 1000.0
    usage = extract_usage(raw)
    return AfRunResult(text=str(text or ""), output=output, raw=raw, usage=usage, latency_ms=latency_ms)


def extract_usage(result: Any) -> dict[str, Any]:
    """Extract tokens/latency fields if present.

    Phase A: best-effort; returns {} if unknown.
    """
    if result is None:
        return {}

    # Our normalized result already has latency_ms.
    if isinstance(result, AfRunResult):
        out: dict[str, Any] = {}
        if result.latency_ms is not None:
            out["latency_ms"] = float(result.latency_ms)
        return out

    # Best-effort extraction.
    usage = getattr(result, "usage", None)
    if isinstance(usage, dict):
        return usage

    # Some responses expose raw payload via to_dict().
    to_dict = getattr(result, "to_dict", None)
    if callable(to_dict):
        try:
            d = to_dict()
            if isinstance(d, dict) and isinstance(d.get("usage"), dict):
                return dict(d.get("usage") or {})
        except Exception:
            return {}

    return {}
