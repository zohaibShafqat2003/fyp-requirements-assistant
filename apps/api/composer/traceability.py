"""
L5 – Traceability Matrix Composer (Phase 5)
Builds a deterministic CSV traceability matrix for all stories.
"""

from typing import Any, List
from io import StringIO
import csv

from orchestrator.state import StorySet


def _story_to_dict(story: Any) -> dict:
    """
    Convert Story (Pydantic model or similar) to plain dict.
    """
    if hasattr(story, "model_dump"):
        return story.model_dump()
    if hasattr(story, "dict"):
        return story.dict()
    if isinstance(story, dict):
        return story
    return getattr(story, "__dict__", {})


def _sort_stories(stories: List[Any]) -> List[Any]:
    """
    Deterministic ordering for traceability matrix:
    1) story_id
    2) journey
    3) title
    """
    def key(story_obj: Any):
        s = _story_to_dict(story_obj)
        return (
            s.get("id") or "",
            (s.get("journey") or "").lower(),
            (s.get("title") or "").lower(),
        )
    return sorted(stories, key=key)


def export_traceability_csv(story_set: StorySet) -> bytes:
    """
    Export traceability matrix as CSV bytes.

    Columns:
    - story_id
    - title
    - persona
    - journey
    - nfr_tags (comma-separated)
    - acceptance_criteria (joined with ' || ')
    """
    output = StringIO()
    writer = csv.writer(output)

    # Header row (stable)
    writer.writerow(
        [
            "story_id",
            "title",
            "persona",
            "journey",
            "nfr_tags",
            "linked_nfr_ids",
            "acceptance_criteria",
        ]
    )

    for story_obj in _sort_stories(story_set.stories):
        s = _story_to_dict(story_obj)

        sid = s.get("id") or ""
        title = s.get("title") or ""
        persona = s.get("persona") or s.get("role") or ""
        journey = s.get("journey") or ""
        tags = s.get("tags") or []
        ac_list = s.get("ac") or s.get("acceptance_criteria") or []
        linked_nfr_ids = s.get("linked_nfr_ids") or []

        nfr_tags = ",".join(str(t) for t in tags)
        linked_nfrs = ",".join(str(n) for n in linked_nfr_ids)
        ac_joined = " || ".join(str(ac) for ac in ac_list)

        writer.writerow([sid, title, persona, journey, nfr_tags, linked_nfrs, ac_joined])

    csv_text = output.getvalue()
    return csv_text.encode("utf-8")
