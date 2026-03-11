# -*- coding: utf-8 -*-
"""Tests for AF gap agent actions-based architecture.

Covers:
 - _apply_af_gap_actions: add_story, update_story, add_tag ops
 - Unknown ops are silently skipped
 - Original stories are deep-copied (no mutation)
 - Empty actions return original stories unchanged
"""

from __future__ import annotations

import copy

import pytest

from af.agents.gap_agent import _apply_af_gap_actions


def _make_stories(*ids: str) -> list[dict]:
    return [
        {
            "id": sid,
            "title": f"Story {sid}",
            "acceptance_criteria": [f"AC for {sid}"],
            "tags": ["existing"],
        }
        for sid in ids
    ]


# ── add_story ────────────────────────────────────────────────────────────────

def test_add_story_appends_new_story():
    stories = _make_stories("s1", "s2")
    actions = [{"op": "add_story", "story": {"id": "s3", "title": "New story"}}]
    result = _apply_af_gap_actions(stories, actions)
    assert len(result) == 3
    assert result[-1]["id"] == "s3"
    assert result[-1]["title"] == "New story"


def test_add_story_empty_dict_is_skipped():
    stories = _make_stories("s1")
    actions = [{"op": "add_story", "story": {}}]
    result = _apply_af_gap_actions(stories, actions)
    assert len(result) == 1  # empty dict skipped


def test_add_story_missing_story_key_is_skipped():
    stories = _make_stories("s1")
    actions = [{"op": "add_story"}]
    result = _apply_af_gap_actions(stories, actions)
    assert len(result) == 1


# ── update_story ─────────────────────────────────────────────────────────────

def test_update_story_merges_fields():
    stories = _make_stories("s1", "s2")
    actions = [
        {
            "op": "update_story",
            "story_id": "s1",
            "fields": {"acceptance_criteria": ["New AC 1", "New AC 2"]},
        }
    ]
    result = _apply_af_gap_actions(stories, actions)
    assert len(result) == 2
    assert result[0]["acceptance_criteria"] == ["New AC 1", "New AC 2"]
    assert result[0]["title"] == "Story s1"  # other fields untouched


def test_update_story_unknown_id_is_skipped():
    stories = _make_stories("s1")
    actions = [{"op": "update_story", "story_id": "nonexistent", "fields": {"title": "X"}}]
    result = _apply_af_gap_actions(stories, actions)
    assert result[0]["title"] == "Story s1"


def test_update_story_missing_fields_is_skipped():
    stories = _make_stories("s1")
    actions = [{"op": "update_story", "story_id": "s1"}]
    result = _apply_af_gap_actions(stories, actions)
    assert result[0]["title"] == "Story s1"  # unchanged


# ── add_tag ──────────────────────────────────────────────────────────────────

def test_add_tag_appends_tag():
    stories = _make_stories("s1")
    actions = [{"op": "add_tag", "story_id": "s1", "tag": "security"}]
    result = _apply_af_gap_actions(stories, actions)
    assert "security" in result[0]["tags"]
    assert "existing" in result[0]["tags"]


def test_add_tag_no_duplicate():
    stories = _make_stories("s1")
    actions = [{"op": "add_tag", "story_id": "s1", "tag": "existing"}]
    result = _apply_af_gap_actions(stories, actions)
    assert result[0]["tags"].count("existing") == 1


def test_add_tag_unknown_id_is_skipped():
    stories = _make_stories("s1")
    actions = [{"op": "add_tag", "story_id": "nope", "tag": "security"}]
    result = _apply_af_gap_actions(stories, actions)
    assert result[0]["tags"] == ["existing"]


# ── edge cases ───────────────────────────────────────────────────────────────

def test_unknown_op_is_skipped():
    stories = _make_stories("s1")
    actions = [{"op": "delete_story", "story_id": "s1"}]
    result = _apply_af_gap_actions(stories, actions)
    assert len(result) == 1


def test_empty_actions_returns_copy():
    stories = _make_stories("s1", "s2")
    result = _apply_af_gap_actions(stories, [])
    assert len(result) == 2
    assert result[0]["id"] == "s1"


def test_originals_not_mutated():
    stories = _make_stories("s1")
    original = copy.deepcopy(stories)
    actions = [
        {"op": "update_story", "story_id": "s1", "fields": {"title": "CHANGED"}},
        {"op": "add_tag", "story_id": "s1", "tag": "new_tag"},
    ]
    _ = _apply_af_gap_actions(stories, actions)
    assert stories[0]["title"] == original[0]["title"]
    assert stories[0]["tags"] == original[0]["tags"]


def test_mixed_actions():
    """All three ops in one batch."""
    stories = _make_stories("s1", "s2")
    actions = [
        {"op": "add_story", "story": {"id": "s3", "title": "Gap fill", "tags": []}},
        {"op": "update_story", "story_id": "s1", "fields": {"title": "Updated S1"}},
        {"op": "add_tag", "story_id": "s2", "tag": "audit"},
    ]
    result = _apply_af_gap_actions(stories, actions)
    assert len(result) == 3
    assert result[0]["title"] == "Updated S1"
    assert "audit" in result[1]["tags"]
    assert result[2]["id"] == "s3"


def test_add_tag_on_story_without_tags_key():
    """Story missing 'tags' key entirely — should create it."""
    stories = [{"id": "s1", "title": "No tags"}]
    actions = [{"op": "add_tag", "story_id": "s1", "tag": "security"}]
    result = _apply_af_gap_actions(stories, actions)
    assert result[0]["tags"] == ["security"]
