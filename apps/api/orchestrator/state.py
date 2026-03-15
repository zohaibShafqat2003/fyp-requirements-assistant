# -*- coding: utf-8 -*-
from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field, ConfigDict

# Import Story from the schemas module
from schemas import Story

# Import L4 models for quality and gap reporting
from validate.models import QualityReport, GapReport


class RunConfig(BaseModel):
    """
    Configuration for a single L3 pipeline run.

    Mirrors the model provider fields in API.md but with sensible defaults.
    """
    model_config = ConfigDict(protected_namespaces=())

    provider: str = Field(default="gemini")
    model_id: str = Field(default="gemini-2.5-flash")
    temperature: float = Field(default=0.0, ge=0.0, le=0.2)
    seed: int = Field(default=42)


class ContextPack(BaseModel):
    """
    Output from SystemAnalystAgent.

    High-level understanding of the system: goals, personas, journeys, risks, assumptions.
    """

    domain: str
    main_goals: List[str] = Field(default_factory=list)
    key_personas: List[str] = Field(default_factory=list)
    core_journeys: List[str] = Field(default_factory=list)
    risks: List[str] = Field(default_factory=list)
    assumptions: List[str] = Field(default_factory=list)
    version: int = 1


class StorySet(BaseModel):
    """
    Container for a list of Story objects produced by BusinessAnalystAgent.
    """

    stories: List[Story] = Field(default_factory=list)
    version: int = 1


class SrsBundleLite(BaseModel):
    """
    Minimal bundle returned by the initial L3 runner.

    This is not the full L5 SRS bundle—just enough for demo and testing.
    Extended with L4 quality and gap reports.
    """

    domain: str
    summary: str
    stats: dict
    stories: List[Story]
    version: int = 1

    # NEW: L4 outputs (Phase 4)
    quality_report: Optional[QualityReport] = None
    gap_report: Optional[GapReport] = None
