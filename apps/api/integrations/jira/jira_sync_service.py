from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import requests
from sqlalchemy.orm import Session as DBSession

from db.models import ArtifactDB, RunDB, StoryDB
from observability.metrics import MetricNames, metrics
from orchestrator.artifacts import store_artifact_bytes
from storage.supabase import SupabaseStorage

from .jira_contracts import (
    JiraAssignmentPreview,
    JiraCreatedEpic,
    JiraCreatedIssue,
    JiraCreatedSprint,
    JiraDryRunResult,
    JiraPlanItem,
    JiraProposedEpic,
    JiraProposedSprint,
    JiraPullRequestOptions,
    JiraPullResult,
    JiraSyncError,
)
from .jira_planning import build_planning_preview
from .jira_provider import JiraProvider


EXPORT_ELIGIBLE_STATUSES = {
    "persisted_storage",
    "completed_with_storage_errors",
    "completed",
    "done",
}

JIRA_PULL_REPORT_KIND = "jira_pull_report_json"
JIRA_ISSUE_MAPPING_KIND = "jira_issue_mapping_json"
JIRA_PLANNING_PREVIEW_KIND = "jira_planning_preview_json"

# Pilot fallback mapping for team-fyp Jira instance.
# Env variables still take precedence when provided.
DEFAULT_JIRA_CUSTOM_FIELDS = {
    "JIRA_CF_ACCEPTANCE_CRITERIA": "customfield_10074",
    "JIRA_CF_PERSONA": "customfield_10071",
    "JIRA_CF_JOURNEY": "customfield_10072",
    "JIRA_CF_OBJECTIVE": "customfield_10077",
    "JIRA_CF_RUN_ID": "customfield_10075",
    "JIRA_CF_STORY_ID": "customfield_10076",
    "JIRA_CF_EXTERNAL_SYNC_KEY": "customfield_10078",
    "JIRA_CF_ARTIFACT_LINK": "customfield_10073",
    "JIRA_CF_RAG_EVIDENCE_IDS": "customfield_10079",
}

PULL_EVENT_METRIC = MetricNames.JIRA_PULL_EVENTS_TOTAL
PULL_LATENCY_METRIC = MetricNames.JIRA_PULL_DURATION_MS
PLANNING_LATENCY_METRIC = MetricNames.JIRA_PLANNING_DURATION_MS
EPICS_CREATED_METRIC = MetricNames.JIRA_EPICS_CREATED_TOTAL
SPRINTS_CREATED_METRIC = MetricNames.JIRA_SPRINTS_CREATED_TOTAL
STORY_EPIC_ASSIGN_FAILED_METRIC = MetricNames.JIRA_STORY_EPIC_ASSIGN_FAILED_TOTAL
STORY_SPRINT_ASSIGN_FAILED_METRIC = MetricNames.JIRA_STORY_SPRINT_ASSIGN_FAILED_TOTAL


