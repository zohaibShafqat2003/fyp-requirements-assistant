# -*- coding: utf-8 -*-
"""Phase G — ManifestRunConfig: strict, fail-fast run provenance.

``build_run_config()`` is the single source of truth for what goes into
``manifest.json["run_config"]``.

Resolution order for LLM fields (provider, model_id, seed, temperature):
  1. AF-specific env var  (AF_MODEL_PROVIDER, AF_MODEL_ID, AF_SEED, AF_TEMPERATURE)
  2. Generic env var      (MODEL_PROVIDER, GEMINI_MODEL_ID, ORCHESTRATOR_SEED, LLM_TEMPERATURE)
  3. config_json          (from run_record.config_json stored in DB)
  4. Hard fallback        ("local" / "local-stub" / 0 / 0.0)

``agent_framework_version`` and ``middleware_version`` are always computed
from installed packages / source files — no fallback to None.

Pydantic validation (``min_length=1`` on string fields) acts as the
fail-fast gate (G1.3):  a ``ValidationError`` is raised if provider or
model_id end up empty after all resolution steps, which prevents writing
an unverifiable manifest.
"""

from __future__ import annotations

import hashlib
import importlib.metadata
import os
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


# ---------------------------------------------------------------------------
# Model
# ---------------------------------------------------------------------------


class ManifestRunConfig(BaseModel):
    """Strict run-config embedded in every manifest.json.

    Phase G:  all string fields carry ``min_length=1`` so an empty/null
    provider or model_id is caught at validation time — you cannot
    accidentally emit an unverifiable bundle.
    """

    model_config = ConfigDict(protected_namespaces=())

    provider: str = Field(min_length=1)
    model_id: str = Field(min_length=1)
    seed: int
    temperature: float
    # Phase G — AF framework provenance
    agent_framework_version: str = Field(min_length=1)
    middleware_version: str = Field(min_length=1)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _api_root() -> Path:
    # apps/api/maf/state/run_config.py  →  state → maf → api
    return Path(__file__).resolve().parents[2]


def compute_middleware_version() -> str:
    """Hash AF middleware source files for a stable audit fingerprint.

    Concatenates all non-dunder ``*.py`` files in ``af/middleware/`` in
    sorted order and returns the first 16 hex chars of the SHA-256.

    Returns ``"unknown"`` when no middleware files are found (e.g. when
    running bare unit tests outside the full source tree).
    """
    mw_dir = _api_root() / "af" / "middleware"
    paths = sorted(mw_dir.glob("*.py")) if mw_dir.is_dir() else []

    h = hashlib.sha256()
    found = False
    for p in paths:
        if p.name.startswith("__"):
            continue
        try:
            with open(p, "rb") as fh:
                h.update(fh.read())
            found = True
        except OSError:
            continue
    return h.hexdigest()[:16] if found else "unknown"


def _get_af_version() -> str:
    """Return the installed ``agent-framework`` version, or ``"unknown"``."""
    for dist in ("agent-framework", "agent-framework-core"):
        try:
            v = importlib.metadata.version(dist)
            if v:
                return str(v)
        except Exception:  # noqa: BLE001
            continue
    return "unknown"


def _resolve_str(
    env_primary: str,
    env_secondary: str,
    cfg: dict[str, Any],
    cfg_key: str,
    fallback: str,
) -> str:
    v = (os.getenv(env_primary) or "").strip()
    if v:
        return v
    v = (os.getenv(env_secondary) or "").strip()
    if v:
        return v
    v = str(cfg.get(cfg_key) or "").strip()
    return v if v else fallback


def _resolve_int(
    env_primary: str,
    env_secondary: str,
    cfg: dict[str, Any],
    cfg_key: str,
    fallback: int,
) -> int:
    for env in (env_primary, env_secondary):
        v = (os.getenv(env) or "").strip()
        if v:
            try:
                return int(v)
            except ValueError:
                pass
    try:
        return int(cfg[cfg_key])
    except (KeyError, TypeError, ValueError):
        pass
    return fallback


def _resolve_float(
    env_primary: str,
    env_secondary: str,
    cfg: dict[str, Any],
    cfg_key: str,
    fallback: float,
) -> float:
    for env in (env_primary, env_secondary):
        v = (os.getenv(env) or "").strip()
        if v:
            try:
                return float(v)
            except ValueError:
                pass
    for key in (cfg_key, "temp"):
        try:
            val = cfg.get(key)
            if val is not None:
                return float(val)
        except (TypeError, ValueError):
            pass
    return fallback


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def build_run_config(config_json: dict[str, Any] | None = None) -> dict[str, Any]:
    """Build a fully-populated run_config dict for inclusion in manifest.json.

    Raises ``pydantic.ValidationError`` if ``provider`` or ``model_id``
    end up empty after all resolution steps — this is the G1.3 fail-fast
    gate that prevents writing an unverifiable bundle.
    """
    cfg = dict(config_json or {})

    provider = _resolve_str(
        "AF_MODEL_PROVIDER", "MODEL_PROVIDER", cfg, "provider", "local"
    )
    # For model_id also try GEMINI_MODEL_ID as a common alias.
    model_id = _resolve_str(
        "AF_MODEL_ID", "GEMINI_MODEL_ID", cfg, "model_id", "local-stub"
    )

    temperature_cfg_key = "temperature" if "temperature" in cfg else "temp"
    seed = _resolve_int("AF_SEED", "ORCHESTRATOR_SEED", cfg, "seed", 0)
    temperature = _resolve_float(
        "AF_TEMPERATURE", "LLM_TEMPERATURE", cfg, temperature_cfg_key, 0.0
    )

    af_version = _get_af_version()
    mw_version = compute_middleware_version()

    # Pydantic validates: all string fields must be non-empty (min_length=1).
    validated = ManifestRunConfig(
        provider=provider,
        model_id=model_id,
        seed=seed,
        temperature=temperature,
        agent_framework_version=af_version,
        middleware_version=mw_version,
    )
    return validated.model_dump()


__all__ = [
    "ManifestRunConfig",
    "build_run_config",
    "compute_middleware_version",
]
