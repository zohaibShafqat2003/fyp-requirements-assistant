# -*- coding: utf-8 -*-
"""
Test L4 integration in orchestrator/runner.py (Phase 4).
Validates helper functions and data flow.
"""

import pytest
from orchestrator.runner import _to_story_for_validation
from validate.models import StoryForValidation


class MockStory:
    """Mock Story object for testing."""

    def __init__(self):
        self.id = "story-001"
        self.story = "As a user, I want to log in"
        self.ac = ["Must validate email", "Must check password"]
        self.tags = ["auth", "security"]
        self.persona = "customer"
        self.journey = "authentication"
        self.title = "Login Feature"
        self.objective = "Enable secure login"
        self.flow = ["Open app", "Enter credentials", "Submit"]
        self.links = {}
        self.linked_nfr_ids = []


def test_to_story_for_validation_mapping():
    """Test Story → StoryForValidation field mapping."""
    mock_story = MockStory()
    result = _to_story_for_validation(mock_story)

    assert isinstance(result, StoryForValidation)
    assert result.id == "story-001"
    assert result.title == "As a user, I want to log in"  # story.story → title
    assert result.acceptance_criteria == ["Must validate email", "Must check password"]
    assert result.tags == ["auth", "security"]
    assert result.persona == "customer"
    assert result.journey == "authentication"


def test_to_story_for_validation_preserves_data():
    """Ensure no data loss in conversion."""
    mock_story = MockStory()
    mock_story.id = "custom-id-123"
    mock_story.story = "Different story text"
    mock_story.ac = ["AC1", "AC2", "AC3"]

    result = _to_story_for_validation(mock_story)

    assert result.id == "custom-id-123"
    assert result.title == "Different story text"
    assert len(result.acceptance_criteria) == 3
    assert result.acceptance_criteria[0] == "AC1"


def test_to_story_for_validation_with_empty_lists():
    """Test conversion with minimal data."""
    mock_story = MockStory()
    mock_story.ac = []
    mock_story.tags = []

    result = _to_story_for_validation(mock_story)

    assert result.acceptance_criteria == []
    assert result.tags == []
    assert result.id == "story-001"  # Other fields still present


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