class JiraSyncService:
    def __init__(self, provider: JiraProvider | None = None):
        self.provider = provider or JiraProvider()
        self.storage = SupabaseStorage()

    def dry_run(self, *, db: DBSession, run_id: str, options: JiraPullRequestOptions) -> JiraDryRunResult:
        self._ensure_integration_enabled()
        options = _with_pilot_tuned_defaults(options)
        options = _normalize_options_by_workflow(options)
        provider = self._provider_for_options(options)
        provider.validate_config()
        run = self._get_run_or_raise(db=db, run_id=run_id)
        self._validate_export_eligibility(run)
        self._validate_required_artifacts(db=db, run_id=run_id)
        self._validate_policy_guard(db=db, run_id=run_id)

        stories = self._get_stories(db=db, run_id=run_id, limit=options.limit)
        items = [
            JiraPlanItem(
                story_id=s.story_id,
                summary=s.title,
                external_sync_key=f"{run_id}:{s.story_id}",
                action="create",
            )
            for s in stories
        ]

        planning_t0 = time.perf_counter()
        preview = build_planning_preview(stories=stories, options=options)
        planning_ms = (time.perf_counter() - planning_t0) * 1000.0
        metrics.histogram_observe(PLANNING_LATENCY_METRIC, planning_ms)

        return JiraDryRunResult(
            run_id=run_id,
            project_key=provider.project_key or "",
            eligible=True,
            create_count=len(items),
            skip_count=0,
            items=items,
            proposed_epics=[
                JiraProposedEpic(
                    epic_id=item.epic_id,
                    name=item.name,
                    story_ids=item.story_ids,
                    confidence=item.confidence,
                )
                for item in preview.proposed_epics
            ],
            proposed_sprints=[
                JiraProposedSprint(
                    sprint_id=item.sprint_id,
                    name=item.name,
                    story_ids=item.story_ids,
                    capacity=item.capacity,
                )
                for item in preview.proposed_sprints
            ],
            assignment_preview=[
                JiraAssignmentPreview(
                    story_id=item.story_id,
                    epic_id=item.epic_id,
                    sprint_id=item.sprint_id,
                )
                for item in preview.assignment_preview
            ],
            warnings=preview.warnings,
            planning_summary=preview.planning_summary,
        )

    def pull(self, *, db: DBSession, run_id: str, options: JiraPullRequestOptions) -> JiraPullResult:
        options = _with_pilot_tuned_defaults(options)
        options = _normalize_options_by_workflow(options)
        workflow = _resolve_workflow(options)
        started_at = datetime.now(timezone.utc)
        start_t = time.perf_counter()
        metrics.counter_inc(PULL_EVENT_METRIC, labels={"event": "pull_started"})

        try:
            self._assert_not_already_pulled(db=db, run_id=run_id)
            provider = self._provider_for_options(options)
            plan = self.dry_run(db=db, run_id=run_id, options=options)
            stories_by_id = {
                s.story_id: s
                for s in self._get_stories(db=db, run_id=run_id, limit=options.limit)
            }
            assignment_by_story = {item.story_id: item for item in plan.assignment_preview}

            created: list[JiraCreatedIssue] = []
            failures: list[dict[str, Any]] = []
            created_epics: list[JiraCreatedEpic] = []
            created_sprints: list[JiraCreatedSprint] = []
            story_assignments: list[dict[str, Any]] = []
            issue_key_by_story_id: dict[str, str] = {}
            epic_key_by_plan_id: dict[str, str] = {}
            sprint_id_by_plan_id: dict[str, int] = {}

            for item in plan.items:
                story = stories_by_id[item.story_id]
                try:
                    result = provider.create_issue(
                        summary=story.title,
                        description=_build_issue_description(
                            run_id=run_id,
                            story=story,
                            external_sync_key=item.external_sync_key,
                        ),
                        labels=_story_labels(story),
                        custom_fields=(
                            _build_custom_fields(
                                run_id=run_id,
                                story=story,
                                external_sync_key=item.external_sync_key,
                            )
                            if workflow == "simple"
                            else None
                        ),
                    )
                    created.append(
                        JiraCreatedIssue(
                            story_id=story.story_id,
                            external_sync_key=item.external_sync_key,
                            issue_key=result.issue_key,
                            issue_url=result.issue_url,
                        )
                    )
                    issue_key_by_story_id[story.story_id] = result.issue_key
                except JiraSyncError as exc:
                    failures.append(
                        {
                            "story_id": story.story_id,
                            "scope": "story_create",
                            "code": exc.code,
                            "message": exc.message,
                            "details": exc.details,
                        }
                    )

            epic_enabled = _is_epic_automation_enabled(options)
            if epic_enabled:
                try:
                    _assert_epic_pilot_project_allowed(project_key=provider.project_key)
                except JiraSyncError as exc:
                    failures.append(
                        {
                            "scope": "epic_rollout_guard",
                            "code": exc.code,
                            "message": exc.message,
                            "details": exc.details,
                        }
                    )
                    epic_enabled = False

            if epic_enabled:
                for planned_epic in plan.proposed_epics:
                    try:
                        epic_result = provider.create_epic(
                            summary=planned_epic.name,
                            description=_build_epic_description(run_id=run_id, planned_epic=planned_epic),
                            labels=["req-assistant", "epic"],
                            epic_name=planned_epic.name,
                        )
                        epic_key_by_plan_id[planned_epic.epic_id] = epic_result.issue_key
                        created_epics.append(
                            JiraCreatedEpic(
                                epic_key=epic_result.issue_key,
                                epic_url=epic_result.issue_url,
                                name=planned_epic.name,
                            )
                        )
                        metrics.counter_inc(EPICS_CREATED_METRIC)
                    except JiraSyncError as exc:
                        failures.append(
                            {
                                "scope": "epic_create",
                                "epic_id": planned_epic.epic_id,
                                "name": planned_epic.name,
                                "code": exc.code,
                                "message": exc.message,
                                "details": exc.details,
                            }
                        )

                for created_story in created:
                    assignment = assignment_by_story.get(created_story.story_id)
                    if assignment is None or not assignment.epic_id:
                        continue

                    epic_key = epic_key_by_plan_id.get(assignment.epic_id)
                    if not epic_key:
                        story_assignments.append(
                            {
                                "story_id": created_story.story_id,
                                "issue_key": created_story.issue_key,
                                "epic_id": assignment.epic_id,
                                "epic_key": None,
                                "sprint_id": assignment.sprint_id,
                                "status": "skipped",
                                "error": "epic_not_created",
                            }
                        )
                        continue

                    try:
                        provider.assign_story_to_epic(
                            issue_key=created_story.issue_key,
                            epic_key=epic_key,
                            epic_link_mode=options.epic_link_mode,
                        )
                        story_assignments.append(
                            {
                                "story_id": created_story.story_id,
                                "issue_key": created_story.issue_key,
                                "epic_id": assignment.epic_id,
                                "epic_key": epic_key,
                                "sprint_id": assignment.sprint_id,
                                "status": "epic_assigned",
                                "error": None,
                            }
                        )
                    except JiraSyncError as exc:
                        metrics.counter_inc(STORY_EPIC_ASSIGN_FAILED_METRIC)
                        failures.append(
                            {
                                "scope": "epic_assign",
                                "story_id": created_story.story_id,
                                "issue_key": created_story.issue_key,
                                "epic_id": assignment.epic_id,
                                "code": exc.code,
                                "message": exc.message,
                                "details": exc.details,
                            }
                        )
                        story_assignments.append(
                            {
                                "story_id": created_story.story_id,
                                "issue_key": created_story.issue_key,
                                "epic_id": assignment.epic_id,
                                "epic_key": epic_key,
                                "sprint_id": assignment.sprint_id,
                                "status": "error",
                                "error": {
                                    "code": exc.code,
                                    "message": exc.message,
                                },
                            }
                        )

            sprint_enabled = _is_sprint_automation_enabled(options)
            if sprint_enabled:
                try:
                    _assert_sprint_pilot_board_allowed(board_id=_resolve_board_id(options))
                except JiraSyncError as exc:
                    failures.append(
                        {
                            "scope": "sprint_rollout_guard",
                            "code": exc.code,
                            "message": exc.message,
                            "details": exc.details,
                        }
                    )
                    sprint_enabled = False

            if sprint_enabled:
                board_id = _resolve_board_id(options)
                if board_id is None:
                    failures.append(
                        {
                            "scope": "sprint_create",
                            "code": "JIRA_BOARD_ID_REQUIRED",
                            "message": "Sprint automation requires a board id.",
                            "details": {"board_id": options.board_id},
                        }
                    )
                else:
                    try:
                        board_type = provider.get_board_type(board_id=board_id)
                        if board_type != "scrum":
                            raise JiraSyncError(
                                code="JIRA_BOARD_TYPE_MISMATCH",
                                message="Sprint automation requires a Scrum board.",
                                details={"board_id": board_id, "board_type": board_type, "expected": "scrum"},
                            )
                    except JiraSyncError as exc:
                        failures.append(
                            {
                                "scope": "sprint_board_validation",
                                "code": exc.code,
                                "message": exc.message,
                                "details": exc.details,
                            }
                        )
                        sprint_enabled = False

                if sprint_enabled and board_id is not None:
                    for planned_sprint in plan.proposed_sprints:
                        try:
                            sprint_result = provider.create_sprint(
                                board_id=board_id,
                                name=planned_sprint.name,
                                goal=f"Run {run_id} planned sprint",
                            )
                            sprint_id_by_plan_id[planned_sprint.sprint_id] = sprint_result.sprint_id
                            created_sprints.append(
                                JiraCreatedSprint(
                                    sprint_id=sprint_result.sprint_id,
                                    name=sprint_result.name,
                                    board_id=sprint_result.board_id,
                                )
                            )
                            metrics.counter_inc(SPRINTS_CREATED_METRIC)
                        except JiraSyncError as exc:
                            failures.append(
                                {
                                    "scope": "sprint_create",
                                    "sprint_id": planned_sprint.sprint_id,
                                    "name": planned_sprint.name,
                                    "code": exc.code,
                                    "message": exc.message,
                                    "details": exc.details,
                                }
                            )

                    for planned_sprint in plan.proposed_sprints:
                        created_sprint_id = sprint_id_by_plan_id.get(planned_sprint.sprint_id)
                        if not created_sprint_id:
                            continue

                        issue_keys = [
                            issue_key_by_story_id.get(story_id, "")
                            for story_id in planned_sprint.story_ids
                        ]
                        issue_keys = [key for key in issue_keys if key]
                        if not issue_keys:
                            continue

                        try:
                            provider.add_issues_to_sprint(
                                sprint_id=created_sprint_id,
                                issue_keys=issue_keys,
                            )

                            assigned_story_ids = [
                                story_id
                                for story_id in planned_sprint.story_ids
                                if issue_key_by_story_id.get(story_id)
                            ]
                            for story_id in assigned_story_ids:
                                issue_key = issue_key_by_story_id.get(story_id, "")
                                assignment = assignment_by_story.get(story_id)
                                existing = next(
                                    (
                                        row
                                        for row in story_assignments
                                        if row.get("story_id") == story_id and row.get("issue_key") == issue_key
                                    ),
                                    None,
                                )
                                if existing:
                                    existing["sprint_id"] = planned_sprint.sprint_id
                                    existing["created_sprint_id"] = created_sprint_id
                                    if existing.get("status") == "epic_assigned":
                                        existing["status"] = "epic_and_sprint_assigned"
                                else:
                                    story_assignments.append(
                                        {
                                            "story_id": story_id,
                                            "issue_key": issue_key,
                                            "epic_id": assignment.epic_id if assignment else "",
                                            "epic_key": epic_key_by_plan_id.get(assignment.epic_id, "") if assignment else "",
                                            "sprint_id": planned_sprint.sprint_id,
                                            "created_sprint_id": created_sprint_id,
                                            "status": "sprint_assigned",
                                            "error": None,
                                        }
                                    )
                        except JiraSyncError as exc:
                            metrics.counter_inc(STORY_SPRINT_ASSIGN_FAILED_METRIC)
                            failures.append(
                                {
                                    "scope": "sprint_assign",
                                    "sprint_id": planned_sprint.sprint_id,
                                    "created_sprint_id": created_sprint_id,
                                    "code": exc.code,
                                    "message": exc.message,
                                    "details": exc.details,
                                }
                            )

            if not epic_enabled and not sprint_enabled:
                for created_story in created:
                    story_assignments.append(
                        {
                            "story_id": created_story.story_id,
                            "issue_key": created_story.issue_key,
                            "epic_id": "",
                            "epic_key": "",
                            "sprint_id": "",
                            "status": "story_created",
                            "error": None,
                        }
                    )

            if failures and not created:
                first = failures[0]
                raise JiraSyncError(
                    code=first["code"],
                    message=first["message"],
                    details=first.get("details", {}),
                )

            finished_at = datetime.now(timezone.utc)
            result = JiraPullResult(
                run_id=run_id,
                project_key=provider.project_key or "",
                created_count=len(created),
                failed_count=len(failures),
                created=created,
                failures=failures,
                created_epics=created_epics,
                created_sprints=created_sprints,
                story_assignments=story_assignments,
                planning_summary=plan.planning_summary,
            )
            self._persist_pull_artifacts(
                db=db,
                run_id=run_id,
                started_at=started_at,
                finished_at=finished_at,
                result=result,
            )
            metrics.counter_inc(PULL_EVENT_METRIC, labels={"event": "pull_completed"})
            return result
        except JiraSyncError:
            metrics.counter_inc(PULL_EVENT_METRIC, labels={"event": "pull_failed"})
            raise
        finally:
            elapsed_ms = (time.perf_counter() - start_t) * 1000.0
            metrics.histogram_observe(PULL_LATENCY_METRIC, elapsed_ms)

    def get_pull_status(self, *, db: DBSession, run_id: str) -> dict[str, Any]:
        run = self._get_run_or_raise(db=db, run_id=run_id)
        pull_report = self._artifact_for_kind(db=db, run_id=run_id, kind=JIRA_PULL_REPORT_KIND)
        issue_mapping = self._artifact_for_kind(db=db, run_id=run_id, kind=JIRA_ISSUE_MAPPING_KIND)
        planning_preview = self._artifact_for_kind(db=db, run_id=run_id, kind=JIRA_PLANNING_PREVIEW_KIND)
        stories_artifact = self._artifact_for_kind(db=db, run_id=run_id, kind="stories_md")

        blocked_reasons: list[str] = []
        if run.status not in EXPORT_ELIGIBLE_STATUSES:
            blocked_reasons.append("run_not_export_eligible")
        if stories_artifact is None:
            blocked_reasons.append("missing_stories_artifact")
        if pull_report is not None:
            blocked_reasons.append("already_pulled")

        return {
            "run_id": run_id,
            "eligible": run.status in EXPORT_ELIGIBLE_STATUSES,
            "already_pulled": pull_report is not None,
            "blocked_reasons": blocked_reasons,
            "artifacts": {
                "jira_pull_report": _artifact_meta(pull_report),
                "jira_issue_mapping": _artifact_meta(issue_mapping),
                "jira_planning_preview": _artifact_meta(planning_preview),
            },
        }

    def get_issue_mapping(self, *, db: DBSession, run_id: str) -> dict[str, Any]:
        self._get_run_or_raise(db=db, run_id=run_id)
        issue_mapping = self._artifact_for_kind(db=db, run_id=run_id, kind=JIRA_ISSUE_MAPPING_KIND)
        if issue_mapping is None:
            raise JiraSyncError(
                code="JIRA_MAPPING_NOT_FOUND",
                message="Jira issue mapping artifact not found for run.",
                details={"run_id": run_id},
            )
        return {
            "run_id": run_id,
            "artifact": _artifact_meta(issue_mapping),
        }

    def _get_run_or_raise(self, *, db: DBSession, run_id: str) -> RunDB:
        run = db.get(RunDB, run_id)
        if not run:
            raise JiraSyncError(
                code="RUN_NOT_FOUND",
                message="Run not found.",
                details={"run_id": run_id},
            )
        return run

    def _validate_export_eligibility(self, run: RunDB) -> None:
        if run.status not in EXPORT_ELIGIBLE_STATUSES:
            raise JiraSyncError(
                code="RUN_NOT_EXPORT_ELIGIBLE",
                message="Run status is not export-eligible.",
                details={
                    "status": run.status,
                    "allowed_statuses": sorted(EXPORT_ELIGIBLE_STATUSES),
                },
            )

    def _validate_required_artifacts(self, *, db: DBSession, run_id: str) -> None:
        stories_artifact = (
            db.query(ArtifactDB)
            .filter(ArtifactDB.run_id == run_id)
            .filter(ArtifactDB.kind == "stories_md")
            .first()
        )
        if not stories_artifact:
            raise JiraSyncError(
                code="MISSING_REQUIRED_ARTIFACTS",
                message="Required stories artifact is missing.",
                details={"required_kind": "stories_md", "run_id": run_id},
            )

    def _validate_policy_guard(self, *, db: DBSession, run_id: str) -> None:
        policy_enabled = os.getenv("JIRA_REQUIRE_VALIDATION_PASS", "0") == "1"
        if not policy_enabled:
            return

        quality_artifact = (
            db.query(ArtifactDB)
            .filter(ArtifactDB.run_id == run_id)
            .filter(ArtifactDB.kind.in_(["quality_report_json", "quality_json"]))
            .first()
        )
        if not quality_artifact:
            raise JiraSyncError(
                code="VALIDATION_POLICY_BLOCKED",
                message="Validation policy requires a quality report artifact.",
                details={"run_id": run_id},
            )

    def _assert_not_already_pulled(self, *, db: DBSession, run_id: str) -> None:
        if os.getenv("JIRA_ALLOW_REPEAT_PULLS", "0") == "1":
            return

        existing_report = self._artifact_for_kind(db=db, run_id=run_id, kind=JIRA_PULL_REPORT_KIND)
        if existing_report is not None:
            raise JiraSyncError(
                code="JIRA_PULL_ALREADY_COMPLETED",
                message="Jira pull has already been completed for this run.",
                details={"run_id": run_id, "artifact_kind": JIRA_PULL_REPORT_KIND},
            )

    def _artifact_for_kind(self, *, db: DBSession, run_id: str, kind: str) -> ArtifactDB | None:
        return (
            db.query(ArtifactDB)
            .filter(ArtifactDB.run_id == run_id)
            .filter(ArtifactDB.kind == kind)
            .first()
        )

    def _get_stories(self, *, db: DBSession, run_id: str, limit: int | None) -> list[Any]:
        q = (
            db.query(StoryDB)
            .filter(StoryDB.run_id == run_id)
            .filter(StoryDB.deleted_at.is_(None))
            .order_by(StoryDB.story_id.asc())
        )
        if limit is not None:
            q = q.limit(limit)
        stories = q.all()
        if stories:
            return stories

        # Fallback path for runs where normalized StoryDB rows are unavailable
        # but stories.json artifact exists.
        stories = self._get_stories_from_artifact(db=db, run_id=run_id, limit=limit)
        if not stories:
            raise JiraSyncError(
                code="NO_STORIES_FOUND",
                message="No stories found for run.",
                details={"run_id": run_id},
            )
        return stories

    def _get_stories_from_artifact(self, *, db: DBSession, run_id: str, limit: int | None) -> list[Any]:
        stories_json_artifact = self._artifact_for_kind(db=db, run_id=run_id, kind="stories_json")
        if stories_json_artifact is None:
            return []

        try:
            url = self.storage.signed_url(key=stories_json_artifact.storage_key, expires_in=120)
            if not url:
                return []
            resp = requests.get(url, timeout=20)
            resp.raise_for_status()
            payload = resp.json()
            raw_stories = payload.get("stories") if isinstance(payload, dict) else None
            if not isinstance(raw_stories, list):
                return []

            rows = [
                _StoryLike(
                    story_id=str(row.get("id") or row.get("story_id") or "").strip(),
                    title=str(row.get("title") or "Untitled Story"),
                    objective=str(row.get("objective") or ""),
                    story=str(row.get("story") or row.get("description") or ""),
                    ac=row.get("ac") if isinstance(row.get("ac"), list) else [],
                    persona=str(row.get("persona") or ""),
                    journey=str(row.get("journey") or ""),
                )
                for row in raw_stories
                if isinstance(row, dict)
            ]
            rows = [r for r in rows if r.story_id]
            rows.sort(key=lambda s: s.story_id)
            if limit is not None:
                rows = rows[:limit]
            return rows
        except Exception:
            return []

    def _provider_for_options(self, options: JiraPullRequestOptions) -> JiraProvider:
        if (
            options.jira_base_url
            or options.jira_email
            or options.jira_api_token
            or options.jira_project_key
            or options.jira_story_issue_type
        ):
            return JiraProvider.from_options(options)
        return self.provider

    def _persist_pull_artifacts(
        self,
        *,
        db: DBSession,
        run_id: str,
        started_at: datetime,
        finished_at: datetime,
        result: JiraPullResult,
    ) -> None:
        report_payload = {
            "run_id": run_id,
            "project_key": result.project_key,
            "started_at": started_at.isoformat(),
            "finished_at": finished_at.isoformat(),
            "dry_run": False,
            "summary": {
                "created": result.created_count,
                "skipped": 0,
                "failed": result.failed_count,
                "epics_created": len(result.created_epics),
                "sprints_created": len(result.created_sprints),
                "assignments_total": len(result.story_assignments),
            },
            "epics": [
                {
                    "epic_key": epic.epic_key,
                    "epic_url": epic.epic_url,
                    "name": epic.name,
                }
                for epic in result.created_epics
            ],
            "sprints": [
                {
                    "sprint_id": sprint.sprint_id,
                    "name": sprint.name,
                    "board_id": sprint.board_id,
                }
                for sprint in result.created_sprints
            ],
            "assignments": result.story_assignments,
            "planning_summary": result.planning_summary,
            "items": [
                {
                    "story_id": item.story_id,
                    "external_sync_key": item.external_sync_key,
                    "action": "created",
                    "jira_issue_key": item.issue_key,
                    "jira_issue_url": item.issue_url,
                    "status": "ok",
                    "error": None,
                }
                for item in result.created
            ]
            + [
                {
                    "story_id": failure.get("story_id"),
                    "external_sync_key": f"{run_id}:{failure.get('story_id')}",
                    "action": "failed",
                    "jira_issue_key": None,
                    "jira_issue_url": None,
                    "status": "error",
                    "error": {
                        "code": failure.get("code"),
                        "message": failure.get("message"),
                    },
                }
                for failure in result.failures
            ],
        }

        mapping_payload = {
            "run_id": run_id,
            "project_key": result.project_key,
            "planning_summary": result.planning_summary,
            "items": [
                {
                    "story_id": item.story_id,
                    "external_sync_key": item.external_sync_key,
                    "issue_key": item.issue_key,
                    "issue_url": item.issue_url,
                    "epic_id": _assignment_for_story(result.story_assignments, item.story_id).get("epic_id", ""),
                    "epic_key": _assignment_for_story(result.story_assignments, item.story_id).get("epic_key", ""),
                    "sprint_id": _assignment_for_story(result.story_assignments, item.story_id).get("sprint_id", ""),
                    "created_sprint_id": _assignment_for_story(result.story_assignments, item.story_id).get("created_sprint_id"),
                    "assignment_status": _assignment_for_story(result.story_assignments, item.story_id).get("status", ""),
                }
                for item in result.created
            ],
        }

        planning_preview_payload = {
            "run_id": run_id,
            "project_key": result.project_key,
            "planning_summary": result.planning_summary,
            "story_assignments": result.story_assignments,
            "created_epics": [
                {
                    "epic_key": epic.epic_key,
                    "epic_url": epic.epic_url,
                    "name": epic.name,
                }
                for epic in result.created_epics
            ],
            "created_sprints": [
                {
                    "sprint_id": sprint.sprint_id,
                    "name": sprint.name,
                    "board_id": sprint.board_id,
                }
                for sprint in result.created_sprints
            ],
        }

        store_artifact_bytes(
            db=db,
            run_id=run_id,
            kind=JIRA_PULL_REPORT_KIND,
            filename="jira_pull_report.json",
            data=json.dumps(report_payload, indent=2).encode("utf-8"),
            content_type="application/json",
        )
        store_artifact_bytes(
            db=db,
            run_id=run_id,
            kind=JIRA_ISSUE_MAPPING_KIND,
            filename="jira_issue_mapping.json",
            data=json.dumps(mapping_payload, indent=2).encode("utf-8"),
            content_type="application/json",
        )
        store_artifact_bytes(
            db=db,
            run_id=run_id,
            kind=JIRA_PLANNING_PREVIEW_KIND,
            filename="jira_planning_preview.json",
            data=json.dumps(planning_preview_payload, indent=2).encode("utf-8"),
            content_type="application/json",
        )

    def _ensure_integration_enabled(self) -> None:
        if os.getenv("INTEGRATIONS_JIRA_ENABLED", "1") != "1":
            raise JiraSyncError(
                code="JIRA_INTEGRATION_DISABLED",
                message="Jira integration is disabled by feature flag.",
                details={"flag": "INTEGRATIONS_JIRA_ENABLED"},
            )


