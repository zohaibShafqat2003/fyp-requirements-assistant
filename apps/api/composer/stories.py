# -*- coding: utf-8 -*-
import json
from typing import Any, Dict, List, Union

from orchestrator.state import StorySet


def _story_to_dict(story: Any) -> Dict[str, Any]:
    """
    Safely convert a Story (likely a Pydantic model) into a plain dict.

    Supports:
    - Pydantic models with .model_dump()
    - Dataclasses/dicts via __dict__ / direct use
    """
    # Pydantic v2
    if hasattr(story, "model_dump"):
        return story.model_dump()

    # Pydantic v1 or dataclass with .dict()
    if hasattr(story, "dict"):
        return story.dict()

    # Already a dict
    if isinstance(story, dict):
        return story

    # Fallback: use __dict__
    return getattr(story, "__dict__", {})


def _story_sort_key(story_obj: Any) -> tuple:
    """
    Deterministic sorting key:
    1) journey (A–Z, empty → "")
    2) title   (A–Z, empty → "")
    3) id      (for tie-breaking)
    """
    s = _story_to_dict(story_obj)
    journey = (s.get("journey") or "").lower()
    title = (s.get("title") or "").lower()
    sid = s.get("id") or ""
    return (journey, title, sid)


def export_stories_json(story_set: StorySet) -> bytes:
    """
    Export all stories to a deterministic JSON structure:

    {
      "stories": [
        { ...canonical Story fields... },
        ...
      ]
    }
    """
    story_dicts: List[Dict[str, Any]] = [
        _story_to_dict(s) for s in story_set.stories
    ]

    # Deterministic order
    story_dicts.sort(key=lambda s: (
        (s.get("journey") or "").lower(),
        (s.get("title") or "").lower(),
        (s.get("id") or ""),
    ))

    payload: Dict[str, Union[str, List[Dict[str, Any]]]] = {
        "version": "v1",
        "stories": story_dicts,
    }

    return json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")


def export_stories_md(story_set: StorySet, *, derived_nfrs: List[Dict[str, Any]] | None = None) -> bytes:
    """
    Export all stories to a human-readable Markdown document.
    Groups stories by journey, sorted deterministically.
    """
    # Sort by journey/title/id
    sorted_stories = sorted(story_set.stories, key=_story_sort_key)

    lines: List[str] = []
    lines.append("# User Stories\n")

    current_journey = None
    for story_obj in sorted_stories:
        s = _story_to_dict(story_obj)

        journey = s.get("journey") or "General"
        title = s.get("title") or "(untitled story)"
        persona = s.get("persona") or s.get("role") or "N/A"
        description = s.get("description") or s.get("story") or ""
        ac_list = s.get("ac") or s.get("acceptance_criteria") or []
        tags = s.get("tags") or []

        # Journey heading when it changes
        if journey != current_journey:
            lines.append("")
            lines.append(f"## Journey: {journey}")
            lines.append("")
            current_journey = journey

        # Story block
        lines.append(f"### {title}")
        lines.append(f"**Persona:** {persona}")
        lines.append(f"**Journey:** {journey}")
        if tags:
            tag_str = ", ".join(str(t) for t in tags)
            lines.append(f"**Tags:** {tag_str}")

        linked_nfr_ids = s.get("linked_nfr_ids") or []
        if linked_nfr_ids:
            lines.append(f"**Linked NFRs:** {', '.join(linked_nfr_ids)}")
        lines.append("")

        objective = s.get("objective") or ""
        if objective:
            lines.append(f"**Objective:** {objective}")
            lines.append("")

        if description:
            lines.append("**Story:**")
            lines.append(description)
            lines.append("")

        flow = s.get("flow") or []
        if flow:
            lines.append("**Flow:**")
            for step_i, step in enumerate(flow, 1):
                lines.append(f"{step_i}. {step}")
            lines.append("")

        if ac_list:
            lines.append("**Acceptance Criteria:**")
            for ac in ac_list:
                lines.append(f"- {ac}")
            lines.append("")

    if list(derived_nfrs or []):
        lines.append("")
        lines.append("# Non-Functional Requirements")
        lines.append("")
        for nfr in list(derived_nfrs or []):
            title = str(nfr.get("title") or "(untitled nfr)")
            category = str(nfr.get("category") or "quality")
            statement = str(nfr.get("statement") or "")
            ac_list = list(nfr.get("acceptance_criteria") or [])

            lines.append(f"## {title}")
            lines.append(f"**Category:** {category}")
            if statement:
                lines.append("")
                lines.append("**Statement:**")
                lines.append(statement)
            if ac_list:
                lines.append("")
                lines.append("**Acceptance Criteria:**")
                for i, ac in enumerate(ac_list, 1):
                    lines.append(f"{i}. {ac}")
            lines.append("")

    markdown = "\n".join(lines).strip() + "\n"
    return markdown.encode("utf-8")
