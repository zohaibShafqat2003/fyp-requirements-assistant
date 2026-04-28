"""
Unit tests for L5 Composer story exports.
Validates deterministic sorting and format consistency.
"""

from composer.stories import export_stories_json, export_stories_md
from orchestrator.state import StorySet
from schemas import Story


def test_export_stories_json_deterministic():
    """
    Test that export_stories_json produces identical output for the same input,
    even when stories are provided in different orders.
    """
    s1 = Story(
        id="story-1",
        title="Book appointment",
        persona="Patient",
        journey="appointment booking",
        story="As a Patient, I want to book an appointment...",
        objective="Enable patients to schedule appointments with doctors",
        flow=["Login to portal", "Select doctor", "Choose time slot", "Confirm booking"],
        ac=["Can select doctor", "Receives confirmation"],
        tags=["functional"],
    )
    s2 = Story(
        id="story-2",
        title="View lab report",
        persona="Patient",
        journey="labs",
        story="As a Patient, I want to view my lab reports online...",
        objective="Provide patients access to their lab results",
        flow=["Login to portal", "Navigate to labs", "View report"],
        ac=["Can open report", "Sees status"],
        tags=["functional"],
    )

    # Create two story sets with stories in different order
    story_set_1 = StorySet(stories=[s2, s1])  # intentionally out of order
    story_set_2 = StorySet(stories=[s1, s2])

    json_bytes_1 = export_stories_json(story_set_1)
    json_bytes_2 = export_stories_json(story_set_2)

    # Output should be identical (deterministic sorting)
    assert json_bytes_1 == json_bytes_2

    # Verify it's valid JSON
    import json
    data = json.loads(json_bytes_1)
    assert data["version"] == "v1"
    assert len(data["stories"]) == 2


def test_export_stories_md_deterministic():
    """
    Test that export_stories_md produces identical output for the same input,
    even when stories are provided in different orders.
    """
    s1 = Story(
        id="story-1",
        title="Book appointment",
        persona="Patient",
        journey="appointment booking",
        story="As a Patient, I want to book an appointment...",
        objective="Enable patients to schedule appointments with doctors",
        flow=["Login to portal", "Select doctor", "Choose time slot", "Confirm booking"],
        ac=["Can select doctor", "Receives confirmation"],
        tags=["functional"],
    )
    s2 = Story(
        id="story-2",
        title="View lab report",
        persona="Patient",
        journey="labs",
        story="As a Patient, I want to view my lab reports online...",
        objective="Provide patients access to their lab results",
        flow=["Login to portal", "Navigate to labs", "View report"],
        ac=["Can open report", "Sees status"],
        tags=["functional"],
    )

    # Create two story sets with stories in different order
    story_set_1 = StorySet(stories=[s2, s1])  # intentionally out of order
    story_set_2 = StorySet(stories=[s1, s2])

    md_bytes_1 = export_stories_md(story_set_1)
    md_bytes_2 = export_stories_md(story_set_2)

    # Output should be identical (deterministic sorting)
    assert md_bytes_1 == md_bytes_2

    # Verify structure
    md_text = md_bytes_1.decode("utf-8")
    assert "# User Stories" in md_text
    assert "## Journey:" in md_text
    assert "### Book appointment" in md_text
    assert "### View lab report" in md_text


def test_export_stories_grouped_by_journey():
    """
    Test that stories are grouped by journey in markdown export.
    """
    s1 = Story(
        id="story-1",
        title="Book appointment",
        persona="Patient",
        journey="appointment booking",
        story="Story description...",
        objective="Enable appointment booking",
        flow=["Step 1", "Step 2"],
        ac=["AC 1"],
        tags=[],
    )
    s2 = Story(
        id="story-2",
        title="Cancel appointment",
        persona="Patient",
        journey="appointment booking",
        story="Story description...",
        objective="Enable appointment cancellation",
        flow=["Step 1", "Step 2"],
        ac=["AC 1"],
        tags=[],
    )
    s3 = Story(
        id="story-3",
        title="View lab report",
        persona="Patient",
        journey="labs",
        story="Story description...",
        objective="Provide lab report access",
        flow=["Step 1", "Step 2"],
        ac=["AC 1"],
        tags=[],
    )

    story_set = StorySet(stories=[s3, s1, s2])

    md_bytes = export_stories_md(story_set)
    md_text = md_bytes.decode("utf-8")

    # Verify journeys appear in order
    journey_1_pos = md_text.find("## Journey: appointment booking")
    journey_2_pos = md_text.find("## Journey: labs")

    assert journey_1_pos > 0
    assert journey_2_pos > 0
    assert journey_1_pos < journey_2_pos  # appointment booking comes before labs


def test_export_empty_story_set():
    """
    Test that exports handle empty story sets gracefully.
    """
    story_set = StorySet(stories=[])

    json_bytes = export_stories_json(story_set)
    md_bytes = export_stories_md(story_set)

    # Should not raise errors
    assert len(json_bytes) > 0
    assert len(md_bytes) > 0

    # JSON should have empty stories array
    import json
    data = json.loads(json_bytes)
    assert data["stories"] == []

    # Markdown should have header
    md_text = md_bytes.decode("utf-8")
    assert "# User Stories" in md_text


def test_export_stories_md_includes_separate_nfr_section():
    story = Story(
        id="story-1",
        title="Register walk-in",
        persona="Receptionist",
        journey="patient_onboarding",
        story="As a Receptionist, I want to register walk-in patients, so that intake starts quickly.",
        objective="Intake",
        flow=["Open intake", "Capture details", "Confirm"],
        ac=["Registration fields are validated before save."],
        tags=["functional"],
    )
    story_set = StorySet(stories=[story])
    md_text = export_stories_md(
        story_set,
        derived_nfrs=[
            {
                "id": "NFR-1",
                "category": "performance",
                "title": "Portal latency budget",
                "statement": "P95 response must stay below 3 seconds.",
                "acceptance_criteria": ["P95 API latency remains below 3 seconds at peak traffic."],
            }
        ],
    ).decode("utf-8")
    assert "# User Stories" in md_text
    assert "# Non-Functional Requirements" in md_text
    assert "Portal latency budget" in md_text
