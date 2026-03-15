# -*- coding: utf-8 -*-
"""AF (Microsoft Agentic Framework) adapter boundary - Phase E.

Phase E: full runtime swap.  All workflow nodes can run through AF.
Modes controlled by AF_ENABLED + AF_AGENTS_MODE (native|shadow|active).
"""

from .config import AfSettings, AFConfig, get_af_settings
from .runtime import get_agent, run_agent, extract_usage
from .session import AfSession, get_or_create_af_session

__all__ = [
    "AfSettings",
    "AFConfig",
    "get_af_settings",
    "get_agent",
    "run_agent",
    "extract_usage",
    "AfSession",
    "get_or_create_af_session",
]