def _artifact_meta(artifact: ArtifactDB | None) -> dict[str, Any] | None:
    if artifact is None:
        return None
    return {
        "kind": artifact.kind,
        "storage_key": artifact.storage_key,
        "content_type": artifact.content_type,
        "bytes": artifact.bytes,
        "sha256": artifact.sha256,
        "created_at": artifact.created_at.isoformat() if artifact.created_at else None,
    }


def _story_labels(story: Any) -> list[str]:
    labels: list[str] = []
    for raw in [story.persona, story.journey]:
        if not raw:
            continue
        normalized = str(raw).strip().lower().replace(" ", "-")
        if normalized:
            labels.append(normalized[:255])
    return labels


def _build_issue_description(*, run_id: str, story: Any, external_sync_key: str) -> str:
    ac_lines = []
    for idx, criterion in enumerate(story.ac or [], start=1):
        ac_lines.append(f"{idx}. {criterion}")

    body_lines = [
        f"Story ID: {story.story_id}",
        f"Run ID: {run_id}",
        f"External Sync Key: {external_sync_key}",
        "",
        "Objective:",
        story.objective or "",
        "",
        "Story:",
        story.story or "",
        "",
        "Acceptance Criteria:",
        "\n".join(ac_lines) if ac_lines else "None",
    ]
    return "\n".join(body_lines).strip()


