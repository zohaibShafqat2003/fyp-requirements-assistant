# -*- coding: utf-8 -*-
from __future__ import annotations

from dataclasses import dataclass
import os


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return str(raw).strip().lower() in {"1", "true", "yes", "y", "on"}


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return int(raw.strip())
    except (ValueError, AttributeError):
        return default


@dataclass(frozen=True)
class AfSettings:
    """AF settings - Phase E: full runtime swap."""

    # Core feature flags
    AF_ENABLED: bool = False
    AF_TOOLS_ENABLED: bool = False
    AF_MODEL_PROVIDER: str | None = None
    AF_MODEL_ID: str | None = None
    AF_STRICT_JSON: bool = False

    # Agents mode: native|shadow|active
    AF_AGENTS_MODE: str = "native"
    AF_SESSION_ENABLED: bool = False

    # Phase E additions
    AF_MIDDLEWARE_ENABLED: bool = True
    AF_STRICT_ALLOWLIST: bool = True
    AF_MAX_PARSE_RETRIES: int = 2
    # fail_hard on schema parse failure prevents silent drift
    AF_FAIL_ON_SCHEMA_ERROR: bool = True

    # Phase F - replay / crash-recovery locks
    REPLAY_MODE: bool = False  # REPLAY_MODE=1 blocks all AF agent calls


# Convenience alias used by af/runner.py
AFConfig = AfSettings


def get_af_settings() -> AfSettings:
    mode = (os.getenv("AF_AGENTS_MODE") or "native").strip().lower()
    if mode not in {"native", "shadow", "active"}:
        mode = "native"

    return AfSettings(
        AF_ENABLED=_env_bool("AF_ENABLED", False),
        AF_TOOLS_ENABLED=_env_bool("AF_TOOLS_ENABLED", False),
        AF_MODEL_PROVIDER=(os.getenv("AF_MODEL_PROVIDER") or None),
        AF_MODEL_ID=(os.getenv("AF_MODEL_ID") or None),
        AF_STRICT_JSON=_env_bool("AF_STRICT_JSON", False),
        AF_AGENTS_MODE=mode,
        AF_SESSION_ENABLED=_env_bool("AF_SESSION_ENABLED", False),
        AF_MIDDLEWARE_ENABLED=_env_bool("AF_MIDDLEWARE_ENABLED", True),
        AF_STRICT_ALLOWLIST=_env_bool("AF_STRICT_ALLOWLIST", True),
        AF_MAX_PARSE_RETRIES=_env_int("AF_MAX_PARSE_RETRIES", 2),
        AF_FAIL_ON_SCHEMA_ERROR=_env_bool("AF_FAIL_ON_SCHEMA_ERROR", True),
        REPLAY_MODE=_env_bool("REPLAY_MODE", False),
    )
