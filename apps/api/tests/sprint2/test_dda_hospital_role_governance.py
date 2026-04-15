from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from dda.factory import prepare_agentkit
from dda.models import BriefInput


BENCHMARK = Path(__file__).resolve().parents[1] / "benchmarks" / "hospital_management_benchmark_edition.json"


def test_hospital_benchmark_roles_are_preserved_as_agent_roles():
    payload = json.loads(BENCHMARK.read_text(encoding="utf-8"))
    rb = payload["rich_brief"]

    brief = BriefInput(
        title=rb["title"],
        scope=rb["primary_objective"],
        constraints=rb["constraints"],
        domain_hint=rb["domain"],
        roles=rb["roles"],
    )

    kit = prepare_agentkit(brief, brief_roles=rb["roles"])
    role_set = {a.role for a in kit.agents}

    for expected in rb["roles"]:
        assert expected in role_set

    assert "Clerk" not in role_set
    assert "Staff" not in role_set
