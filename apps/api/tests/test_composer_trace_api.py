"""
Unit tests for L5 Composer traceability matrix and API spec generation.
Validates deterministic sorting and format consistency.
"""

from composer.traceability import export_traceability_csv
from composer.api_spec import compose_api_spec
from orchestrator.state import StorySet
from schemas import Story


def _sample_story_set() -> StorySet:
    """Create a sample story set for testing."""
    s1 = Story(
        id="story-001",
        title="Book appointment with doctor",
        persona="Patient",
        journey="appointment booking",
        story="As a Patient, I want to book an appointment...",
        objective="Enable patients to schedule appointments",
        flow=["Login", "Select doctor", "Choose time", "Confirm"],
        ac=["Patient can view available slots", "Patient can confirm booking"],
        tags=["functional"],
    )
    s2 = Story(
        id="story-002",
        title="View lab report",
        persona="Patient",
        journey="labs",
        story="As a Patient, I want to view my lab reports online...",
        objective="Provide patients access to lab results",
        flow=["Login", "Navigate to labs", "View report"],
        ac=["Patient can open PDF report"],
        tags=["functional", "security"],
    )
    return StorySet(stories=[s2, s1])  # Intentionally out of order


def test_traceability_csv_not_empty_and_has_header():
    """Test that traceability CSV has proper header row."""
    story_set = _sample_story_set()
    csv_bytes = export_traceability_csv(story_set)
    text = csv_bytes.decode("utf-8")
    
    lines = text.splitlines()
    assert len(lines) > 0
    
    # First row should be header
    header = lines[0]
    assert "story_id" in header
    assert "title" in header
    assert "persona" in header
    assert "journey" in header
    assert "nfr_tags" in header
    assert "acceptance_criteria" in header


def test_traceability_csv_deterministic():
    """Test that traceability CSV is deterministic (same input = same output)."""
    story_set_1 = _sample_story_set()
    story_set_2 = _sample_story_set()
    
    csv_bytes_1 = export_traceability_csv(story_set_1)
    csv_bytes_2 = export_traceability_csv(story_set_2)
    
    assert csv_bytes_1 == csv_bytes_2


def test_traceability_csv_sorted_by_id():
    """Test that stories in CSV are sorted by story_id."""
    story_set = _sample_story_set()
    csv_bytes = export_traceability_csv(story_set)
    text = csv_bytes.decode("utf-8")
    
    lines = text.splitlines()[1:]  # Skip header
    story_ids = [line.split(",")[0] for line in lines if line]
    
    # Should be sorted
    assert story_ids == sorted(story_ids)


def test_api_spec_is_deterministic():
    """Test that API spec generation is deterministic."""
    story_set = _sample_story_set()
    spec1 = compose_api_spec(story_set)
    spec2 = compose_api_spec(story_set)
    assert spec1 == spec2


def test_api_spec_contains_resources():
    """Test that API spec contains inferred resources."""
    story_set = _sample_story_set()
    spec_bytes = compose_api_spec(story_set)
    spec_text = spec_bytes.decode("utf-8")
    
    # Should have header
    assert "# API Specification (Draft)" in spec_text
    
    # Should infer resources from journeys
    # "appointment booking" -> "appointment_bookings"
    # "labs" -> "labs"
    assert "Resource:" in spec_text


def test_api_spec_infers_methods():
    """Test that API spec infers HTTP methods from story verbs."""
    s1 = Story(
        id="story-001",
        title="Create new appointment",
        persona="Patient",
        journey="appointments",
        story="As a Patient, I want to create an appointment...",
        objective="Enable appointment creation",
        flow=["Step 1", "Step 2"],
        ac=["User can submit appointment"],
        tags=["functional"],
    )
    s2 = Story(
        id="story-002",
        title="View appointment details",
        persona="Patient",
        journey="appointments",
        story="As a Patient, I want to view my appointments...",
        objective="Enable appointment viewing",
        flow=["Step 1", "Step 2"],
        ac=["User can see appointment list"],
        tags=["functional"],
    )
    
    story_set = StorySet(stories=[s1, s2])
    spec_bytes = compose_api_spec(story_set)
    spec_text = spec_bytes.decode("utf-8")
    
    # Should infer POST from "create"
    assert "POST" in spec_text
    
    # Should infer GET from "view"
    assert "GET" in spec_text


def test_traceability_csv_joins_ac_with_delimiter():
    """Test that acceptance criteria are joined with || delimiter."""
    story_set = _sample_story_set()
    csv_bytes = export_traceability_csv(story_set)
    text = csv_bytes.decode("utf-8")
    
    # Find the line with story-001 which has 2 ACs
    for line in text.splitlines()[1:]:
        if line.startswith("story-001"):
            # Last column should have ACs joined with ||
            assert " || " in line
            break
    else:
        assert False, "story-001 not found in CSV"


def test_empty_story_set_traceability():
    """Test that empty story set produces valid CSV with just header."""
    story_set = StorySet(stories=[])
    csv_bytes = export_traceability_csv(story_set)
    text = csv_bytes.decode("utf-8")
    
    lines = text.splitlines()
    assert len(lines) == 1  # Just header
    assert "story_id" in lines[0]


def test_empty_story_set_api_spec():
    """Test that empty story set produces valid API spec."""
    story_set = StorySet(stories=[])
    spec_bytes = compose_api_spec(story_set)
    spec_text = spec_bytes.decode("utf-8")
    
    # Should have header even if no resources
    assert "# API Specification (Draft)" in spec_text
