# -*- coding: utf-8 -*-
"""
L1 — Domain-Driven Agent (DDA) Layer

This module provides domain detection and dynamic agent generation.
"""

from .models import BriefInput, DomainPack, AgentConfig, AgentKit
from .detector import detect_domain, detect_domain_from_brief, detect_journey
from .factory import build_agents, prepare_agentkit

__all__ = [
    # Models
    "BriefInput",
    "DomainPack",
    "AgentConfig",
    "AgentKit",
    # Detector
    "detect_domain",
    "detect_domain_from_brief",
    "detect_journey",
    # Factory
    "build_agents",
    "prepare_agentkit",
]

