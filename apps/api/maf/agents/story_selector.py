# -*- coding: utf-8 -*-
"""Story Selector — diversity-preserving subset for UIUX / LeadDev nodes.

Selects at most UIUX_MAX_STORIES stories using a round-robin strategy that
distributes picks evenly across journeys, guaranteeing all journeys represented
in the BA output remain represented in any downstream agent's view.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Any

# Maximum stories fed into UIUX / LeadDev agents.
UIUX_MAX_STORIES: int = 30
# Soft lower bound — if fewer stories exist, return them all unchanged.
UIUX_MIN_STORIES: int = 18

# Hard cap on UIUX screens that the validator guard enforces.
UIUX_MAX_SCREENS: int = 30
# Absolute upper limit — guard raises RuntimeError above this.
UIUX_SCREEN_HARD_LIMIT: int = 35
# Hard cap on total UI acceptance-criteria items (summed across all screens).
# With 30 screens × ~8 ACs each = ~240 typical; 300 gives comfortable headroom.
UIUX_UI_AC_HARD_LIMIT: int = 300


def select_stories(
    stories: list[dict[str, Any]],
    max_stories: int = UIUX_MAX_STORIES,
) -> list[dict[str, Any]]:
    """Return at most *max_stories* stories, spread round-robin across journeys.

    Algorithm:
      1. Group stories by ``story["journey"]`` (fallback key ``"unknown"``).
      2. Sort journey keys alphabetically for stable output.
      3. Rotate through journeys taking one story per journey per round until
         the budget is exhausted or all stories are consumed.

    If ``len(stories) <= max_stories`` the original list is returned as-is
    (no copy) to avoid unnecessary allocations.
    """
    if len(stories) <= max_stories:
        return list(stories)

    by_journey: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for s in stories:
        j = str(s.get("journey") or "unknown").strip() or "unknown"
        by_journey[j].append(s)

    journey_keys = sorted(by_journey.keys())
    indices: dict[str, int] = {j: 0 for j in journey_keys}
    selected: list[dict[str, Any]] = []

    while len(selected) < max_stories:
        added_any = False
        for j in journey_keys:
            if len(selected) >= max_stories:
                break
            idx = indices[j]
            if idx < len(by_journey[j]):
                selected.append(by_journey[j][idx])
                indices[j] += 1
                added_any = True
        if not added_any:
            break

    return selected


def select_screens_round_robin(
    screens: list[Any],
    max_screens: int = UIUX_MAX_SCREENS,
) -> list[Any]:
    """Cap a screen list to *max_screens* using round-robin by ``screen.journey``.

    Works with both dict and Pydantic model objects (reads ``.journey`` attr or
    ``["journey"]`` key).  Screens without a journey are grouped under key
    ``"unknown"`` and interleaved last.
    """
    if len(screens) <= max_screens:
        return list(screens)

    def _journey(sc: Any) -> str:
        if isinstance(sc, dict):
            return str(sc.get("journey") or "unknown").strip() or "unknown"
        return str(getattr(sc, "journey", None) or "unknown").strip() or "unknown"

    by_journey: dict[str, list[Any]] = defaultdict(list)
    for sc in screens:
        by_journey[_journey(sc)].append(sc)

    journey_keys = sorted(k for k in by_journey if k != "unknown")
    if "unknown" in by_journey:
        journey_keys.append("unknown")

    indices: dict[str, int] = {j: 0 for j in journey_keys}
    selected: list[Any] = []

    while len(selected) < max_screens:
        added_any = False
        for j in journey_keys:
            if len(selected) >= max_screens:
                break
            idx = indices[j]
            if idx < len(by_journey[j]):
                selected.append(by_journey[j][idx])
                indices[j] += 1
                added_any = True
        if not added_any:
            break

    return selected