def _build_epic_description(*, run_id: str, planned_epic: JiraProposedEpic) -> str:
    body_lines = [
        f"Run ID: {run_id}",
        f"Planned Epic ID: {planned_epic.epic_id}",
        "",
        "Planned Story IDs:",
        "\n".join(planned_epic.story_ids) if planned_epic.story_ids else "None",
    ]
    return "\n".join(body_lines).strip()


def _is_epic_automation_enabled(options: JiraPullRequestOptions) -> bool:
    return options.enable_epic_creation and os.getenv("JIRA_ENABLE_EPIC_AUTOMATION", "0") == "1"


def _is_sprint_automation_enabled(options: JiraPullRequestOptions) -> bool:
    return options.enable_sprint_creation and os.getenv("JIRA_ENABLE_SPRINT_AUTOMATION", "0") == "1"


def _resolve_board_id(options: JiraPullRequestOptions) -> int | None:
    if options.board_id is not None:
        return int(options.board_id)

    raw = str(os.getenv("JIRA_DEFAULT_BOARD_ID", "")).strip()
    if not raw:
        return None

    try:
        board_id = int(raw)
    except ValueError:
        return None
    if board_id <= 0:
        return None
    return board_id


def _resolve_workflow(options: JiraPullRequestOptions) -> str:
    if options.workflow in {"simple", "scrum", "kanban"}:
        return options.workflow
    if options.enable_sprint_creation:
        return "scrum"
    if options.enable_epic_creation:
        return "kanban"
    return "simple"


