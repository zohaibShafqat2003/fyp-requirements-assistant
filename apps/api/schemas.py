# -*- coding: utf-8 -*-
from pydantic import BaseModel
from typing import Any, Dict, Optional, Literal
from datetime import datetime


class Brief(BaseModel):
    domain_hint: Optional[str] = None
    title: str
    scope: str
    constraints: Optional[list[str]] = None


SessionStatus = Literal["idle", "running", "done", "error"]


class Session(BaseModel):
    session_id: str
    status: SessionStatus
    created_at: datetime


class TraceEvent(BaseModel):
    idx: int
    ts: datetime
    agent: str
    type: Literal["info", "warn", "error"]
    data: Any


class BundleLinks(BaseModel):
    stories_url: str | None = None
    srs_url: str | None = None
    matrix_url: str | None = None
    quality_url: str | None = None
    trace_url: str | None = None
    zip_url: str | None = None


class ErrorObj(BaseModel):
    code: str
    message: str
    details: Dict[str, Any] | None = None


class Story(BaseModel):
    """
    Canonical v1 Story contract from RULES.md.
    """
    id: str
    journey: str
    persona: str
    title: str
    story: str
    objective: str
    flow: list[str]
    ac: list[str]  # ≤ 6 items
    tags: list[str]
    links: Dict[str, Any] = {}
    linked_nfr_ids: list[str] = []


class ErrorEnvelope(BaseModel):
    ok: Literal[False] = False
    error: ErrorObj


class OkEnvelope(BaseModel):
    ok: Literal[True] = True
    data: Any
