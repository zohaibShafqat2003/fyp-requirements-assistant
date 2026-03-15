# -*- coding: utf-8 -*-
"""Backward-compat shim - Phase E consolidation.

AgentRunResult and run_with_schema now live in af.agents.base.
Import from there directly; this module re-exports for backward compatibility.
"""
from af.agents.base import AgentRunResult, run_with_schema  # noqa: F401

__all__ = ["AgentRunResult", "run_with_schema"]
