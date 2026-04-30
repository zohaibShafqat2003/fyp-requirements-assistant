# -*- coding: utf-8 -*-
from __future__ import annotations

from typing import Any

REQUIRED_TASK_CAPABILITIES = {
    "rbac": ["rbac", "role-based access"],
    "encryption": ["encryption", "encrypt"],
    "secrets": ["secret", "vault", "key rotation"],
    "compliance": ["compliance", "retention", "archival"],
    "ratelimiting": ["rate limiting", "rate-limit", "throttling"],
    "errormiddleware": ["error middleware", "exception handler", "error envelope"],
}

ROOT_TASK_IDS = {
    "task_001_db_setup",
    "infra_db",
    "task_db_setup",
}


def task_text(task: dict[str, Any]) -> str:
    return " ".join(
        [
            str(task.get("id") or ""),
            str(task.get("title") or ""),
            str(task.get("category") or ""),
        ]
    ).lower()


def detect_task_capabilities(tasks: list[dict[str, Any]]) -> dict[str, bool]:
    result: dict[str, bool] = {}
    for cap, keywords in REQUIRED_TASK_CAPABILITIES.items():
        result[cap] = any(
            any(keyword in task_text(task) for keyword in keywords) for task in tasks
        )
    return result


def is_feature_task(task: dict[str, Any]) -> bool:
    category = str(task.get("category") or "").lower()
    if category != "feature":
        return False

    task_id = str(task.get("id") or "").lower()
    title = str(task.get("title") or "").lower()
    return (
        "_api" in task_id
        or "api endpoint" in title
        or "api endpoints" in title
    )


def feature_tasks_missing_story_ids(tasks: list[dict[str, Any]]) -> list[str]:
    return [
        str(t.get("id") or "")
        for t in tasks
        if is_feature_task(t) and not list(t.get("story_ids") or [])
    ]


def missing_dependency_task_ids(tasks: list[dict[str, Any]]) -> list[str]:
    return [
        str(task.get("id") or "")
        for task in tasks
        if str(task.get("id") or "") not in ROOT_TASK_IDS
        and not list(task.get("depends_on") or [])
    ]
