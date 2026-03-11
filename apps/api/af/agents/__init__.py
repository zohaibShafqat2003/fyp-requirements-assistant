# -*- coding: utf-8 -*-
"""AF agents (Phase E - full runtime swap).

Modes:
- native: use existing deterministic MAF agents
- shadow: run AF agent in parallel; compare + log; keep native output
- active: AF agent output becomes canonical

All agent wrappers use BaseAFAgent (class-based) via base.py.
run_with_schema / AgentRunResult also live in base.py (single source of truth).
_base.py is a backward-compat re-export shim only.
"""

from .base import (
    AgentResult,
    AgentRunResult,
    BaseAFAgent,
    af_mock_mode,
    replay_mode,
    run_with_schema,
    stable_json,
)
from .contracts import AFNodeInput
from .business_analyst import BusinessAnalystAFAgent, run_business_analyst_agent_af
from .gap_agent import GapAFAgent, run_gap_agent_af
from .leaddev_agent import LeadDevAFAgent, run_leaddev_agent_af
from .system_analyst import SystemAnalystAFAgent, run_system_analyst_agent_af
from .uiux_agent import UIUXAFAgent, run_uiux_agent_af
from .validator_agent import ValidatorAFAgent, run_validator_agent_af

__all__ = [
	"AgentResult",
	"AgentRunResult",
	"af_mock_mode",
	"replay_mode",
	"run_with_schema",
	"stable_json",
	"AFNodeInput",
	"BaseAFAgent",
	"BusinessAnalystAFAgent",
	"run_business_analyst_agent_af",
	"GapAFAgent",
	"run_gap_agent_af",
	"LeadDevAFAgent",
	"run_leaddev_agent_af",
	"SystemAnalystAFAgent",
	"run_system_analyst_agent_af",
	"UIUXAFAgent",
	"run_uiux_agent_af",
	"ValidatorAFAgent",
	"run_validator_agent_af",
]
