from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class JiraPullRequestOptions(BaseModel):
    """Phase 1 request options for dry-run and pull endpoints."""

    limit: int | None = Field(default=None, ge=1, le=500)
    workflow: Literal["simple", "scrum", "kanban"] | None = None
    jira_base_url: str | None = None
    jira_email: str | None = None
    jira_api_token: str | None = None
    jira_project_key: str | None = None
    jira_story_issue_type: str | None = None
    enable_epic_creation: bool = False
    enable_sprint_creation: bool = False
    auto_group_epics: bool = True
    auto_plan_sprints: bool = True
    epic_count_target: int = Field(default=3, ge=1, le=10)
    sprint_count_target: int = Field(default=2, ge=1, le=10)
    board_id: int | None = Field(default=None, ge=1)
    epic_name_prefix: str | None = None
    sprint_name_prefix: str | None = None
    epic_link_mode: Literal["parent", "epic_link"] = "epic_link"


class JiraPlanItem(BaseModel):
    story_id: str
    summary: str
    external_sync_key: str
    action: Literal["create", "skip"] = "create"


class JiraProposedEpic(BaseModel):
    epic_id: str
    name: str
    story_ids: list[str]
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class JiraProposedSprint(BaseModel):
    sprint_id: str
    name: str
    story_ids: list[str]
    capacity: int


class JiraAssignmentPreview(BaseModel):
    story_id: str
    epic_id: str
    sprint_id: str


class JiraDryRunResult(BaseModel):
    run_id: str
    project_key: str
    eligible: bool
    create_count: int
    skip_count: int
    items: list[JiraPlanItem]
    proposed_epics: list[JiraProposedEpic] = Field(default_factory=list)
    proposed_sprints: list[JiraProposedSprint] = Field(default_factory=list)
    assignment_preview: list[JiraAssignmentPreview] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    planning_summary: dict[str, Any] | None = None


class JiraCreatedIssue(BaseModel):
    story_id: str
    external_sync_key: str
    issue_key: str
    issue_url: str


class JiraCreatedEpic(BaseModel):
    epic_key: str
    epic_url: str
    name: str


class JiraCreatedSprint(BaseModel):
    sprint_id: int
    name: str
    board_id: int


class JiraPullResult(BaseModel):
    run_id: str
    project_key: str
    created_count: int
    failed_count: int
    created: list[JiraCreatedIssue]
    failures: list[dict[str, Any]]
    created_epics: list[JiraCreatedEpic] = Field(default_factory=list)
    created_sprints: list[JiraCreatedSprint] = Field(default_factory=list)
    story_assignments: list[dict[str, Any]] = Field(default_factory=list)
    planning_summary: dict[str, Any] | None = None


class JiraSyncError(Exception):
    def __init__(self, code: str, message: str, details: dict[str, Any] | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}
