# -*- coding: utf-8 -*-
from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass
from typing import Any, Dict, Optional

import os

logger = logging.getLogger(__name__)


@dataclass
class ModelConfig:
    provider: str = "gemini"
    model_id: str = "gemini-2.5-flash"
    temperature: float = 0.0
    seed: int = 42

    @classmethod
    def from_env(cls) -> "ModelConfig":
        """
        Load model config from environment variables.

        GEMINI_MODEL_ID, MODEL_PROVIDER, MODEL_TEMPERATURE, MODEL_SEED
        are optional overrides.
        """
        provider = os.getenv("MODEL_PROVIDER", "gemini")
        model_id = os.getenv("GEMINI_MODEL_ID", "gemini-2.5-flash")
        temperature_str = os.getenv("LLM_TEMPERATURE", "0.0")
        seed_str = os.getenv("ORCHESTRATOR_SEED", "42")

        try:
            temperature = float(temperature_str)
        except ValueError:
            temperature = 0.0

        try:
            seed = int(seed_str)
        except ValueError:
            seed = 42

        # Clamp temperature into deterministic range [0.0, 0.2]
        temperature = max(0.0, min(0.2, temperature))

        return cls(
            provider=provider,
            model_id=model_id,
            temperature=temperature,
            seed=seed,
        )


class ModelClientError(Exception):
    """Raised when the ModelClient fails to get a valid JSON response."""


class BaseLLMBackend:
    """
    Abstract backend interface for different providers.

    Implementations must provide a JSON-only completion method.
    """

    def complete_json(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: Optional[Dict[str, Any]] = None,
        config: Optional[ModelConfig] = None,
    ) -> Dict[str, Any]:
        raise NotImplementedError


class GeminiBackend(BaseLLMBackend):
    """
    Gemini implementation using google-generativeai.

    Adjust this if you are using a different Gemini client.
    """

    def __init__(self, api_key: Optional[str] = None):
        import google.generativeai as genai  # type: ignore

        api_key = api_key or os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is not set in environment.")

        genai.configure(api_key=api_key)
        self._genai = genai

    def complete_json(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: Optional[Dict[str, Any]] = None,
        config: Optional[ModelConfig] = None,
    ) -> Dict[str, Any]:
        cfg = config or ModelConfig.from_env()

        # Build safety / generation config
        generation_config = {
            "temperature": cfg.temperature,
            "top_p": 0.3,
        }

        # System + user prompts concatenated into a single text for simplicity
        full_prompt = f"System:\n{system_prompt}\n\nUser:\n{user_prompt}"

        # NOTE: Many Gemini clients now support JSON mode; if not, we enforce via prompt.
        model = self._genai.GenerativeModel(cfg.model_id, generation_config=generation_config)

        start = time.time()
        response = model.generate_content(full_prompt)
        elapsed = (time.time() - start) * 1000.0

        text = response.text if hasattr(response, "text") else str(response)
        logger.info(
            "Gemini call completed",
            extra={
                "provider": "gemini",
                "model_id": cfg.model_id,
                "latency_ms": elapsed,
                "temperature": cfg.temperature,
            },
        )

        # Try to parse as JSON
        try:
            # If model wraps JSON in backticks or code fences, strip them
            cleaned = text.strip().strip("`")
            # Some models output like ```json {...} ``` → strip leading 'json'
            if cleaned.lower().startswith("json"):
                cleaned = cleaned[4:].lstrip()
            data = json.loads(cleaned)
        except Exception as e:  # noqa: BLE001
            logger.error("Failed to parse Gemini output as JSON", exc_info=e)
            raise ModelClientError("Gemini output was not valid JSON.") from e

        # Optional: validate against provided JSON schema here if you like.
        # For now, we just return the parsed JSON and let Pydantic validate later.
        return data


class ModelClient:
    """
    High-level deterministic model client used by L3 agents.

    - Enforces deterministic settings (temp, seed) via ModelConfig.
    - Hides provider-specific details behind a simple JSON API.
    """

    def __init__(self, config: Optional[ModelConfig] = None, backend: Optional[BaseLLMBackend] = None):
        self.config = config or ModelConfig.from_env()

        if backend is not None:
            self.backend = backend
        else:
            if self.config.provider == "gemini":
                self.backend = GeminiBackend()
            else:
                raise RuntimeError(f"Unsupported provider: {self.config.provider}")

    @classmethod
    def from_env(cls) -> "ModelClient":
        """
        Convenient factory that reads configuration from environment variables.
        """
        cfg = ModelConfig.from_env()
        return cls(config=cfg)

    def complete_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        schema: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Main method used by agents.

        Returns JSON object parsed from model output.
        Raises ModelClientError on failure.
        """
        logger.debug(
            "ModelClient.complete_json called",
            extra={
                "provider": self.config.provider,
                "model_id": self.config.model_id,
                "temperature": self.config.temperature,
                "seed": self.config.seed,
            },
        )

        # NOTE: If you need a seed in the API, include it in prompt or config
        # (depends on provider capabilities). For now we rely on prompt stability.
        return self.backend.complete_json(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            schema=schema,
            config=self.config,
        )
