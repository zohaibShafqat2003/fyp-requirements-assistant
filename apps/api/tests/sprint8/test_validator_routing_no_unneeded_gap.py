# -*- coding: utf-8 -*-
from __future__ import annotations

from maf.runner import _should_route_to_gap_apply


def test_validator_routes_to_compose_when_no_gaps_and_no_failures() -> None:
    assert _should_route_to_gap_apply(
        gaps_count=0,
        high_gap_count=0,
        story_fail_count=0,
        governance_high_count=0,
    ) is False

