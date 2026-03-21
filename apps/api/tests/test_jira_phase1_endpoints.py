from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import integrations.jira.jira_sync_service as jira_sync_service

# Add apps/api to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from fastapi.testclient import TestClient

from db.session import get_db
from integrations.jira.jira_contracts import JiraDryRunResult, JiraPlanItem, JiraPullRequestOptions, JiraSyncError
from integrations.jira.jira_sync_service import JiraSyncService
from main import app


class _FakeQuery:
    def __init__(self, rows):
        self._rows = list(rows)
        self._limit = None

    def filter(self, *_args, **_kwargs):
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
