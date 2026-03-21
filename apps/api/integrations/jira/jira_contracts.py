from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class JiraPullRequestOptions(BaseModel):
    """Phase 1 request options for dry-run and pull endpoints."""

    limit: int | None = Field(default=None, ge=1, le=500)
    jira_base_url: str | None = None
    jira_email: str | None = None
    jira_api_token: str | None = None
    jira_project_key: str | None = None
    jira_story_issue_type: str | None = None


class JiraPlanItem(BaseModel):
    story_id: str
    summary: str
    external_sync_key: str
    action: Literal["create", "skip"] = "create"


class JiraDryRunResult(BaseModel):
    run_id: str
    project_key: str
    eligible: bool
    create_count: int
    skip_count: int
    items: list[JiraPlanItem]


class JiraCreatedIssue(BaseModel):
    story_id: str
    external_sync_key: str
    issue_key: str
    issue_url: str


class JiraPullResult(BaseModel):
    run_id: str
    project_key: str
    created_count: int
    failed_count: int
    created: list[JiraCreatedIssue]
    failures: list[dict[str, Any]]


class JiraSyncError(Exception):
    def __init__(self, code: str, message: str, details: dict[str, Any] | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}