def _normalize_options_by_workflow(options: JiraPullRequestOptions) -> JiraPullRequestOptions:
    workflow = _resolve_workflow(options)
    if workflow == "scrum":
        return options.model_copy(
            update={
                "workflow": "scrum",
                "enable_epic_creation": True,
                "enable_sprint_creation": True,
                "auto_group_epics": True,
                "auto_plan_sprints": True,
            }
        )
    if workflow == "kanban":
        return options.model_copy(
            update={
                "workflow": "kanban",
                "enable_epic_creation": True,
                "enable_sprint_creation": False,
                "auto_group_epics": True,
                "auto_plan_sprints": False,
            }
        )
    return options.model_copy(
        update={
            "workflow": "simple",
            "enable_epic_creation": False,
            "enable_sprint_creation": False,
            "auto_group_epics": False,
            "auto_plan_sprints": False,
        }
    )


def _with_pilot_tuned_defaults(options: JiraPullRequestOptions) -> JiraPullRequestOptions:
    updates: dict[str, Any] = {}

    epic_default = JiraPullRequestOptions.model_fields["epic_count_target"].default
    sprint_default = JiraPullRequestOptions.model_fields["sprint_count_target"].default

    if int(options.epic_count_target) == int(epic_default):
        tuned_epic = _parse_positive_int_env("JIRA_PILOT_EPIC_COUNT_TARGET", min_value=1, max_value=10)
        if tuned_epic is not None:
            updates["epic_count_target"] = tuned_epic

    if int(options.sprint_count_target) == int(sprint_default):
        tuned_sprint = _parse_positive_int_env("JIRA_PILOT_SPRINT_COUNT_TARGET", min_value=1, max_value=10)
        if tuned_sprint is not None:
            updates["sprint_count_target"] = tuned_sprint

    if not updates:
        return options
    return options.model_copy(update=updates)


