# -*- coding: utf-8 -*-
"""Tests for dedupe enforcement in the gap agent.

Covers:
 - apply_gap_patches emits dedupe_merge actions
 - apply_gap_patches drops drop_id stories from output
 - Dedupe + coverage gap patches combined
"""

from __future__ import annotations

import pytest

from maf.agents.gap_agent import apply_gap_patches


def _make_stories(*ids: str) -> list[dict]:
    return [
        {
            "id": sid,
            "title": f"Story {sid}",
            "story": f"As a user, I want feature {sid}.",
            "persona": "User",
            "journey": "core",
            "flow": ["Step 1", "Step 2"],
            "ac": ["Acceptance criterion for this story is measurable and specific enough to validate."],
            "tags": ["test"],
            "links": {},
            "linked_nfr_ids": [],
        }
        for sid in ids
    ]


def _gap_report_with_dedupe(merges: list[dict], gaps: list[dict] | None = None) -> dict:
    return {
        "dedupe": {"merges": merges, "clusters": []},
        "coverage": {
            "gaps": gaps or [],
            "summary": {
                "journeys_covered": [],
                "journeys_missing": [],
                "roles_covered": [],
                "roles_missing": [],
                "nfr_categories_covered": [],
                "nfr_categories_missing": [],
            },
        },
    }


class TestDedupeEnforcement:
    def test_drops_duplicate_story(self):
        stories = _make_stories("s1", "s2", "s3")
        gr = _gap_report_with_dedupe([
            {"keep_id": "s1", "drop_id": "s2", "score": 0.92, "strength": "candidate"},
        ])

        new_stories, patch = apply_gap_patches(
            gap_report=gr,
            quality_report=None,
            stories=stories,
            domain_pack={"domain": "hospital"},
            max_patches=5,
        )

        # canonicalize_stories regenerates IDs; check by title instead
        output_titles = {s["title"] for s in new_stories}
        assert "Story s1" in output_titles
        assert "Story s2" not in output_titles, "drop_id story should be removed"
        assert "Story s3" in output_titles

    def test_emits_dedupe_merge_action(self):
        stories = _make_stories("s1", "s2")
        gr = _gap_report_with_dedupe([
            {"keep_id": "s1", "drop_id": "s2", "score": 0.95, "strength": "strong"},
        ])

        _, patch = apply_gap_patches(
            gap_report=gr,
            quality_report=None,
            stories=stories,
            domain_pack={"domain": "hospital"},
            max_patches=5,
        )

        actions = [p["action"] for p in patch["patches"]]
        assert "dedupe_merge" in actions

    def test_multiple_merges(self):
        stories = _make_stories("s1", "s2", "s3", "s4")
        gr = _gap_report_with_dedupe([
            {"keep_id": "s1", "drop_id": "s2", "score": 0.95, "strength": "strong"},
            {"keep_id": "s3", "drop_id": "s4", "score": 0.91, "strength": "candidate"},
        ])

        new_stories, _ = apply_gap_patches(
            gap_report=gr,
            quality_report=None,
            stories=stories,
            domain_pack={"domain": "hospital"},
            max_patches=5,
        )

        output_titles = {s["title"] for s in new_stories}
        assert output_titles == {"Story s1", "Story s3"}

    def test_dedupe_plus_coverage_gaps(self):
        """Dedupe drops + coverage adds should both happen."""
        stories = _make_stories("s1", "s2")
        gr = _gap_report_with_dedupe(
            merges=[{"keep_id": "s1", "drop_id": "s2", "score": 0.93, "strength": "strong"}],
            gaps=[{"type": "role", "id": "billing_operator", "severity": "high", "message": "Missing role"}],
        )

        new_stories, patch = apply_gap_patches(
            gap_report=gr,
            quality_report=None,
            stories=stories,
            domain_pack={"domain": "hospital"},
            max_patches=5,
        )

        output_titles = {s["title"] for s in new_stories}
        # s2 dropped, s1 kept, plus new coverage story added
        assert "Story s1" in output_titles
        assert "Story s2" not in output_titles
        assert len(new_stories) >= 2  # at least s1 + new coverage story

        actions = [p["action"] for p in patch["patches"]]
        assert "dedupe_merge" in actions
        assert "add_story" in actions

    def test_no_merges_no_drops(self):
        stories = _make_stories("s1", "s2", "s3")
        gr = _gap_report_with_dedupe([])

        new_stories, _ = apply_gap_patches(
            gap_report=gr,
            quality_report=None,
            stories=stories,
            domain_pack={"domain": "hospital"},
            max_patches=5,
        )

        # All original stories preserved (no coverage gaps → no additions either)
        output_titles = {s["title"] for s in new_stories}
        assert output_titles == {"Story s1", "Story s2", "Story s3"}

    def test_none_gap_report(self):
        stories = _make_stories("s1", "s2")
        new_stories, _ = apply_gap_patches(
            gap_report=None,
            quality_report=None,
            stories=stories,
            domain_pack={"domain": "hospital"},
            max_patches=5,
        )
        output_titles = {s["title"] for s in new_stories}
        assert output_titles == {"Story s1", "Story s2"}
