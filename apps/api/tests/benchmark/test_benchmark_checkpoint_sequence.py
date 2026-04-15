from __future__ import annotations

from maf.workflow import WORKFLOW_NODES


EXPECTED_NODE_ORDER = [
    "NodeA",
    "NodeB",
    "DDA_Prepare",
    "RAG_Search",
    "System_Analyze",
    "Business_Analyze",
    "UIUX_Design",
    "LeadDev_Plan",
    "Validate",
    "Gap_Apply",
    "Compose",
]


def test_benchmark_checkpoint_sequence_matches_canonical_workflow():
    assert WORKFLOW_NODES == EXPECTED_NODE_ORDER
    assert WORKFLOW_NODES[0] == "NodeA"
    assert WORKFLOW_NODES[-1] == "Compose"
    assert len(set(WORKFLOW_NODES)) == len(WORKFLOW_NODES)
