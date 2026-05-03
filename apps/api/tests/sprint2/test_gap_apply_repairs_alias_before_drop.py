from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from maf.runner import _repair_story_personas_to_allowed


def test_gap_apply_repairs_aliases_before_dropping_unresolved_personas():
    stories = [
        {"id": "US-1", "persona": "Admin"},
        {"id": "US-2", "persona": "Clerk"},
        {"id": "US-3", "persona": "Unknown Role"},
    ]

    repaired_stories, repaired_count, dropped_count = _repair_story_personas_to_allowed(
        stories,
        allowed_roles=["Hospital Admin", "Receptionist"],
        domain_id="hospital",
    )

    personas = {s.get("persona") for s in repaired_stories}
    assert "Hospital Admin" in personas
    assert "Receptionist" in personas
    assert repaired_count == 2
    assert dropped_count == 1


def test_gap_apply_keeps_unresolved_persona_when_drop_disabled():
    stories = [{"id": "US-1", "persona": "Unknown Role", "title": "Unknown workflow"}]
    repaired_stories, repaired_count, dropped_count = _repair_story_personas_to_allowed(
        stories,
        allowed_roles=["Hospital Admin", "Receptionist"],
        domain_id="hospital",
        drop_unresolved=False,
    )

    assert repaired_count == 0
    assert dropped_count == 0
    assert len(repaired_stories) == 1
    repair = ((repaired_stories[0].get("links") or {}).get("persona_repair") or {})
    assert bool(repair.get("needed")) is True
