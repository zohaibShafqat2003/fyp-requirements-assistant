# -*- coding: utf-8 -*-
"""GeminiChatClient - AF BaseChatClient adapter for Google Gemini.

Wraps google-generativeai so AF agents can call Gemini the same way
they call OpenAI, without changing any agent or runtime code.

Usage (automatic via runtime.py when AF_MODEL_PROVIDER=gemini):
    client = GeminiChatClient(model_id="gemini-2.5-flash")
    agent  = Agent(client=client, ...)
"""

from __future__ import annotations

import asyncio
import logging
import os
import uuid
from collections.abc import Mapping, Sequence
from typing import Any

from agent_framework._clients import BaseChatClient
from agent_framework._types import ChatMessage, ChatResponse, UsageDetails

logger = logging.getLogger(__name__)


__all__ = ["GeminiChatClient"]

# Gemini role mapping: AF uses "assistant", Gemini uses "model"
_ROLE_MAP = {
    "assistant": "model",
    "model": "model",
    "user": "user",
    "system": "user",   # Gemini doesn't have a system role in history;
}                       # system messages are passed as the first user turn.


def _to_gemini_contents(messages: Sequence[ChatMessage]) -> list[dict[str, Any]]:
    """Convert AF Message list to Gemini contents format."""
    contents: list[dict[str, Any]] = []
    system_parts: list[str] = []

    for msg in messages:
        role = str(getattr(msg, "role", "user") or "user").lower()
        # Extract text - AF Message stores content in .text or in .contents[].text
        text: str = ""
        raw_text = getattr(msg, "text", None)
        if raw_text is not None:
            text = str(raw_text)
        else:
            for c in getattr(msg, "contents", []) or []:
                part_text = getattr(c, "text", None) or (c.get("text") if isinstance(c, dict) else None)
                if part_text:
                    text += str(part_text)

        if role == "system":
            # Collect system instructions to prepend to first user message
            system_parts.append(text)
            continue

        gemini_role = _ROLE_MAP.get(role, "user")

        # Prepend any accumulated system instructions to the first user turn
        if system_parts and gemini_role == "user":
            text = "\n\n".join(system_parts) + "\n\n" + text
            system_parts = []

        if text.strip():
            contents.append({"role": gemini_role, "parts": [{"text": text}]})

    # Any remaining system parts with no user turn following - append as user
    if system_parts:
        contents.append({"role": "user", "parts": [{"text": "\n\n".join(system_parts)}]})

    # Gemini requires alternating user/model turns; deduplicate consecutive same-role
    merged: list[dict[str, Any]] = []
    for entry in contents:
        if merged and merged[-1]["role"] == entry["role"]:
            # merge parts
            merged[-1]["parts"].extend(entry["parts"])
        else:
            merged.append(entry)

    # If first message is "model", prepend an empty user ping
    if merged and merged[0]["role"] == "model":
        merged.insert(0, {"role": "user", "parts": [{"text": "..."}]})

    return merged


