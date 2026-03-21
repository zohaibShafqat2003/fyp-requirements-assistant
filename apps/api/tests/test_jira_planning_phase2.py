from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

# Add apps/api to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from integrations.jira.jira_contracts import JiraPullRequestOptions
from integrations.jira.jira_planning import build_planning_preview


def _story(story_id: str, title: str, objective: str, persona: str, journey: str, story_text: str = "As a user"):
    return SimpleNamespace(
        story_id=story_id,
        title=title,
        objective=objective,
        persona=persona,
        journey=journey,
        story=story_text,
        ac=["AC"],
    )


def test_planning_preview_is_deterministic_for_same_input():
    stories = [
        _story("story-003", "Auth setup", "Secure access", "Nurse", "Admission", "must setup auth"),
        _story("story-001", "Patient intake", "Fast intake", "Nurse", "Admission"),
        _story("story-002", "Lab review", "Result triage", "Doctor", "Diagnosis", "critical review"),
        _story("story-004", "Audit trail", "Traceability", "Admin", "Compliance", "foundation logging"),
    ]

    options = JiraPullRequestOptions(
        auto_group_epics=True,
        auto_plan_sprints=True,
        epic_count_target=2,
        sprint_count_target=2,
        epic_name_prefix="HE",
        sprint_name_prefix="Pilot",
    )

    a = build_planning_preview(stories=stories, options=options)
    b = build_planning_preview(stories=stories, options=options)

    assert [e.story_ids for e in a.proposed_epics] == [e.story_ids for e in b.proposed_epics]
    assert [s.story_ids for s in a.proposed_sprints] == [s.story_ids for s in b.proposed_sprints]
    assert [(x.story_id, x.epic_id, x.sprint_id) for x in a.assignment_preview] == [
        (x.story_id, x.epic_id, x.sprint_id) for x in b.assignment_preview
    ]


def test_planning_sprint_capacity_and_assignment_coverage():
    stories = [
        _story(f"story-{idx:03d}", f"Story {idx}", "Objective", "Persona", "Journey")
        for idx in range(1, 8)
    ]
    options = JiraPullRequestOptions(
        auto_plan_sprints=True,
        sprint_count_target=3,
    )

    preview = build_planning_preview(stories=stories, options=options)

    assigned_ids = {a.story_id for a in preview.assignment_preview}
    expected_ids = {s.story_id for s in stories}
    assert assigned_ids == expected_ids

    max_capacity = max(s.capacity for s in preview.proposed_sprints)
    min_capacity = min(s.capacity for s in preview.proposed_sprints)
    assert max_capacity - min_capacity <= 1


def test_planning_warns_when_sprint_enabled_without_board_id():
    stories = [
        _story("story-001", "Story 1", "Objective", "Persona", "Journey"),
        _story("story-002", "Story 2", "Objective", "Persona", "Journey"),
    ]
    options = JiraPullRequestOptions(
        enable_sprint_creation=True,
        board_id=None,
        auto_plan_sprints=True,
        sprint_count_target=2,
    )

    preview = build_planning_preview(stories=stories, options=options)

    assert any("board_id" in warning for warning in preview.warnings)
