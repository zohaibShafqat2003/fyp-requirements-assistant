"""
Shared utility functions for L5 Composer.
Includes sorting, formatting, and deterministic helpers.
"""


def sort_stories_deterministic(stories: list) -> list:
    """
    Sort stories deterministically by journey, then title.
    Ensures same input produces same output order.
    """
    return sorted(
        stories,
        key=lambda s: (
            getattr(s, "journey", "") or "",
            getattr(s, "title", "") or "",
        )
    )
