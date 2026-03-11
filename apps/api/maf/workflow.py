# -*- coding: utf-8 -*-
"""MAF Workflow Graph Definition.

Phase 3 notes semantics remain unchanged.

Phase 4 is additive:
    NodeA -> NodeB -> DDA_Prepare -> RAG_Search

State is strict: maf.state.contracts.RunState.
"""

from __future__ import annotations

from typing import Any, Dict

from maf.state.contracts import RunState


NODE_A = "NodeA"
NODE_B = "NodeB"
DDA_PREPARE = "DDA_Prepare"
RAG_SEARCH = "RAG_Search"
SYSTEM_ANALYZE = "System_Analyze"
BUSINESS_ANALYZE = "Business_Analyze"
UIUX_DESIGN = "UIUX_Design"
LEADDEV_PLAN = "LeadDev_Plan"
VALIDATE = "Validate"
GAP_APPLY = "Gap_Apply"
COMPOSE = "Compose"

# Canonical ordered node list — used for deterministic checkpoint idx mapping.
# Gap_Apply is excluded because its position is variable (loop); it gets idx
# based on actual execution order via _next_checkpoint_idx().
WORKFLOW_NODES: list[str] = [
    NODE_A,
    NODE_B,
    DDA_PREPARE,
    RAG_SEARCH,
    SYSTEM_ANALYZE,
    BUSINESS_ANALYZE,
    UIUX_DESIGN,
    LEADDEV_PLAN,
    VALIDATE,
    GAP_APPLY,
    COMPOSE,
]


def new_state(*, run_id: str, session_id: str, brief: dict[str, Any] | None = None) -> RunState:
    return RunState(run_id=run_id, session_id=session_id, brief=brief, notes=[])


def node_a(state: RunState) -> RunState:
    """Deterministically appends NodeA note."""
    return state.model_copy(update={"notes": [*state.notes, "hello"]})


def node_b(state: RunState) -> RunState:
    """Deterministically appends NodeB note."""
    return state.model_copy(update={"notes": [*state.notes, "hello world"]})


def get_workflow_descriptor() -> dict:
    """Returns workflow graph descriptor for hashing and audit."""
    return {
        "nodes": [
            NODE_A,
            NODE_B,
            DDA_PREPARE,
            RAG_SEARCH,
            SYSTEM_ANALYZE,
            BUSINESS_ANALYZE,
            UIUX_DESIGN,
            LEADDEV_PLAN,
            VALIDATE,
            GAP_APPLY,
            COMPOSE,
        ],
        "edges": [
            {"from": NODE_A, "to": NODE_B},
            {"from": NODE_B, "to": DDA_PREPARE},
            {"from": DDA_PREPARE, "to": RAG_SEARCH},
            {"from": RAG_SEARCH, "to": SYSTEM_ANALYZE},
            {"from": SYSTEM_ANALYZE, "to": BUSINESS_ANALYZE},
            {"from": BUSINESS_ANALYZE, "to": UIUX_DESIGN},
            {"from": UIUX_DESIGN, "to": LEADDEV_PLAN},
            {"from": LEADDEV_PLAN, "to": VALIDATE},
            {"from": VALIDATE, "to": COMPOSE},
            {"from": VALIDATE, "to": GAP_APPLY},
            {"from": GAP_APPLY, "to": VALIDATE},
        ],
        "guards": [
            {
                "from": VALIDATE,
                "to": COMPOSE,
                "when": "quality_pass && gaps_count==0",
                "name": "route_to_compose",
            },
            {
                "from": VALIDATE,
                "to": GAP_APPLY,
                "when": "!pass && iter_no < max_iters && !stagnant && !regression",
                "name": "route_to_gap_apply",
            },
        ],
        "version": 6,
        "note": "phase6_full_workflow_graph_routing",
    }


__all__ = [
    "RunState",
    "WORKFLOW_NODES",
    "NODE_A",
    "NODE_B",
    "DDA_PREPARE",
    "RAG_SEARCH",
    "SYSTEM_ANALYZE",
    "BUSINESS_ANALYZE",
    "UIUX_DESIGN",
    "LEADDEV_PLAN",
    "VALIDATE",
    "GAP_APPLY",
    "COMPOSE",
    "new_state",
    "node_a",
    "node_b",
    "get_workflow_descriptor",
]
