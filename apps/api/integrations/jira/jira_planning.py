from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Any

from .jira_contracts import JiraPullRequestOptions


@dataclass
class ProposedEpicPlan:
    epic_id: str
    name: str
    story_ids: list[str]
    confidence: float


@dataclass
class ProposedSprintPlan:
    sprint_id: str
    name: str
    story_ids: list[str]
    capacity: int


@dataclass
class StoryAssignmentPlan:
    story_id: str
    epic_id: str
    sprint_id: str


@dataclass
class PlanningPreview:
    proposed_epics: list[ProposedEpicPlan]
    proposed_sprints: list[ProposedSprintPlan]
    assignment_preview: list[StoryAssignmentPlan]
    warnings: list[str]
    planning_summary: dict[str, Any]


def build_planning_preview(*, stories: list[Any], options: JiraPullRequestOptions) -> PlanningPreview:
    ordered_stories = sorted(stories, key=lambda s: str(getattr(s, "story_id", "")))
    story_count = len(ordered_stories)
    if story_count == 0:
        return PlanningPreview(
            proposed_epics=[],
            proposed_sprints=[],
            assignment_preview=[],
            warnings=["No stories available for planning preview."],
            planning_summary={"story_count": 0, "deterministic": True},
        )

    epic_count_target = min(max(1, options.epic_count_target), story_count)
    epic_count_effective_target = epic_count_target
    sprint_count_target = min(max(1, options.sprint_count_target), story_count)

    group_items = _ordered_group_items(ordered_stories, auto_group=options.auto_group_epics)
    epic_name_hints: list[str] = []
    if options.auto_group_epics:
        # Phase 2 update: create one epic per detected category instead of forcing
        # a fixed epic target (e.g. 2). This aligns epic planning with story
        # categories/journeys and avoids cross-category mixing.
        epic_buckets = [rows for _key, rows in group_items if rows]
        epic_name_hints = [_title(_key) for _key, rows in group_items if rows]
        epic_count_effective_target = len(epic_buckets)
    else:
        epic_buckets = _rebalance_buckets(group_items, epic_count_target)
    proposed_epics = _build_epics(epic_buckets, options=options, name_hints=epic_name_hints)

    sprint_buckets = _allocate_sprints(
        stories=ordered_stories,
        sprint_count=sprint_count_target,
        enabled=options.auto_plan_sprints,
    )
    proposed_sprints = _build_sprints(sprint_buckets, options=options)

    epic_for_story = {}
    for epic in proposed_epics:
        for story_id in epic.story_ids:
            epic_for_story[story_id] = epic.epic_id

    sprint_for_story = {}
    for sprint in proposed_sprints:
        for story_id in sprint.story_ids:
            sprint_for_story[story_id] = sprint.sprint_id

    assignments = [
        StoryAssignmentPlan(
            story_id=str(getattr(story, "story_id", "")),
            epic_id=epic_for_story.get(str(getattr(story, "story_id", "")), ""),
            sprint_id=sprint_for_story.get(str(getattr(story, "story_id", "")), ""),
        )
        for story in ordered_stories
    ]

    warnings = _build_warnings(
        stories=ordered_stories,
        options=options,
        epic_count=len(proposed_epics),
        sprint_count=len(proposed_sprints),
    )

    summary = {
        "story_count": story_count,
        "epic_count_target": epic_count_target,
        "epic_count_effective_target": epic_count_effective_target,
        "sprint_count_target": sprint_count_target,
        "epic_count": len(proposed_epics),
        "sprint_count": len(proposed_sprints),
        "deterministic": True,
        "auto_group_epics": options.auto_group_epics,
        "auto_plan_sprints": options.auto_plan_sprints,
        "quality": _quality_summary(stories=ordered_stories, warnings=warnings),
    }

    return PlanningPreview(
        proposed_epics=proposed_epics,
        proposed_sprints=proposed_sprints,
        assignment_preview=assignments,
        warnings=warnings,
        planning_summary=summary,
    )


