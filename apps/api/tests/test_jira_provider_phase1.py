from __future__ import annotations

import sys
from pathlib import Path

import pytest

# Add apps/api to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from integrations.jira.jira_contracts import JiraSyncError
from integrations.jira.jira_provider import JiraProvider


class _FakeResponse:
    def __init__(self, status_code: int, body: dict | None = None, text: str = ""):
        self.status_code = status_code
        self._body = body or {}
        self.text = text

    def json(self):
        return self._body


def _provider() -> JiraProvider:
    return JiraProvider(
        base_url="https://example.atlassian.net",
        email="user@example.com",
        api_token="token",
        project_key="HE",
    )


def test_create_epic_success(monkeypatch):
    provider = _provider()
    captured = {}

    def _fake_request(method, url, json, headers, auth, timeout):
        captured["method"] = method
        captured["url"] = url
        captured["json"] = json
        captured["headers"] = headers
        captured["auth"] = auth
        captured["timeout"] = timeout
        return _FakeResponse(201, {"key": "HE-123"})

    monkeypatch.setattr("integrations.jira.jira_provider.requests.request", _fake_request)
    monkeypatch.setenv("JIRA_EPIC_ISSUE_TYPE", "Epic")
    monkeypatch.setenv("JIRA_EPIC_NAME_FIELD", "customfield_10011")

    result = provider.create_epic(
        summary="Epic summary",
        description="Epic description",
        labels=["req-ai"],
        epic_name="FYP Epic",
    )

    assert result.issue_key == "HE-123"
    assert captured["method"].lower() == "post"
    assert captured["url"].endswith("/rest/api/3/issue")
    fields = captured["json"]["fields"]
    assert fields["issuetype"]["name"] == "Epic"
    assert fields["customfield_10011"] == "FYP Epic"


def test_create_sprint_success(monkeypatch):
    provider = _provider()
    captured = {}

    def _fake_request(method, url, json, headers, auth, timeout):
        captured["method"] = method
        captured["url"] = url
        captured["json"] = json
        return _FakeResponse(201, {"id": 42, "name": "Sprint Alpha"})

    monkeypatch.setattr("integrations.jira.jira_provider.requests.request", _fake_request)

    sprint = provider.create_sprint(
        board_id=7,
        name="Sprint Alpha",
        goal="Deliver core stories",
    )

    assert sprint.sprint_id == 42
    assert sprint.board_id == 7
    assert captured["method"].lower() == "post"
    assert captured["url"].endswith("/rest/agile/1.0/sprint")
    assert captured["json"]["originBoardId"] == 7


def test_assign_story_to_epic_epic_link_mode(monkeypatch):
    provider = _provider()
    captured = {}

    def _fake_request(method, url, json, headers, auth, timeout):
        captured["method"] = method
        captured["url"] = url
        captured["json"] = json
        return _FakeResponse(204, {})

    monkeypatch.setattr("integrations.jira.jira_provider.requests.request", _fake_request)
    monkeypatch.setenv("JIRA_EPIC_LINK_FIELD", "customfield_10014")

    provider.assign_story_to_epic(
        issue_key="HE-11",
        epic_key="HE-EPIC-1",
        epic_link_mode="epic_link",
    )

    assert captured["method"].lower() == "put"
    assert captured["url"].endswith("/rest/api/3/issue/HE-11")
    assert captured["json"]["fields"]["customfield_10014"] == "HE-EPIC-1"


def test_assign_story_to_epic_requires_epic_link_field(monkeypatch):
    provider = _provider()
    monkeypatch.delenv("JIRA_EPIC_LINK_FIELD", raising=False)

    with pytest.raises(JiraSyncError) as exc:
        provider.assign_story_to_epic(
            issue_key="HE-11",
            epic_key="HE-EPIC-1",
            epic_link_mode="epic_link",
        )

    assert exc.value.code == "JIRA_EPIC_LINK_FIELD_NOT_CONFIGURED"


def test_add_issues_to_sprint_success(monkeypatch):
    provider = _provider()
    captured = {}

    def _fake_request(method, url, json, headers, auth, timeout):
        captured["method"] = method
        captured["url"] = url
        captured["json"] = json
        return _FakeResponse(204, {})

    monkeypatch.setattr("integrations.jira.jira_provider.requests.request", _fake_request)

    provider.add_issues_to_sprint(sprint_id=21, issue_keys=["HE-1", "HE-2"])

    assert captured["method"].lower() == "post"
    assert captured["url"].endswith("/rest/agile/1.0/sprint/21/issue")
    assert captured["json"]["issues"] == ["HE-1", "HE-2"]


def test_create_issue_retries_without_custom_fields_on_screen_error(monkeypatch):
    provider = _provider()
    captured_payloads: list[dict] = []

    def _fake_post(url, json, headers, auth, timeout):
        captured_payloads.append(json)
        if len(captured_payloads) == 1:
            return _FakeResponse(
                400,
                {
                    "errorMessages": [],
                    "errors": {
                        "customfield_10071": "Field 'customfield_10071' cannot be set. It is not on the appropriate screen, or unknown.",
                    },
                },
            )
        return _FakeResponse(201, {"key": "HE-900"})

    monkeypatch.setattr("integrations.jira.jira_provider.requests.post", _fake_post)

    result = provider.create_issue(
        summary="Story summary",
        description="Story description",
        custom_fields={"customfield_10071": "Persona", "customfield_10072": "Journey"},
    )

    assert result.issue_key == "HE-900"
    assert len(captured_payloads) == 2
    assert "customfield_10071" in captured_payloads[0]["fields"]
    assert "customfield_10071" not in captured_payloads[1]["fields"]
    assert "customfield_10072" not in captured_payloads[1]["fields"]


def test_create_issue_fallback_works_with_single_retry_budget(monkeypatch):
    provider = _provider()
    provider.max_retries = 1
    captured_payloads: list[dict] = []

    def _fake_post(url, json, headers, auth, timeout):
        captured_payloads.append(json)
        if len(captured_payloads) == 1:
            return _FakeResponse(
                400,
                {
                    "errorMessages": [],
                    "errors": {
                        "customfield_10075": "Field 'customfield_10075' cannot be set. It is not on the appropriate screen, or unknown.",
                    },
                },
            )
        return _FakeResponse(201, {"key": "HE-901"})

    monkeypatch.setattr("integrations.jira.jira_provider.requests.post", _fake_post)

    result = provider.create_issue(
        summary="Story summary",
        description="Story description",
        custom_fields={"customfield_10075": "run-xyz"},
    )

    assert result.issue_key == "HE-901"
    assert len(captured_payloads) == 2
    assert "customfield_10075" in captured_payloads[0]["fields"]
    assert "customfield_10075" not in captured_payloads[1]["fields"]


def test_create_sprint_board_not_found(monkeypatch):
    provider = _provider()

    def _fake_request(method, url, json, headers, auth, timeout):
        return _FakeResponse(404, {"errorMessages": ["board does not exist"]})

    monkeypatch.setattr("integrations.jira.jira_provider.requests.request", _fake_request)

    with pytest.raises(JiraSyncError) as exc:
        provider.create_sprint(board_id=999, name="Sprint Missing")

    assert exc.value.code == "JIRA_BOARD_NOT_FOUND"
