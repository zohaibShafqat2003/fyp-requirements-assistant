from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Any

import requests

from .jira_contracts import JiraPullRequestOptions, JiraSyncError


@dataclass
class JiraIssueCreateResponse:
    issue_key: str
    issue_url: str


class JiraProvider:
    """Thin Jira Cloud API wrapper with basic retry behavior."""

    def __init__(
        self,
        *,
        base_url: str | None = None,
        email: str | None = None,
        api_token: str | None = None,
        project_key: str | None = None,
        story_issue_type: str | None = None,
    ) -> None:
        self.base_url = (base_url if base_url is not None else os.getenv("JIRA_BASE_URL", "")).rstrip("/")
        self.email = email if email is not None else os.getenv("JIRA_EMAIL", "")
        self.api_token = api_token if api_token is not None else os.getenv("JIRA_API_TOKEN", "")
        self.project_key = project_key if project_key is not None else os.getenv("JIRA_PROJECT_KEY", "")
        self.story_issue_type = story_issue_type if story_issue_type is not None else os.getenv("JIRA_STORY_ISSUE_TYPE", "Story")
        self.max_retries = int(os.getenv("JIRA_MAX_RETRIES", "3"))
        self.timeout_seconds = float(os.getenv("JIRA_TIMEOUT_SECONDS", "30"))

    @classmethod
    def from_options(cls, options: JiraPullRequestOptions) -> "JiraProvider":
        return cls(
            base_url=options.jira_base_url,
            email=options.jira_email,
            api_token=options.jira_api_token,
            project_key=options.jira_project_key,
            story_issue_type=options.jira_story_issue_type,
        )

    def validate_config(self) -> None:
        missing = []
        if not self.base_url:
            missing.append("JIRA_BASE_URL")
        if not self.email:
            missing.append("JIRA_EMAIL")
        if not self.api_token:
            missing.append("JIRA_API_TOKEN")
        if not self.project_key:
            missing.append("JIRA_PROJECT_KEY")

        if missing:
            raise JiraSyncError(
                code="JIRA_CONFIG_ERROR",
                message="Missing required Jira environment configuration.",
                details={"missing": missing},
            )

        # Optional pilot guard: if allowlist is defined, project must be in scope.
        allowed_project_keys_raw = os.getenv("JIRA_ALLOWED_PROJECT_KEYS", "").strip()
        if allowed_project_keys_raw:
            allowed_project_keys = {
                p.strip().upper()
                for p in allowed_project_keys_raw.split(",")
                if p.strip()
            }
            if self.project_key.upper() not in allowed_project_keys:
                raise JiraSyncError(
                    code="JIRA_PROJECT_NOT_ALLOWED",
                    message="Jira project key is outside pilot allowlist.",
                    details={
                        "project_key": self.project_key,
                        "allowed_project_keys": sorted(allowed_project_keys),
                    },
                )

    def create_issue(
        self,
        *,
        summary: str,
        description: str,
        labels: list[str] | None = None,
        custom_fields: dict[str, Any] | None = None,
    ) -> JiraIssueCreateResponse:
        self.validate_config()

        fields_payload = {
            "project": {"key": self.project_key},
            "summary": summary,
            "description": _to_adf_paragraph(description),
            "issuetype": {"name": self.story_issue_type},
            "labels": labels or [],
        }
        if custom_fields:
            fields_payload.update(custom_fields)

        payload = {"fields": fields_payload}

        url = f"{self.base_url}/rest/api/3/issue"
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
        }

        for attempt in range(1, self.max_retries + 1):
            try:
                resp = requests.post(
                    url,
                    json=payload,
                    headers=headers,
                    auth=(self.email, self.api_token),
                    timeout=self.timeout_seconds,
                )
            except requests.RequestException as exc:
                if attempt >= self.max_retries:
                    raise JiraSyncError(
                        code="JIRA_NETWORK_ERROR",
                        message="Failed to reach Jira API.",
                        details={"error": str(exc)},
                    )
                time.sleep(0.5 * attempt)
                continue

            if resp.status_code in (429, 500, 502, 503, 504) and attempt < self.max_retries:
                time.sleep(0.5 * attempt)
                continue

            if resp.status_code >= 400:
                raise JiraSyncError(
                    code="JIRA_CREATE_FAILED",
                    message="Jira issue creation failed.",
                    details={
                        "status_code": resp.status_code,
                        "response": _safe_json_or_text(resp),
                    },
                )

            body = resp.json()
            issue_key = str(body.get("key", "")).strip()
            if not issue_key:
                raise JiraSyncError(
                    code="JIRA_CREATE_FAILED",
                    message="Jira did not return issue key.",
                    details={"response": body},
                )

            _update_issue_custom_fields(
                base_url=self.base_url,
                email=self.email,
                api_token=self.api_token,
                timeout_seconds=self.timeout_seconds,
                issue_key=issue_key,
                custom_fields=custom_fields or {},
            )

            return JiraIssueCreateResponse(
                issue_key=issue_key,
                issue_url=f"{self.base_url}/browse/{issue_key}",
            )

        raise JiraSyncError(
            code="JIRA_CREATE_FAILED",
            message="Jira issue creation failed after retries.",
            details={},
        )


def _safe_json_or_text(resp: requests.Response):
    try:
        return resp.json()
    except Exception:
        return resp.text


def _update_issue_custom_fields(
    *,
    base_url: str,
    email: str,
    api_token: str,
    timeout_seconds: float,
    issue_key: str,
    custom_fields: dict[str, Any],
) -> None:
    if not custom_fields:
        return

    url = f"{base_url}/rest/api/3/issue/{issue_key}"
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    payload = {"fields": custom_fields}

    try:
        resp = requests.put(
            url,
            json=payload,
            headers=headers,
            auth=(email, api_token),
            timeout=timeout_seconds,
        )
    except requests.RequestException as exc:
        raise JiraSyncError(
            code="JIRA_UPDATE_FIELDS_FAILED",
            message="Jira issue custom field update failed.",
            details={"issue_key": issue_key, "error": str(exc)},
        )

    if resp.status_code >= 400:
        raise JiraSyncError(
            code="JIRA_UPDATE_FIELDS_FAILED",
            message="Jira issue custom field update failed.",
            details={
                "issue_key": issue_key,
                "status_code": resp.status_code,
                "response": _safe_json_or_text(resp),
                "custom_field_keys": sorted(custom_fields.keys()),
            },
        )


def _to_adf_paragraph(text: str) -> dict:
    """Build minimal Atlassian Document Format payload for Jira Cloud description."""
    lines = [line for line in (text or "").splitlines() if line.strip()]
    content = [
        {
            "type": "paragraph",
            "content": [{"type": "text", "text": line}],
        }
        for line in lines
    ]
    if not content:
        content = [{"type": "paragraph", "content": [{"type": "text", "text": " "}]}]
    return {
        "type": "doc",
        "version": 1,
        "content": content,
    }