def _ordered_group_items(stories: list[Any], *, auto_group: bool) -> list[tuple[str, list[Any]]]:
    if not auto_group:
        return [("all", stories)]

    grouped: dict[str, list[Any]] = {}
    for story in stories:
        category = (
            _norm(getattr(story, "category", ""))
            or _norm(getattr(story, "journey", ""))
            or "uncategorized"
        )
        key = category
        grouped.setdefault(key, []).append(story)

    items = sorted(grouped.items(), key=lambda kv: kv[0])
    return [(key, sorted(rows, key=lambda s: str(getattr(s, "story_id", "")))) for key, rows in items]


def _rebalance_buckets(group_items: list[tuple[str, list[Any]]], target_count: int) -> list[list[Any]]:
    flat_stories: list[Any] = []
    for _key, rows in group_items:
        flat_stories.extend(rows)

    if not flat_stories:
        return []

    target_count = min(max(1, target_count), len(flat_stories))
    per_bucket = int(math.ceil(len(flat_stories) / target_count))

    buckets: list[list[Any]] = []
    for idx in range(target_count):
        start = idx * per_bucket
        end = min((idx + 1) * per_bucket, len(flat_stories))
        if start >= len(flat_stories):
            break
        buckets.append(flat_stories[start:end])

    return [bucket for bucket in buckets if bucket]


def _allocate_sprints(*, stories: list[Any], sprint_count: int, enabled: bool) -> list[list[Any]]:
    if not stories:
        return []

    if not enabled:
        return [stories]

    ranked = sorted(stories, key=lambda s: (_priority_score(s), str(getattr(s, "story_id", ""))))
    ranked.reverse()

    sprint_count = min(max(1, sprint_count), len(ranked))
    buckets: list[list[Any]] = [[] for _ in range(sprint_count)]
    for idx, story in enumerate(ranked):
        buckets[idx % sprint_count].append(story)

    normalized = [sorted(bucket, key=lambda s: str(getattr(s, "story_id", ""))) for bucket in buckets if bucket]
    return normalized


def _build_epics(
    epic_buckets: list[list[Any]],
    *,
    options: JiraPullRequestOptions,
    name_hints: list[str] | None = None,
) -> list[ProposedEpicPlan]:
    epics: list[ProposedEpicPlan] = []
    hints = name_hints or []
    for idx, bucket in enumerate(epic_buckets, start=1):
        story_ids = [str(getattr(s, "story_id", "")) for s in bucket]
        hint = hints[idx - 1] if idx - 1 < len(hints) else ""
        name = _format_epic_name(bucket=bucket, index=idx, prefix=options.epic_name_prefix, name_hint=hint)
        confidence = _bucket_confidence(bucket)
        epics.append(
            ProposedEpicPlan(
                epic_id=f"epic-{idx:02d}",
                name=name,
                story_ids=story_ids,
                confidence=confidence,
            )
        )
    return epics


def _build_sprints(sprint_buckets: list[list[Any]], *, options: JiraPullRequestOptions) -> list[ProposedSprintPlan]:
    sprints: list[ProposedSprintPlan] = []
    for idx, bucket in enumerate(sprint_buckets, start=1):
        story_ids = [str(getattr(s, "story_id", "")) for s in bucket]
        name = _format_sprint_name(bucket=bucket, index=idx, prefix=options.sprint_name_prefix)
        sprints.append(
            ProposedSprintPlan(
                sprint_id=f"sprint-{idx:02d}",
                name=name,
                story_ids=story_ids,
                capacity=len(bucket),
            )
        )
    return sprints


def _format_epic_name(*, bucket: list[Any], index: int, prefix: str | None, name_hint: str = "") -> str:
    if name_hint.strip():
        base = _title(name_hint)
        if prefix and prefix.strip():
            return f"{prefix.strip()} {base}".strip()
        return base

    domain = _majority_text(bucket, "journey") or f"Domain {index}"
    capability = _majority_text(bucket, "persona") or "Capability"
    outcome = _majority_text(bucket, "objective") or ""
    core = f"{_title(domain)} - {_title(capability)}"
    if outcome:
        core = f"{core} - {_title(_short_label(outcome, 40))}"
    base = core
    if prefix and prefix.strip():
        return f"{prefix.strip()} {base}".strip()
    return base


