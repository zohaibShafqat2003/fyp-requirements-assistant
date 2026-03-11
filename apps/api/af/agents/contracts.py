# -*- coding: utf-8 -*-
"""AF agent input contracts - Phase E.

AFNodeInput is the single, uniform input object passed to every AF agent wrapper.
It carries all information needed to build deterministic messages and trace ids.
"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict


class AFNodeInput(BaseModel):
    """Standard input contract for every AF workflow node."""

    model_config = ConfigDict(extra="allow")

    run_id: str
    session_id: str | None = None
    node_id: str

    brief: dict[str, Any]
    domain_pack: dict[str, Any] | None = None
    context_pack: dict[str, Any] | None = None
    agent_kit: dict[str, Any] | None = None

    stories: list[dict[str, Any]] | None = None
    uiux_pack: dict[str, Any] | None = None
    dev_plan: dict[str, Any] | None = None
    quality_report: dict[str, Any] | None = None
    gap_report: dict[str, Any] | None = None

    rag_hits: list[dict[str, Any]] | None = None
    rag_manifest_hash: str | None = None

    # Tool allowlist for the role (validated by enforce_allowlist)
    allowlist: list[str] = []

    # Optional extra args (e.g. max_patches for gap_agent)
    extra: dict[str, Any] | None = None