def _assert_epic_pilot_project_allowed(*, project_key: str) -> None:
    allowed = _parse_csv_set(os.getenv("JIRA_EPIC_PILOT_PROJECT_KEYS", ""))
    if not allowed:
        return

    key = str(project_key or "").strip().upper()
    if key in allowed:
        return

    raise JiraSyncError(
        code="JIRA_EPIC_PILOT_PROJECT_NOT_ALLOWED",
        message="Epic automation is restricted to pilot allowlisted projects.",
        details={"project_key": key, "allowed_projects": sorted(allowed)},
    )


def _assert_sprint_pilot_board_allowed(*, board_id: int | None) -> None:
    allowed_raw = os.getenv("JIRA_SPRINT_PILOT_BOARD_IDS", "")
    allowed = _parse_int_set(allowed_raw)
    if not allowed:
        return

    if board_id is None:
        raise JiraSyncError(
            code="JIRA_BOARD_ID_REQUIRED",
            message="Sprint automation requires a board id.",
            details={"board_id": board_id},
        )

    if int(board_id) in allowed:
        return

    raise JiraSyncError(
        code="JIRA_SPRINT_PILOT_BOARD_NOT_ALLOWED",
        message="Sprint automation is restricted to pilot allowlisted boards.",
        details={"board_id": board_id, "allowed_board_ids": sorted(allowed)},
    )