def _format_sprint_name(*, bucket: list[Any], index: int, prefix: str | None) -> str:
    focus = _majority_text(bucket, "objective") or _majority_text(bucket, "journey") or "Core Delivery"
    base = f"Sprint {index}: {_title(_short_label(focus, 48))}"
    if prefix and prefix.strip():
        return f"{prefix.strip()} {base}".strip()
    return base


def _priority_score(story: Any) -> tuple[int, str]:
    text = " ".join(
        [
            str(getattr(story, "title", "")),
            str(getattr(story, "objective", "")),
            str(getattr(story, "story", "")),
        ]
    ).lower()

    score = 0
    for keyword, weight in [
        ("critical", 5),
        ("must", 4),
        ("foundation", 4),
        ("setup", 3),
        ("auth", 3),
        ("database", 2),
        ("dependency", 2),
    ]:
        if keyword in text:
            score += weight

    return score, str(getattr(story, "story_id", ""))


def _build_warnings(*, stories: list[Any], options: JiraPullRequestOptions, epic_count: int, sprint_count: int) -> list[str]:
    warnings: list[str] = []
    count = len(stories)

    missing_triplet = 0
    for story in stories:
        if not _norm(getattr(story, "objective", "")) or not _norm(getattr(story, "persona", "")) or not _norm(getattr(story, "journey", "")):
            missing_triplet += 1

    if count and (missing_triplet / count) > 0.4:
        warnings.append("Low planning confidence: many stories are missing objective/persona/journey metadata.")

    if options.enable_sprint_creation and options.board_id is None:
        warnings.append("Sprint creation enabled but board_id is missing; this will block write-side sprint operations.")

    if count < 6:
        warnings.append("Epic size window (6-12) cannot be satisfied with fewer than 6 stories.")

    if epic_count > count:
        warnings.append("Epic count exceeds story count; epic buckets were reduced.")

    if sprint_count > count:
        warnings.append("Sprint count exceeds story count; sprint buckets were reduced.")

    return warnings


def _bucket_confidence(bucket: list[Any]) -> float:
    if not bucket:
        return 0.0

    quality_hits = 0
    for story in bucket:
        if _norm(getattr(story, "objective", "")) and _norm(getattr(story, "persona", "")) and _norm(getattr(story, "journey", "")):
            quality_hits += 1
    confidence = quality_hits / len(bucket)
    return round(max(0.0, min(1.0, confidence)), 2)


def _quality_summary(*, stories: list[Any], warnings: list[str]) -> dict[str, Any]:
    total = len(stories)
    if total == 0:
        return {"confidence": 0.0, "warning_count": len(warnings)}

    full_metadata = 0
    for story in stories:
        if _norm(getattr(story, "objective", "")) and _norm(getattr(story, "persona", "")) and _norm(getattr(story, "journey", "")):
            full_metadata += 1

    return {
        "confidence": round(full_metadata / total, 2),
        "warning_count": len(warnings),
    }


def _majority_text(bucket: list[Any], field_name: str) -> str:
    counts: dict[str, int] = {}
    for story in bucket:
        value = _norm(getattr(story, field_name, ""))
        if not value:
            continue
        counts[value] = counts.get(value, 0) + 1

    if not counts:
        return ""

    items = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return items[0][0]


def _norm(value: Any) -> str:
    return str(value or "").strip().lower()


def _title(value: str) -> str:
    cleaned = re.sub(r"[_|]+", " ", str(value or "")).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    return " ".join(word.capitalize() for word in cleaned.split())


def _short_label(value: str, max_len: int) -> str:
    raw = str(value or "").strip()
    if not raw:
        return ""
    phrase = re.split(r"[.;:!?,]", raw, maxsplit=1)[0].strip()
    if len(phrase) <= max_len:
        return phrase
    return phrase[: max_len - 1].rstrip() + "…"
