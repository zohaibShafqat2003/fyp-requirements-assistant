"""
L5 – API Specification Composer (Phase 5)
Infers a simple API surface from user stories.
"""

from typing import Any, Dict, List, Set

from orchestrator.state import StorySet


def _story_to_dict(story: Any) -> dict:
    if hasattr(story, "model_dump"):
        return story.model_dump()
    if hasattr(story, "dict"):
        return story.dict()
    if isinstance(story, dict):
        return story
    return getattr(story, "__dict__", {})


def _infer_resource_name(journey: str, title: str) -> str:
    """
    Very simple heuristic: prefer journey, fall back to a word from title.
    Output is a lowercase plural-ish slug, used in URLs.
    """
    base = (journey or "").strip().lower()
    if not base:
        base = title.strip().lower()

    # Pick first 1–2 words only
    words = [w for w in base.split() if w.isalpha()]
    if not words:
        return "resources"

    if len(words) == 1:
        root = words[0]
    else:
        root = "_".join(words[:2])

    # naive pluralization: add "s" if not already
    if not root.endswith("s"):
        root = f"{root}s"
    return root


def _collect_verbs(text: str) -> Set[str]:
    """
    Collect coarse-grained verbs / keywords from text to map to HTTP methods.
    Lowercase, split on spaces; we don't need NLP here.
    """
    if not text:
        return set()
    return set(text.lower().split())


def _infer_methods_for_story(s: dict) -> Set[str]:
    """
    Map verbs in title + AC to rough HTTP methods.
    """
    title = s.get("title") or ""
    ac_list = s.get("ac") or s.get("acceptance_criteria") or []

    words: Set[str] = set()
    words |= _collect_verbs(title)
    for ac in ac_list:
        words |= _collect_verbs(str(ac))

    methods: Set[str] = set()

    # very simple keyword-based mapping
    if any(w in words for w in ["view", "get", "list", "see", "search", "track", "check", "retrieve"]):
        methods.add("GET")

    if any(w in words for w in ["create", "book", "register", "submit", "add", "place", "make"]):
        methods.add("POST")

    if any(w in words for w in ["update", "edit", "change", "modify", "reschedule"]):
        methods.add("PATCH")

    if any(w in words for w in ["delete", "remove", "cancel"]):
        methods.add("DELETE")

    # Fallback: if nothing detected, assume GET
    if not methods:
        methods.add("GET")

    return methods


def compose_api_spec(story_set: StorySet) -> bytes:
    """
    Infer a simple REST-like API spec from the StorySet.
    Output is Markdown.
    """
    # Map: resource_name -> set of methods
    resource_methods: Dict[str, Set[str]] = {}

    for story_obj in story_set.stories:
        s = _story_to_dict(story_obj)
        journey = s.get("journey") or ""
        title = s.get("title") or ""

        resource = _infer_resource_name(journey, title)
        methods = _infer_methods_for_story(s)

        if resource not in resource_methods:
            resource_methods[resource] = set()
        resource_methods[resource] |= methods

    # Deterministic ordering: by resource name
    lines: List[str] = []
    lines.append("# API Specification (Draft)")
    lines.append("")
    lines.append("> This is an inferred API surface based on the generated user stories.")
    lines.append("> It is intended as a starting point for the backend/API team, not a final OpenAPI spec.")
    lines.append("")

    for resource in sorted(resource_methods.keys()):
        methods = sorted(resource_methods[resource])  # GET, POST, etc (alphabetically)
        base_path = f"/{resource}"

        lines.append(f"## Resource: `{resource}`")
        lines.append("")
        lines.append(f"- Base path: `{base_path}`")
        lines.append("")
        lines.append("### Suggested Endpoints")
        for method in methods:
            if method in {"GET"}:
                # Allow both list and detail
                lines.append(f"- `{method} {base_path}` — List or filter {resource}")
                lines.append(f"- `{method} {base_path}/{{id}}` — Fetch a single {resource[:-1] if resource.endswith('s') else resource}")
            elif method in {"POST"}:
                lines.append(f"- `{method} {base_path}` — Create a new {resource[:-1] if resource.endswith('s') else resource}")
            elif method in {"PATCH"}:
                lines.append(f"- `{method} {base_path}/{{id}}` — Update an existing {resource[:-1] if resource.endswith('s') else resource}")
            elif method in {"DELETE"}:
                lines.append(f"- `{method} {base_path}/{{id}}` — Delete an existing {resource[:-1] if resource.endswith('s') else resource}")
        lines.append("")

    markdown = "\n".join(lines).strip() + "\n"
    return markdown.encode("utf-8")
