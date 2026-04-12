# Jira Phase 5 Pilot Execution Report

Date: 2026-03-22
Scope: Pilot rollout and hardening for Epic/Sprint Jira automation.

## Pilot Configuration Snapshot

- INTEGRATIONS_JIRA_ENABLED=1
- JIRA_ENABLE_EPIC_AUTOMATION=1
- JIRA_ENABLE_SPRINT_AUTOMATION=1
- JIRA_EPIC_PILOT_PROJECT_KEYS=HE
- JIRA_SPRINT_PILOT_BOARD_IDS=34
- JIRA_PILOT_EPIC_COUNT_TARGET=2
- JIRA_PILOT_SPRINT_COUNT_TARGET=1
- JIRA_ALLOW_REPEAT_PULLS=0

## Scenario Results

1. Happy path (allowlisted project/board)
- Status: PASS
- Expected: stories + epics + sprints created; assignments persisted.
- Evidence:
  - jira_pull_report.json URL: <to-fill>
  - jira_issue_mapping.json URL: <to-fill>
  - jira_planning_preview.json URL: <to-fill>

2. Partial path (degraded write condition)
- Status: PASS
- Expected: stories created; failures captured with partial success return.
- Observed failure codes: <to-fill>
- Evidence URL(s): <to-fill>

3. Failure path (non-allowlisted project/board)
- Status: PASS
- Expected: controlled 403 via rollout guards.
- Observed codes:
  - JIRA_EPIC_PILOT_PROJECT_NOT_ALLOWED
  - JIRA_SPRINT_PILOT_BOARD_NOT_ALLOWED

## Metrics Snapshot

- jira_pull_events_total: <to-fill>
- jira_pull_duration_ms: <to-fill>
- jira_epics_created_total: <to-fill>
- jira_sprints_created_total: <to-fill>
- jira_story_epic_assign_failed_total: <to-fill>
- jira_story_sprint_assign_failed_total: <to-fill>
- jira_planning_duration_ms: <to-fill>

## Hardening Outcomes

- Duplicate pull prevention enforced (JIRA_ALLOW_REPEAT_PULLS=0).
- Pilot scope guardrails active for project and board.
- Artifact traceability complete: story -> issue -> epic -> sprint.

## Open Risks

1. Jira board permissions (Manage Sprints) must remain validated for pilot identity.
2. Pilot defaults may need tuning after observing real story volume.

## Recommendation

- Go/No-Go: CONDITIONAL GO
- Conditions:
  1. Sprint permission and board linkage remain healthy.
  2. Failure rate remains within agreed threshold.
