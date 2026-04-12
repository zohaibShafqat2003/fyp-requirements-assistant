from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import integrations.jira.jira_sync_service as jira_sync_service

# Add apps/api to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from fastapi.testclient import TestClient

from db.session import get_db
from integrations.jira.jira_contracts import (
    JiraCreatedEpic,
    JiraCreatedIssue,
    JiraCreatedSprint,
    JiraDryRunResult,
    JiraPlanItem,
    JiraPullRequestOptions,
    JiraPullResult,
    JiraSyncError,
)
from integrations.jira.jira_sync_service import JiraSyncService
from main import app


class _FakeQuery:
    def __init__(self, rows):
        self._rows = list(rows)
        self._limit = None

    def filter(self, *_args, **_kwargs):
        for criterion in _args:
            left = getattr(criterion, "left", None)
            right = getattr(criterion, "right", None)
            key = getattr(left, "key", None)
            if key is None:
                continue
            if hasattr(right, "value"):
                value = right.value
            elif str(right).upper() == "NULL":
                value = None
            else:
                continue
            self._rows = [
                row
                for row in self._rows
                if not hasattr(row, key) or getattr(row, key) == value
            ]
        return self

    def order_by(self, *_args, **_kwargs):
        self._rows = sorted(self._rows, key=lambda x: getattr(x, "story_id", ""))
        return self

    def limit(self, n: int):
        self._limit = n
        return self

    def all(self):
        rows = self._rows
        if self._limit is not None:
            rows = rows[: self._limit]
        return rows

    def first(self):
        rows = self.all()
        return rows[0] if rows else None


class _FakeDB:
    def __init__(self, run, artifacts, stories):
        self._run = run
        self._artifacts = artifacts
        self._stories = stories

    def get(self, _model, _run_id):
        return self._run

    def query(self, model):
        name = getattr(model, "__name__", "")
        if name == "ArtifactDB":
            return _FakeQuery(self._artifacts)
        if name == "StoryDB":
            return _FakeQuery(self._stories)
        return _FakeQuery([])


