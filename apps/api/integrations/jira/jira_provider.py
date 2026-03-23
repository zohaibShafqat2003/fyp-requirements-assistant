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


@dataclass
class JiraSprintCreateResponse:
    sprint_id: int
    name: str
    board_id: int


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

        base_fields_payload = {
            "project": {"key": self.project_key},
            "summary": summary,
            "description": _to_adf_paragraph(description),
            "issuetype": {"name": self.story_issue_type},
            "labels": labels or [],
        }

        attempted_custom_fields = dict(custom_fields or {})
        fields_payload = dict(base_fields_payload)
        if attempted_custom_fields:
            fields_payload.update(attempted_custom_fields)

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
                response_body = _safe_json_or_text(resp)

                if _is_issue_type_error(status_code=resp.status_code, response_body=response_body):  # type: ignore
                    current_type = payload["fields"].get("issuetype", {}).get("name")  # type: ignore
                    if current_type == self.story_issue_type and attempt < self.max_retries:
                        payload["fields"]["issuetype"]["name"] = "Task"  # type: ignore
                        if attempted_custom_fields:
                            for k in list(attempted_custom_fields.keys()):
                                payload["fields"].pop(k, None)  # type: ignore
                            attempted_custom_fields = {}
                        continue
                    elif current_type == "Task" and attempt < self.max_retries:
                        payload["fields"]["issuetype"]["name"] = "Issue"  # type: ignore
                        continue

                # Jira Cloud can reject custom fields per project/issue screen.
                # If that happens, retry once without custom fields so pull can continue.
                if attempted_custom_fields and _is_custom_field_screen_error(
                    status_code=resp.status_code,
                    response_body=response_body,
                    attempted_field_keys=set(attempted_custom_fields.keys()),
                ):
                    attempted_custom_fields = {}
                    payload = {"fields": dict(base_fields_payload)}

                    try:
                        clean_resp = requests.post(
                            url,
                            json=payload,
                            headers=headers,
                            auth=(self.email, self.api_token),
                            timeout=self.timeout_seconds,
                        )
                    except requests.RequestException as exc:
                        raise JiraSyncError(
                            code="JIRA_NETWORK_ERROR",
                            message="Failed to reach Jira API.",
                            details={"error": str(exc)},
                        )

                    if clean_resp.status_code >= 400:
                        raise JiraSyncError(
                            code="JIRA_CREATE_FAILED",
                            message="Jira issue creation failed.",
                            details={
                                "status_code": clean_resp.status_code,
                                "response": _safe_json_or_text(clean_resp),
                            },
                        )

                    body = clean_resp.json()
                    issue_key = str(body.get("key", "")).strip()
                    if not issue_key:
                        raise JiraSyncError(
                            code="JIRA_CREATE_FAILED",
                            message="Jira did not return issue key.",
                            details={"response": body},
                        )

                    return JiraIssueCreateResponse(
                        issue_key=issue_key,
                        issue_url=f"{self.base_url}/browse/{issue_key}",
                    )

                raise JiraSyncError(
                    code="JIRA_CREATE_FAILED",
                    message="Jira issue creation failed.",
                    details={
                        "status_code": resp.status_code,
                        "response": response_body,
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
                custom_fields=attempted_custom_fields,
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

    def create_epic(
        self,
        *,
        summary: str,
        description: str,
        labels: list[str] | None = None,
        custom_fields: dict[str, Any] | None = None,
        epic_name: str | None = None,
    ) -> JiraIssueCreateResponse:
        self.validate_config()

        epic_issue_type = os.getenv("JIRA_EPIC_ISSUE_TYPE", "Epic")
        fields_payload = {
            "project": {"key": self.project_key},
            "summary": summary,
            "description": _to_adf_paragraph(description),
            "issuetype": {"name": epic_issue_type},
            "labels": labels or [],
        }

        epic_name_field = os.getenv("JIRA_EPIC_NAME_FIELD", "").strip()
        if epic_name and epic_name_field:
            fields_payload[epic_name_field] = epic_name

        if custom_fields:
            fields_payload.update(custom_fields)

        body = _request_json_with_retry(
            method="post",
            url=f"{self.base_url}/rest/api/3/issue",
            email=self.email,
            api_token=self.api_token,
            timeout_seconds=self.timeout_seconds,
            max_retries=self.max_retries,
            payload={"fields": fields_payload},
            failure_code="JIRA_EPIC_CREATE_FAILED",
            failure_message="Jira epic creation failed.",
        )

        issue_key = str(body.get("key", "")).strip()
        if not issue_key:
            raise JiraSyncError(
                code="JIRA_EPIC_CREATE_FAILED",
                message="Jira did not return epic key.",
                details={"response": body},
            )

        return JiraIssueCreateResponse(
            issue_key=issue_key,
            issue_url=f"{self.base_url}/browse/{issue_key}",
        )

    def create_sprint(
        self,
        *,
        board_id: int,
        name: str,
        start_date: str | None = None,
        end_date: str | None = None,
        goal: str | None = None,
    ) -> JiraSprintCreateResponse:
        self.validate_config()

        payload: dict[str, Any] = {
            "name": name,
            "originBoardId": board_id,
        }
        if start_date:
            payload["startDate"] = start_date
        if end_date:
            payload["endDate"] = end_date
        if goal:
            payload["goal"] = goal

        body = _request_json_with_retry(
            method="post",
            url=f"{self.base_url}/rest/agile/1.0/sprint",
            email=self.email,
            api_token=self.api_token,
            timeout_seconds=self.timeout_seconds,
            max_retries=self.max_retries,
            payload=payload,
            failure_code="JIRA_SPRINT_CREATE_FAILED",
            failure_message="Jira sprint creation failed.",
        )

        sprint_id = int(body.get("id", 0))
        if sprint_id <= 0:
            raise JiraSyncError(
                code="JIRA_SPRINT_CREATE_FAILED",
                message="Jira did not return sprint id.",
                details={"response": body},
            )

        sprint_name = str(body.get("name", "")).strip() or name
        return JiraSprintCreateResponse(
            sprint_id=sprint_id,
            name=sprint_name,
            board_id=board_id,
        )

    def get_board_type(self, *, board_id: int) -> str:
        self.validate_config()
        body = _request_json_with_retry(
            method="get",
            url=f"{self.base_url}/rest/agile/1.0/board/{board_id}",
            email=self.email,
            api_token=self.api_token,
            timeout_seconds=self.timeout_seconds,
            max_retries=self.max_retries,
            payload={},
            failure_code="JIRA_BOARD_LOOKUP_FAILED",
            failure_message="Failed to fetch Jira board details.",
        )
        board_type = str(body.get("type", "")).strip().lower()
        if board_type not in {"scrum", "kanban"}:
            raise JiraSyncError(
                code="JIRA_BOARD_TYPE_UNKNOWN",
                message="Jira board type is missing or unsupported.",
                details={"board_id": board_id, "board_type": board_type or None},
            )
        return board_type

    def assign_story_to_epic(
        self,
        *,
        issue_key: str,
        epic_key: str,
        epic_link_mode: str = "epic_link",
    ) -> None:
        self.validate_config()

        if epic_link_mode == "parent":
            fields_payload: dict[str, Any] = {
                "parent": {"key": epic_key},
            }
        else:
            epic_link_field = os.getenv("JIRA_EPIC_LINK_FIELD", "").strip()
            if not epic_link_field:
                raise JiraSyncError(
                    code="JIRA_EPIC_LINK_FIELD_NOT_CONFIGURED",
                    message="Epic link mode requires JIRA_EPIC_LINK_FIELD.",
                    details={"epic_link_mode": epic_link_mode},
                )
            fields_payload = {
                epic_link_field: epic_key,
            }

        _request_no_content_with_retry(
            method="put",
            url=f"{self.base_url}/rest/api/3/issue/{issue_key}",
            email=self.email,
            api_token=self.api_token,
            timeout_seconds=self.timeout_seconds,
            max_retries=self.max_retries,
            payload={"fields": fields_payload},
            failure_code="JIRA_STORY_EPIC_ASSIGN_FAILED",
            failure_message="Failed to assign story to epic.",
        )

    def add_issues_to_sprint(self, *, sprint_id: int, issue_keys: list[str]) -> None:
        self.validate_config()
        if not issue_keys:
            return

        _request_no_content_with_retry(
            method="post",
            url=f"{self.base_url}/rest/agile/1.0/sprint/{sprint_id}/issue",
            email=self.email,
            api_token=self.api_token,
            timeout_seconds=self.timeout_seconds,
            max_retries=self.max_retries,
            payload={"issues": issue_keys},
            failure_code="JIRA_STORY_SPRINT_ASSIGN_FAILED",
            failure_message="Failed to assign stories to sprint.",
        )


def _safe_json_or_text(resp: requests.Response):
    try:
        return resp.json()
    except Exception:
        return resp.text


def _is_custom_field_screen_error(
    *,
    status_code: int,
    response_body: Any,
    attempted_field_keys: set[str],
) -> bool:
    if status_code != 400:
        return False
    if not isinstance(response_body, dict):
        return False

    errors = response_body.get("errors")
    if not isinstance(errors, dict) or not errors:
        return False

    attempted_custom_fields = {
        key for key in attempted_field_keys if isinstance(key, str) and key.startswith("customfield_")
    }
    if not attempted_custom_fields:
        return False

    for key, message in errors.items():
        if key not in attempted_custom_fields:
            continue
        msg = str(message or "").lower()
        if "cannot be set" in msg or "not on the appropriate screen" in msg or "unknown" in msg:
            return True
    return False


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


def _request_json_with_retry(
    *,
    method: str,
    url: str,
    email: str,
    api_token: str,
    timeout_seconds: float,
    max_retries: int,
    payload: dict[str, Any],
    failure_code: str,
    failure_message: str,
) -> dict[str, Any]:
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
    }

    for attempt in range(1, max_retries + 1):
        try:
            resp = requests.request(
                method=method,
                url=url,
                json=payload,
                headers=headers,
                auth=(email, api_token),
                timeout=timeout_seconds,
            )
        except requests.RequestException as exc:
            if attempt >= max_retries:
                raise JiraSyncError(
                    code="JIRA_NETWORK_ERROR",
                    message="Failed to reach Jira API.",
                    details={"error": str(exc)},
                )
            time.sleep(0.5 * attempt)
            continue

        if resp.status_code in (429, 500, 502, 503, 504) and attempt < max_retries:
            time.sleep(0.5 * attempt)
            continue

        if resp.status_code >= 400:
            if resp.status_code == 404 and "/rest/agile/1.0/sprint" in url:
                raise JiraSyncError(
                    code="JIRA_BOARD_NOT_FOUND",
                    message="Jira board was not found or is not accessible.",
                    details={"status_code": resp.status_code, "response": _safe_json_or_text(resp)},
                )
            raise JiraSyncError(
                code=failure_code,
                message=failure_message,
                details={"status_code": resp.status_code, "response": _safe_json_or_text(resp)},
            )

        try:
            body = resp.json()
        except Exception:
            body = {}

        if not isinstance(body, dict):
            return {}
        return body

    raise JiraSyncError(
        code=failure_code,
        message=f"{failure_message} after retries.",
        details={},
    )


def _request_no_content_with_retry(
    *,
    method: str,
    url: str,
    email: str,
    api_token: str,
    timeout_seconds: float,
    max_retries: int,
    payload: dict[str, Any],
    failure_code: str,
    failure_message: str,
) -> None:
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
    }

    for attempt in range(1, max_retries + 1):
        try:
            resp = requests.request(
                method=method,
                url=url,
                json=payload,
                headers=headers,
                auth=(email, api_token),
                timeout=timeout_seconds,
            )
        except requests.RequestException as exc:
            if attempt >= max_retries:
                raise JiraSyncError(
                    code="JIRA_NETWORK_ERROR",
                    message="Failed to reach Jira API.",
                    details={"error": str(exc)},
                )
            time.sleep(0.5 * attempt)
            continue

        if resp.status_code in (429, 500, 502, 503, 504) and attempt < max_retries:
            time.sleep(0.5 * attempt)
            continue

        if resp.status_code >= 400:
            if resp.status_code == 404 and "/rest/agile/1.0/sprint/" in url:
                raise JiraSyncError(
                    code="JIRA_BOARD_NOT_FOUND",
                    message="Jira sprint or board was not found or is not accessible.",
                    details={"status_code": resp.status_code, "response": _safe_json_or_text(resp)},
                )
            raise JiraSyncError(
                code=failure_code,
                message=failure_message,
                details={"status_code": resp.status_code, "response": _safe_json_or_text(resp)},
            )

        return

    raise JiraSyncError(
        code=failure_code,
        message=f"{failure_message} after retries.",
        details={},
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


def _is_issue_type_error(
    *,
    status_code: int,
    response_body: Any,
) -> bool:
    if status_code != 400:
        return False
    if not isinstance(response_body, dict):
        return False

    errors = response_body.get("errors")
    if not isinstance(errors, dict) or not errors:
        return False

    msg = str(errors.get("issuetype", "")).lower()
    return "valid issue type" in msg or "issuetype is required" in msg