class GeminiChatClient(BaseChatClient):
    """AF-compatible chat client backed by Google Gemini (generativeai SDK)."""

    OTEL_PROVIDER_NAME = "gemini"

    def __init__(
        self,
        *,
        model_id: str | None = None,
        api_key: str | None = None,
        temperature: float | None = None,
        top_p: float | None = None,
        max_output_tokens: int | None = None,
        seed: int | None = None,
        additional_properties: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(additional_properties=additional_properties)
        self.model_id: str = (
            model_id
            or os.getenv("AF_MODEL_ID")
            or os.getenv("GEMINI_MODEL_ID")
            or "gemini-2.5-flash"
        )
        self._api_key: str | None = (
            api_key
            or os.getenv("GEMINI_API_KEY")
            or os.getenv("GOOGLE_API_KEY")
        )
        self._temperature = temperature
        self._top_p = top_p
        self._max_output_tokens = max_output_tokens
        self._seed = seed

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _build_generation_config(self, options: Mapping[str, Any]):
        """Build a google.genai GenerateContentConfig from defaults + per-call options."""
        from google.genai import types as genai_types

        temp = options.get("temperature", self._temperature)
        top_p = options.get("top_p", self._top_p)
        max_tok = options.get("max_tokens") or options.get("max_output_tokens") or self._max_output_tokens
        seed = options.get("seed", self._seed)

        return genai_types.GenerateContentConfig(
            temperature=float(temp) if temp is not None else None,
            top_p=float(top_p) if top_p is not None else None,
            max_output_tokens=int(max_tok) if max_tok is not None else None,
            seed=int(seed) if seed is not None else None,
            # Force clean JSON output - eliminates markdown code fences
            response_mime_type="application/json",
        )

    def _make_client(self):
        """Return a google.genai async client."""
        import google.genai as genai  # type: ignore
        return genai.Client(api_key=self._api_key)

    # ------------------------------------------------------------------
    # Required abstract methods
    # ------------------------------------------------------------------

    async def _inner_get_streaming_response(  # type: ignore[override]
        self,
        *,
        messages: Sequence[ChatMessage],
        options: dict[str, Any],
        **kwargs: Any,
    ):
        """Streaming not used by this app; delegate to non-streaming and yield result text."""
        from agent_framework._types import ChatResponseUpdate
        response = await self._inner_get_response(messages=messages, options=options, **kwargs)
        text = response.text if response else ""
        yield ChatResponseUpdate(model_id=self.model_id, text=text, additional_properties={})

    async def _inner_get_response(  # type: ignore[override]
        self,
        *,
        messages: Sequence[ChatMessage],
        options: dict[str, Any],
        **kwargs: Any,
    ) -> ChatResponse:
        """Delegate to Gemini (google.genai) and wrap result in AF ChatResponse."""
        generation_config = self._build_generation_config(options)
        contents = _to_gemini_contents(messages)
        client = self._make_client()

        _MAX_RETRY_WAIT = 60.0  # seconds cap
        _MAX_RETRIES = 2

        last_exc: Exception | None = None
        for attempt in range(_MAX_RETRIES + 1):
            try:
                response = await client.aio.models.generate_content(
                    model=self.model_id,
                    contents=contents,
                    config=generation_config,
                )
                break  # success
            except Exception as exc:
                last_exc = exc
                # Extract retry_delay from Google ResourceExhausted errors
                retry_secs: float | None = None
                details = getattr(exc, "details", None) or []
                for detail in details if isinstance(details, (list, tuple)) else []:
                    rd = getattr(detail, "retry_delay", None)
                    if rd is not None:
                        secs_val = getattr(rd, "seconds", None)
                        if secs_val:
                            retry_secs = min(float(secs_val), _MAX_RETRY_WAIT)
                        break
                # Also try parsing from the str representation
                if retry_secs is None:
                    import re
                    m = re.search(r"retry_delay\s*\{\s*seconds:\s*(\d+)", str(exc))
                    if m:
                        retry_secs = min(float(m.group(1)), _MAX_RETRY_WAIT)

                if retry_secs is not None and attempt < _MAX_RETRIES:
                    logger.warning(
                        "Gemini 429 on attempt %d, waiting %.0fs before retry",
                        attempt,
                        retry_secs,
                    )
                    await asyncio.sleep(retry_secs)
                else:
                    raise
        else:
            raise last_exc  # type: ignore[misc]

        # Extract text from response
        try:
            text = response.text
        except Exception:
            text = ""
            for candidate in getattr(response, "candidates", []) or []:
                for part in getattr(getattr(candidate, "content", None), "parts", []) or []:
                    text += getattr(part, "text", "") or ""

        # Build usage if available
        usage_meta = getattr(response, "usage_metadata", None)
        usage: UsageDetails | None = None
        if usage_meta is not None:
            try:
                usage = UsageDetails(
                    input_token_count=getattr(usage_meta, "prompt_token_count", 0) or 0,
                    output_token_count=getattr(usage_meta, "candidates_token_count", 0) or 0,
                )
            except Exception:
                usage = None

        return ChatResponse(
            messages=[ChatMessage(role="assistant", text=text)],
            model_id=self.model_id,
            response_id=str(uuid.uuid4()),
            usage_details=usage,
            additional_properties={"provider": "gemini"},
            raw_representation=response,
        )