def test_jira_dry_run_endpoint_success(monkeypatch):
    client = TestClient(app)

    def _fake_get_db():
        yield object()

    app.dependency_overrides[get_db] = _fake_get_db

    def _fake_dry_run(self, *, db, run_id: str, options: JiraPullRequestOptions):
        return JiraDryRunResult(
            run_id=run_id,
            project_key="HE",
            eligible=True,
            create_count=1,
            skip_count=0,
            items=[
                JiraPlanItem(
                    story_id="story-001",
                    summary="Example",
                    external_sync_key=f"{run_id}:story-001",
                    action="create",
                )
            ],
        )

    monkeypatch.setattr(JiraSyncService, "dry_run", _fake_dry_run)

    resp = client.post(
        "/integrations/jira/dry-run/run-123",
        headers={"X-User-Role": "admin"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["ok"] is True
    assert body["data"]["run_id"] == "run-123"
    assert body["data"]["create_count"] == 1

    app.dependency_overrides.clear()


def test_jira_pull_endpoint_returns_envelope_error(monkeypatch):
    client = TestClient(app)

    def _fake_get_db():
        yield object()

    app.dependency_overrides[get_db] = _fake_get_db

    def _fake_pull(self, *, db, run_id: str, options: JiraPullRequestOptions):
        raise JiraSyncError(
            code="RUN_NOT_EXPORT_ELIGIBLE",
            message="Run status is not export-eligible.",
            details={"run_id": run_id},
        )

    monkeypatch.setattr(JiraSyncService, "pull", _fake_pull)

    resp = client.post(
        "/integrations/jira/pull/run-123",
        headers={"X-User-Role": "admin"},
    )
    assert resp.status_code == 409
    body = resp.json()
    assert body["ok"] is False
    assert body["error"]["code"] == "RUN_NOT_EXPORT_ELIGIBLE"

    app.dependency_overrides.clear()


def test_jira_service_dry_run_is_deterministic_order():
    run = SimpleNamespace(status="persisted_storage")
    artifacts = [SimpleNamespace(kind="stories_md")]
    stories = [
        SimpleNamespace(
            story_id="story-010",
            title="Second",
            objective="Obj",
            story="As a user",
            ac=["AC2"],
            persona="Nurse",
            journey="Admit",
            deleted_at=None,
        ),
        SimpleNamespace(
            story_id="story-001",
            title="First",
            objective="Obj",
            story="As a user",
            ac=["AC1"],
            persona="Nurse",
            journey="Admit",
            deleted_at=None,
        ),
    ]

    db = _FakeDB(run=run, artifacts=artifacts, stories=stories)
    provider = SimpleNamespace(project_key="HE", validate_config=lambda: None)

    service = JiraSyncService(provider=provider)
    result = service.dry_run(
        db=db,
        run_id="run-xyz",
        options=JiraPullRequestOptions(),
    )

    assert result.items[0].story_id == "story-001"
    assert result.items[1].story_id == "story-010"
    assert result.items[0].external_sync_key == "run-xyz:story-001"


def test_jira_service_blocks_second_pull_for_same_run(monkeypatch):
    monkeypatch.setenv("JIRA_ALLOW_REPEAT_PULLS", "0")

    run = SimpleNamespace(status="persisted_storage")
    # Existing pull report artifact should trigger one-time guard
    artifacts = [SimpleNamespace(kind="jira_pull_report_json")]
    stories = [
        SimpleNamespace(
            story_id="story-001",
            title="First",
            objective="Obj",
            story="As a user",
            ac=["AC1"],
            persona="Nurse",
            journey="Admit",
            deleted_at=None,
        )
    ]

    db = _FakeDB(run=run, artifacts=artifacts, stories=stories)
    provider = SimpleNamespace(project_key="HE", validate_config=lambda: None)
    service = JiraSyncService(provider=provider)

    try:
        service.pull(db=db, run_id="run-xyz", options=JiraPullRequestOptions())
    except JiraSyncError as exc:
        assert exc.code == "JIRA_PULL_ALREADY_COMPLETED"
    else:
        raise AssertionError("Expected JiraSyncError for duplicate pull")


def test_jira_service_dry_run_falls_back_to_stories_json(monkeypatch):
    run = SimpleNamespace(status="persisted_storage")
    artifacts = [
        SimpleNamespace(kind="stories_md"),
        SimpleNamespace(kind="stories_json", storage_key="run-xyz/stories.json"),
    ]
    stories = []

    db = _FakeDB(run=run, artifacts=artifacts, stories=stories)
    provider = SimpleNamespace(project_key="HE", validate_config=lambda: None)
    service = JiraSyncService(provider=provider)

    monkeypatch.setattr(
        service,
        "_get_stories_from_artifact",
        lambda **kwargs: [
            SimpleNamespace(
                story_id="story-001",
                title="Recovered Story",
                objective="Obj",
                story="As a user",
                ac=["AC1"],
                persona="Nurse",
                journey="Admit",
            )
        ],
    )

    result = service.dry_run(
        db=db,
        run_id="run-xyz",
        options=JiraPullRequestOptions(),
    )

    assert result.create_count == 1
    assert result.items[0].story_id == "story-001"
    assert result.items[0].external_sync_key == "run-xyz:story-001"


def test_jira_service_dry_run_includes_planning_preview_fields():
    run = SimpleNamespace(status="persisted_storage")
    artifacts = [SimpleNamespace(kind="stories_md")]
    stories = [
        SimpleNamespace(
            story_id="story-001",
            title="Auth setup",
            objective="Secure access",
            story="must setup auth",
            ac=["AC1"],
            persona="Nurse",
            journey="Admission",
            deleted_at=None,
        ),
        SimpleNamespace(
            story_id="story-002",
            title="Audit",
            objective="Traceability",
            story="foundation logging",
            ac=["AC2"],
            persona="Admin",
            journey="Compliance",
            deleted_at=None,
        ),
    ]

    db = _FakeDB(run=run, artifacts=artifacts, stories=stories)
    provider = SimpleNamespace(project_key="HE", validate_config=lambda: None)
    service = JiraSyncService(provider=provider)

    result = service.dry_run(
        db=db,
        run_id="run-xyz",
        options=JiraPullRequestOptions(
            workflow="scrum",
            enable_epic_creation=True,
            enable_sprint_creation=True,
            epic_count_target=2,
            sprint_count_target=2,
        ),
    )

    assert len(result.proposed_epics) == 2
    assert len(result.proposed_sprints) == 1
    assert len(result.assignment_preview) == 2
    assert result.planning_summary is not None
    assert result.planning_summary.get("deterministic") is True


def test_jira_service_dry_run_applies_pilot_tuned_targets(monkeypatch):
    run = SimpleNamespace(status="persisted_storage")
    artifacts = [SimpleNamespace(kind="stories_md")]
    stories = [
        SimpleNamespace(
            story_id=f"story-{idx:03d}",
            title=f"Story {idx}",
            objective="Obj",
            story="As a user",
            ac=["AC"],
            persona="Nurse",
            journey="Admit",
            deleted_at=None,
        )
        for idx in range(1, 7)
    ]

    monkeypatch.setenv("JIRA_PILOT_EPIC_COUNT_TARGET", "2")
    monkeypatch.setenv("JIRA_PILOT_SPRINT_COUNT_TARGET", "1")

    db = _FakeDB(run=run, artifacts=artifacts, stories=stories)
    provider = SimpleNamespace(project_key="HE", validate_config=lambda: None)
    service = JiraSyncService(provider=provider)

    result = service.dry_run(
        db=db,
        run_id="run-xyz",
        options=JiraPullRequestOptions(),
    )

    assert result.planning_summary is not None
    assert result.planning_summary.get("epic_count_target") == 2
    assert result.planning_summary.get("sprint_count_target") == 1


def test_jira_pull_endpoint_forbidden_without_role_header():
    client = TestClient(app)

    def _fake_get_db():
        yield object()

    app.dependency_overrides[get_db] = _fake_get_db

    resp = client.post("/integrations/jira/pull/run-123")
    assert resp.status_code == 403
    body = resp.json()
    assert body["ok"] is False
    assert body["error"]["code"] == "JIRA_FORBIDDEN"

    app.dependency_overrides.clear()


def test_build_custom_fields_maps_story_metadata(monkeypatch):
    monkeypatch.setenv("JIRA_CF_ACCEPTANCE_CRITERIA", "customfield_10001")
    monkeypatch.setenv("JIRA_CF_PERSONA", "customfield_10002")
    monkeypatch.setenv("JIRA_CF_JOURNEY", "customfield_10003")
    monkeypatch.setenv("JIRA_CF_OBJECTIVE", "customfield_10004")
    monkeypatch.setenv("JIRA_CF_RUN_ID", "customfield_10005")
    monkeypatch.setenv("JIRA_CF_STORY_ID", "customfield_10006")
    monkeypatch.setenv("JIRA_CF_EXTERNAL_SYNC_KEY", "customfield_10007")

    story = SimpleNamespace(
        story_id="story-001",
        objective="Improve uptime",
        ac=["Has complete history", "Restrict by role"],
        persona="Biomedical Engineer",
        journey="Maintenance",
    )

    fields = jira_sync_service._build_custom_fields(
        run_id="run-xyz",
        story=story,
        external_sync_key="run-xyz:story-001",
    )

    assert fields["customfield_10001"].startswith("1. Has complete history")
    assert fields["customfield_10002"] == "Biomedical Engineer"
    assert fields["customfield_10003"] == "Maintenance"
    assert fields["customfield_10004"] == "Improve uptime"
    assert fields["customfield_10005"] == "run-xyz"
    assert fields["customfield_10006"] == "story-001"
    assert fields["customfield_10007"] == "run-xyz:story-001"


def test_jira_service_allows_repeat_pull_when_flag_enabled(monkeypatch):
    run = SimpleNamespace(status="persisted_storage")
    artifacts = [SimpleNamespace(kind="jira_pull_report_json")]
    stories = []
    db = _FakeDB(run=run, artifacts=artifacts, stories=stories)
    provider = SimpleNamespace(project_key="HE", validate_config=lambda: None)
    service = JiraSyncService(provider=provider)

    monkeypatch.setenv("JIRA_ALLOW_REPEAT_PULLS", "1")

    # Should not raise when bypass flag is enabled.
    service._assert_not_already_pulled(db=db, run_id="run-xyz")


def test_jira_pull_story_only_path_when_automation_flags_off(monkeypatch):
    class _Provider:
        def __init__(self):
            self.project_key = "HE"
            self.epic_calls = 0
            self.sprint_calls = 0

        def validate_config(self):
            return None

        def create_issue(self, **kwargs):
            story_id = kwargs["summary"].split()[-1]
            return SimpleNamespace(issue_key=f"HE-{story_id}", issue_url=f"https://jira/browse/HE-{story_id}")

        def create_epic(self, **kwargs):
            self.epic_calls += 1
            return SimpleNamespace(issue_key="HE-EPIC-1", issue_url="https://jira/browse/HE-EPIC-1")

        def assign_story_to_epic(self, **kwargs):
            self.epic_calls += 1

        def create_sprint(self, **kwargs):
            self.sprint_calls += 1
            return SimpleNamespace(sprint_id=1, name="Sprint 1", board_id=34)

        def add_issues_to_sprint(self, **kwargs):
            self.sprint_calls += 1

    run = SimpleNamespace(status="persisted_storage")
    artifacts = [SimpleNamespace(kind="stories_md")]
    stories = [
        SimpleNamespace(
            story_id="001",
            title="Story 001",
            objective="Obj",
            story="As a user",
            ac=["AC1"],
            persona="Nurse",
            journey="Admit",
            deleted_at=None,
        ),
        SimpleNamespace(
            story_id="002",
            title="Story 002",
            objective="Obj",
            story="As a user",
            ac=["AC2"],
            persona="Nurse",
            journey="Admit",
            deleted_at=None,
        ),
    ]

    monkeypatch.setenv("JIRA_ENABLE_EPIC_AUTOMATION", "0")
    monkeypatch.setenv("JIRA_ENABLE_SPRINT_AUTOMATION", "0")

    db = _FakeDB(run=run, artifacts=artifacts, stories=stories)
    provider = _Provider()
    service = JiraSyncService(provider=provider)
    monkeypatch.setattr(service, "_persist_pull_artifacts", lambda **kwargs: None)

    result = service.pull(
        db=db,
        run_id="run-legacy",
        options=JiraPullRequestOptions(enable_epic_creation=True, enable_sprint_creation=True, board_id=34),
    )

    assert result.created_count == 2
    assert result.failed_count == 0
    assert result.created_epics == []
    assert result.created_sprints == []
    assert all(item["status"] == "story_created" for item in result.story_assignments)
    assert provider.epic_calls == 0
    assert provider.sprint_calls == 0


def test_jira_pull_custom_fields_only_for_simple_workflow(monkeypatch):
    class _Provider:
        def __init__(self):
            self.project_key = "HE"
            self.custom_fields_seen: list[dict | None] = []

        def validate_config(self):
            return None

        def create_issue(self, **kwargs):
            self.custom_fields_seen.append(kwargs.get("custom_fields"))
            return SimpleNamespace(issue_key="HE-1", issue_url="https://jira/browse/HE-1")

    run = SimpleNamespace(status="persisted_storage")
    artifacts = [SimpleNamespace(kind="stories_md")]
    stories = [
        SimpleNamespace(
            story_id="001",
            title="Story 001",
            objective="Obj",
            story="As a user",
            ac=["AC1"],
            persona="Nurse",
            journey="Admit",
            deleted_at=None,
        )
    ]

    monkeypatch.setenv("JIRA_ENABLE_EPIC_AUTOMATION", "0")
    monkeypatch.setenv("JIRA_ENABLE_SPRINT_AUTOMATION", "0")

    db = _FakeDB(run=run, artifacts=artifacts, stories=stories)
    provider = _Provider()
    service = JiraSyncService(provider=provider)
    monkeypatch.setattr(service, "_persist_pull_artifacts", lambda **kwargs: None)

    service.pull(
        db=db,
        run_id="run-simple",
        options=JiraPullRequestOptions(workflow="simple"),
    )
    assert provider.custom_fields_seen
    assert isinstance(provider.custom_fields_seen[0], dict)
    assert len(provider.custom_fields_seen[0]) > 0

    provider.custom_fields_seen.clear()
    service.pull(
        db=db,
        run_id="run-scrum",
        options=JiraPullRequestOptions(workflow="scrum"),
    )
    assert provider.custom_fields_seen
    assert provider.custom_fields_seen[0] is None

    provider.custom_fields_seen.clear()
    service.pull(
        db=db,
        run_id="run-kanban",
        options=JiraPullRequestOptions(workflow="kanban"),
    )
    assert provider.custom_fields_seen
    assert provider.custom_fields_seen[0] is None


def test_jira_pull_epic_and_sprint_orchestration_success(monkeypatch):
    class _Provider:
        def __init__(self):
            self.project_key = "HE"
            self.issue_idx = 100
            self.epic_assign_calls = 0
            self.sprint_assign_calls = 0

        def validate_config(self):
            return None

        def create_issue(self, **kwargs):
            self.issue_idx += 1
            return SimpleNamespace(issue_key=f"HE-{self.issue_idx}", issue_url=f"https://jira/browse/HE-{self.issue_idx}")

        def create_epic(self, **kwargs):
            return SimpleNamespace(issue_key="HE-EPIC-1", issue_url="https://jira/browse/HE-EPIC-1")

        def assign_story_to_epic(self, **kwargs):
            self.epic_assign_calls += 1

        def create_sprint(self, **kwargs):
            return SimpleNamespace(sprint_id=301, name=kwargs.get("name", "Sprint 1"), board_id=34)

        def get_board_type(self, **kwargs):
            return "scrum"

        def add_issues_to_sprint(self, **kwargs):
            self.sprint_assign_calls += 1

    run = SimpleNamespace(status="persisted_storage")
    artifacts = [SimpleNamespace(kind="stories_md")]
    stories = [
        SimpleNamespace(
            story_id="story-001",
            title="Auth setup",
            objective="Secure access",
            story="must setup auth",
            ac=["AC1"],
            persona="Nurse",
            journey="Admission",
            deleted_at=None,
        ),
        SimpleNamespace(
            story_id="story-002",
            title="Audit",
            objective="Traceability",
            story="foundation logging",
            ac=["AC2"],
            persona="Admin",
            journey="Compliance",
            deleted_at=None,
        ),
    ]

    monkeypatch.setenv("JIRA_ENABLE_EPIC_AUTOMATION", "1")
    monkeypatch.setenv("JIRA_ENABLE_SPRINT_AUTOMATION", "1")
    monkeypatch.delenv("JIRA_EPIC_PILOT_PROJECT_KEYS", raising=False)
    monkeypatch.delenv("JIRA_SPRINT_PILOT_BOARD_IDS", raising=False)

    db = _FakeDB(run=run, artifacts=artifacts, stories=stories)
    provider = _Provider()
    service = JiraSyncService(provider=provider)
    monkeypatch.setattr(service, "_persist_pull_artifacts", lambda **kwargs: None)

    result = service.pull(
        db=db,
        run_id="run-phase3",
        options=JiraPullRequestOptions(
            enable_epic_creation=True,
            enable_sprint_creation=True,
            board_id=34,
            epic_count_target=1,
            sprint_count_target=1,
        ),
    )

    assert result.created_count == 2
    assert result.failed_count == 0
    assert len(result.created_epics) == 1
    assert len(result.created_sprints) == 1
    assert provider.epic_assign_calls == 2
    assert provider.sprint_assign_calls == 1
    assert all(item["status"] in {"epic_and_sprint_assigned", "sprint_assigned"} for item in result.story_assignments)


def test_jira_pull_partial_success_when_epic_creation_fails(monkeypatch):
    class _Provider:
        def __init__(self):
            self.project_key = "HE"

        def validate_config(self):
            return None

        def create_issue(self, **kwargs):
            story_id = kwargs["summary"].split()[-1]
            return SimpleNamespace(issue_key=f"HE-{story_id}", issue_url=f"https://jira/browse/HE-{story_id}")

        def create_epic(self, **kwargs):
            raise JiraSyncError(code="JIRA_EPIC_CREATE_FAILED", message="epic failed", details={})

        def assign_story_to_epic(self, **kwargs):
            raise AssertionError("Should not be called when epic creation fails")

    run = SimpleNamespace(status="persisted_storage")
    artifacts = [SimpleNamespace(kind="stories_md")]
    stories = [
        SimpleNamespace(
            story_id="001",
            title="Story 001",
            objective="Obj",
            story="As a user",
            ac=["AC1"],
            persona="Nurse",
            journey="Admit",
            deleted_at=None,
        )
    ]

    monkeypatch.setenv("JIRA_ENABLE_EPIC_AUTOMATION", "1")
    monkeypatch.setenv("JIRA_ENABLE_SPRINT_AUTOMATION", "0")
    monkeypatch.delenv("JIRA_EPIC_PILOT_PROJECT_KEYS", raising=False)

    db = _FakeDB(run=run, artifacts=artifacts, stories=stories)
    service = JiraSyncService(provider=_Provider())
    monkeypatch.setattr(service, "_persist_pull_artifacts", lambda **kwargs: None)

    result = service.pull(
        db=db,
        run_id="run-partial",
        options=JiraPullRequestOptions(enable_epic_creation=True, epic_count_target=1),
    )

    assert result.created_count == 1
    assert result.failed_count >= 1
    assert any(f.get("scope") == "epic_create" for f in result.failures)
    assert any(a.get("status") == "skipped" for a in result.story_assignments)


def test_jira_pull_sprint_enabled_without_board_id_reports_failure(monkeypatch):
    class _Provider:
        def __init__(self):
            self.project_key = "HE"
            self.create_sprint_called = False

        def validate_config(self):
            return None

        def create_issue(self, **kwargs):
            return SimpleNamespace(issue_key="HE-1", issue_url="https://jira/browse/HE-1")

        def create_sprint(self, **kwargs):
            self.create_sprint_called = True
            return SimpleNamespace(sprint_id=1, name="Sprint 1", board_id=34)

        def add_issues_to_sprint(self, **kwargs):
            self.create_sprint_called = True

    run = SimpleNamespace(status="persisted_storage")
    artifacts = [SimpleNamespace(kind="stories_md")]
    stories = [
        SimpleNamespace(
            story_id="story-001",
            title="Story 001",
            objective="Obj",
            story="As a user",
            ac=["AC1"],
            persona="Nurse",
            journey="Admit",
            deleted_at=None,
        )
    ]

    monkeypatch.setenv("JIRA_ENABLE_SPRINT_AUTOMATION", "1")
    monkeypatch.delenv("JIRA_DEFAULT_BOARD_ID", raising=False)
    monkeypatch.delenv("JIRA_SPRINT_PILOT_BOARD_IDS", raising=False)

    db = _FakeDB(run=run, artifacts=artifacts, stories=stories)
    provider = _Provider()
    service = JiraSyncService(provider=provider)
    monkeypatch.setattr(service, "_persist_pull_artifacts", lambda **kwargs: None)

    result = service.pull(
        db=db,
        run_id="run-no-board",
        options=JiraPullRequestOptions(enable_sprint_creation=True, board_id=None),
    )

    assert result.created_count == 1
    assert any(f.get("code") == "JIRA_BOARD_ID_REQUIRED" for f in result.failures)
    assert provider.create_sprint_called is False


def test_jira_pull_epic_rollout_guard_blocks_non_allowlisted_project(monkeypatch):
    class _Provider:
        def __init__(self):
            self.project_key = "HE"

        def validate_config(self):
            return None

        def create_issue(self, **kwargs):
            return SimpleNamespace(issue_key="HE-1", issue_url="https://jira/browse/HE-1")

        def create_epic(self, **kwargs):
            raise AssertionError("create_epic should be blocked by rollout guard")

    run = SimpleNamespace(status="persisted_storage")
    artifacts = [SimpleNamespace(kind="stories_md")]
    stories = [
        SimpleNamespace(
            story_id="story-001",
            title="Story 001",
            objective="Obj",
            story="As a user",
            ac=["AC1"],
            persona="Nurse",
            journey="Admit",
            deleted_at=None,
        )
    ]

    monkeypatch.setenv("JIRA_ENABLE_EPIC_AUTOMATION", "1")
    monkeypatch.setenv("JIRA_EPIC_PILOT_PROJECT_KEYS", "FYP")

    db = _FakeDB(run=run, artifacts=artifacts, stories=stories)
    service = JiraSyncService(provider=_Provider())
    monkeypatch.setattr(service, "_persist_pull_artifacts", lambda **kwargs: None)

    result = service.pull(
        db=db,
        run_id="run-pilot-guard",
        options=JiraPullRequestOptions(enable_epic_creation=True),
    )

    assert result.created_count == 1
    assert any(f.get("code") == "JIRA_EPIC_PILOT_PROJECT_NOT_ALLOWED" for f in result.failures)
    assert result.created_epics == []


def test_jira_pull_sprint_rollout_guard_blocks_non_allowlisted_board(monkeypatch):
    class _Provider:
        def __init__(self):
            self.project_key = "HE"

        def validate_config(self):
            return None

        def create_issue(self, **kwargs):
            return SimpleNamespace(issue_key="HE-1", issue_url="https://jira/browse/HE-1")

        def create_sprint(self, **kwargs):
            raise AssertionError("create_sprint should be blocked by rollout guard")

    run = SimpleNamespace(status="persisted_storage")
    artifacts = [SimpleNamespace(kind="stories_md")]
    stories = [
        SimpleNamespace(
            story_id="story-001",
            title="Story 001",
            objective="Obj",
            story="As a user",
            ac=["AC1"],
            persona="Nurse",
            journey="Admit",
            deleted_at=None,
        )
    ]

    monkeypatch.setenv("JIRA_ENABLE_SPRINT_AUTOMATION", "1")
    monkeypatch.setenv("JIRA_SPRINT_PILOT_BOARD_IDS", "34")

    db = _FakeDB(run=run, artifacts=artifacts, stories=stories)
    service = JiraSyncService(provider=_Provider())
    monkeypatch.setattr(service, "_persist_pull_artifacts", lambda **kwargs: None)

    result = service.pull(
        db=db,
        run_id="run-board-guard",
        options=JiraPullRequestOptions(enable_sprint_creation=True, board_id=55),
    )

    assert result.created_count == 1
    assert any(f.get("code") == "JIRA_SPRINT_PILOT_BOARD_NOT_ALLOWED" for f in result.failures)
    assert result.created_sprints == []


def test_jira_pull_sprint_board_type_mismatch_blocks_sprint_ops(monkeypatch):
    class _Provider:
        def __init__(self):
            self.project_key = "HE"
            self.create_sprint_called = False

        def validate_config(self):
            return None

        def create_issue(self, **kwargs):
            return SimpleNamespace(issue_key="HE-1", issue_url="https://jira/browse/HE-1")

        def get_board_type(self, **kwargs):
            return "kanban"

        def create_sprint(self, **kwargs):
            self.create_sprint_called = True
            return SimpleNamespace(sprint_id=1, name="Sprint 1", board_id=34)

        def add_issues_to_sprint(self, **kwargs):
            self.create_sprint_called = True

    run = SimpleNamespace(status="persisted_storage")
    artifacts = [SimpleNamespace(kind="stories_md")]
    stories = [
        SimpleNamespace(
            story_id="story-001",
            title="Story 001",
            objective="Obj",
            story="As a user",
            ac=["AC1"],
            persona="Nurse",
            journey="Admit",
            deleted_at=None,
        )
    ]

    monkeypatch.setenv("JIRA_ENABLE_SPRINT_AUTOMATION", "1")

    db = _FakeDB(run=run, artifacts=artifacts, stories=stories)
    provider = _Provider()
    service = JiraSyncService(provider=provider)
    monkeypatch.setattr(service, "_persist_pull_artifacts", lambda **kwargs: None)

    result = service.pull(
        db=db,
        run_id="run-board-type-mismatch",
        options=JiraPullRequestOptions(enable_sprint_creation=True, board_id=34),
    )

    assert result.created_count == 1
    assert any(f.get("code") == "JIRA_BOARD_TYPE_MISMATCH" for f in result.failures)
    assert provider.create_sprint_called is False


def test_build_custom_fields_uses_default_keys_when_env_missing(monkeypatch):
    for key in [
        "JIRA_CF_ACCEPTANCE_CRITERIA",
        "JIRA_CF_PERSONA",
        "JIRA_CF_JOURNEY",
        "JIRA_CF_OBJECTIVE",
        "JIRA_CF_RUN_ID",
        "JIRA_CF_STORY_ID",
        "JIRA_CF_EXTERNAL_SYNC_KEY",
        "JIRA_CF_ARTIFACT_LINK",
        "JIRA_CF_RAG_EVIDENCE_IDS",
    ]:
        monkeypatch.delenv(key, raising=False)

    story = SimpleNamespace(
        story_id="story-001",
        objective="Improve uptime",
        ac=["Has complete history"],
        persona="Biomedical Engineer",
        journey="Maintenance",
    )

    fields = jira_sync_service._build_custom_fields(
        run_id="run-xyz",
        story=story,
        external_sync_key="run-xyz:story-001",
    )

    assert fields["customfield_10075"] == "run-xyz"
    assert fields["customfield_10076"] == "story-001"
    assert fields["customfield_10078"] == "run-xyz:story-001"


def test_jira_service_status_includes_planning_preview_artifact(monkeypatch):
    run = SimpleNamespace(status="persisted_storage")
    artifacts = [
        SimpleNamespace(kind="stories_md", storage_key="a", content_type="text/plain", bytes=1, sha256=None, created_at=None),
        SimpleNamespace(kind="jira_pull_report_json", storage_key="b", content_type="application/json", bytes=1, sha256=None, created_at=None),
        SimpleNamespace(kind="jira_issue_mapping_json", storage_key="c", content_type="application/json", bytes=1, sha256=None, created_at=None),
        SimpleNamespace(kind="jira_planning_preview_json", storage_key="d", content_type="application/json", bytes=1, sha256=None, created_at=None),
    ]

    db = _FakeDB(run=run, artifacts=artifacts, stories=[])
    provider = SimpleNamespace(project_key="HE", validate_config=lambda: None)
    service = JiraSyncService(provider=provider)

    by_kind = {artifact.kind: artifact for artifact in artifacts}
    monkeypatch.setattr(service, "_artifact_for_kind", lambda **kwargs: by_kind.get(kwargs["kind"]))

    result = service.get_pull_status(db=db, run_id="run-xyz")

    assert "jira_planning_preview" in result["artifacts"]


def test_persist_pull_artifacts_extended_phase4_schema(monkeypatch):
    captured = []

    def _capture_store_artifact_bytes(**kwargs):
        captured.append(kwargs)

    monkeypatch.setattr(jira_sync_service, "store_artifact_bytes", _capture_store_artifact_bytes)

    service = JiraSyncService(provider=SimpleNamespace(project_key="HE", validate_config=lambda: None))
    result = JiraPullResult(
        run_id="run-xyz",
        project_key="HE",
        created_count=1,
        failed_count=0,
        created=[
            JiraCreatedIssue(
                story_id="story-001",
                external_sync_key="run-xyz:story-001",
                issue_key="HE-101",
                issue_url="https://jira/browse/HE-101",
            )
        ],
        failures=[],
        created_epics=[
            JiraCreatedEpic(
                epic_key="HE-EPIC-1",
                epic_url="https://jira/browse/HE-EPIC-1",
                name="Pilot Epic",
            )
        ],
        created_sprints=[
            JiraCreatedSprint(
                sprint_id=301,
                name="Sprint 1",
                board_id=34,
            )
        ],
        story_assignments=[
            {
                "story_id": "story-001",
                "issue_key": "HE-101",
                "epic_id": "epic-01",
                "epic_key": "HE-EPIC-1",
                "sprint_id": "sprint-01",
                "created_sprint_id": 301,
                "status": "epic_and_sprint_assigned",
                "error": None,
            }
        ],
        planning_summary={"deterministic": True},
    )

    service._persist_pull_artifacts(
        db=object(),
        run_id="run-xyz",
        started_at=datetime.now(timezone.utc),
        finished_at=datetime.now(timezone.utc),
        result=result,
    )

    assert len(captured) == 3
    by_kind = {row["kind"]: row for row in captured}
    assert "jira_pull_report_json" in by_kind
    assert "jira_issue_mapping_json" in by_kind
    assert "jira_planning_preview_json" in by_kind

    report_payload = by_kind["jira_pull_report_json"]["data"].decode("utf-8")
    mapping_payload = by_kind["jira_issue_mapping_json"]["data"].decode("utf-8")
    planning_payload = by_kind["jira_planning_preview_json"]["data"].decode("utf-8")

    assert "epics_created" in report_payload
    assert "sprints_created" in report_payload
    assert "assignments" in report_payload
    assert "epic_key" in mapping_payload
    assert "created_sprint_id" in mapping_payload
    assert "story_assignments" in planning_payload