def _parse_positive_int_env(name: str, *, min_value: int, max_value: int) -> int | None:
    raw = str(os.getenv(name, "")).strip()
    if not raw:
        return None
    try:
        value = int(raw)
    except ValueError:
        return None
    if value < min_value or value > max_value:
        return None
    return value


def _parse_csv_set(value: str) -> set[str]:
    return {item.strip().upper() for item in str(value or "").split(",") if item.strip()}


def _parse_int_set(value: str) -> set[int]:
    out: set[int] = set()
    for item in str(value or "").split(","):
        token = item.strip()
        if not token:
            continue
        try:
            out.add(int(token))
        except ValueError:
            continue
    return out


def _build_custom_fields(*, run_id: str, story: Any, external_sync_key: str) -> dict[str, str]:
    acceptance_criteria = _format_acceptance_criteria(story.ac)
    field_values = {
        "JIRA_CF_ACCEPTANCE_CRITERIA": _jira_short_text(acceptance_criteria),
        "JIRA_CF_PERSONA": _jira_short_text(str(story.persona or "").strip()),
        "JIRA_CF_JOURNEY": _jira_short_text(str(story.journey or "").strip()),
        "JIRA_CF_OBJECTIVE": _jira_short_text(str(story.objective or "").strip()),
        "JIRA_CF_RUN_ID": _jira_short_text(str(run_id).strip()),
        "JIRA_CF_STORY_ID": _jira_short_text(str(story.story_id or "").strip()),
        "JIRA_CF_EXTERNAL_SYNC_KEY": _jira_short_text(str(external_sync_key).strip()),
        "JIRA_CF_ARTIFACT_LINK": _jira_short_text(str(os.getenv("JIRA_ARTIFACT_LINK", "")).strip()),
        "JIRA_CF_RAG_EVIDENCE_IDS": _jira_short_text(str(os.getenv("JIRA_RAG_EVIDENCE_IDS", "")).strip()),
    }

    custom_fields: dict[str, str] = {}
    for env_name, value in field_values.items():
        field_key = str(os.getenv(env_name, "")).strip() or DEFAULT_JIRA_CUSTOM_FIELDS.get(env_name, "")
        if not field_key or not value:
            continue
        custom_fields[field_key] = value

    return custom_fields


def _assignment_for_story(story_assignments: list[dict[str, Any]], story_id: str) -> dict[str, Any]:
    for row in story_assignments:
        if row.get("story_id") == story_id:
            return row
    return {}


def _format_acceptance_criteria(ac: list[Any] | None) -> str:
    if not ac:
        return ""
    lines = [f"{idx}. {criterion}" for idx, criterion in enumerate(ac, start=1)]
    return "\n".join(lines)


def _jira_short_text(value: str, max_len: int = 255) -> str:
    value = (value or "").strip()
    if len(value) <= max_len:
        return value
    return value[: max_len - 1].rstrip() + "..."


@dataclass
class _StoryLike:
    story_id: str
    title: str
    objective: str
    story: str
    ac: list[Any]
    persona: str
    journey: str
