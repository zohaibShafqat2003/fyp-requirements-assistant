# Jira Pilot Runbook

## Purpose
Operational guide for controlled Jira pull rollout (BA stories only).

## Preconditions
- Feature flag enabled: INTEGRATIONS_JIRA_ENABLED=1
- Required env vars configured:
  - JIRA_BASE_URL
  - JIRA_EMAIL
  - JIRA_API_TOKEN
  - JIRA_PROJECT_KEY
- Optional pilot scope hardening:
  - JIRA_ALLOWED_PROJECT_KEYS=HE,ABC
  - JIRA_EPIC_PILOT_PROJECT_KEYS=HE
  - JIRA_SPRINT_PILOT_BOARD_IDS=34
  - JIRA_PILOT_EPIC_COUNT_TARGET=2
  - JIRA_PILOT_SPRINT_COUNT_TARGET=1
- RBAC guard configured:
  - JIRA_RBAC_ENABLED=1
  - JIRA_PULL_ALLOWED_ROLES=admin,product-owner,pm
  - JIRA_PULL_ALLOWED_USERS=<optional user ids>

## Startup Validation
- Default behavior warns if Jira env config is incomplete.
- To fail fast on bad startup config:
  - JIRA_STRICT_STARTUP_VALIDATION=1

## Operational Checks (Per Run)
1. Confirm run status endpoint:
   - GET /integrations/jira/status/{run_id}
2. Ensure status indicates:
   - eligible=true
   - already_pulled=false
   - blocked_reasons=[]
3. Execute dry-run:
   - POST /integrations/jira/dry-run/{run_id}
   - Required header: X-User-Role
4. Execute pull:
   - POST /integrations/jira/pull/{run_id}
   - Required header: X-User-Role
5. Verify persisted artifacts exist:
   - jira_pull_report.json
   - jira_issue_mapping.json
  - jira_planning_preview.json
6. Confirm second pull attempt is blocked with JIRA_PULL_ALREADY_COMPLETED.

## Pilot Scenario Matrix
1. Happy path
  - Set JIRA_ENABLE_EPIC_AUTOMATION=1 and JIRA_ENABLE_SPRINT_AUTOMATION=1
  - Use allowlisted project and board
  - Expect created_epics > 0, created_sprints > 0, assignments populated
2. Partial path
  - Keep epic enabled and intentionally fail sprint board permission/scope
  - Expect stories created and epic assignment may succeed while sprint fails gracefully
3. Failure path
  - Use non-allowlisted project or board
  - Expect JIRA_EPIC_PILOT_PROJECT_NOT_ALLOWED or JIRA_SPRINT_PILOT_BOARD_NOT_ALLOWED

## Common Failures
- JIRA_FORBIDDEN (403)
  - Role/user is not authorized for pull action.
  - Fix by updating JIRA_PULL_ALLOWED_ROLES or JIRA_PULL_ALLOWED_USERS.
- JIRA_PROJECT_NOT_ALLOWED (403)
  - JIRA_PROJECT_KEY is outside JIRA_ALLOWED_PROJECT_KEYS.
- RUN_NOT_EXPORT_ELIGIBLE (409)
  - Run is not in export-eligible lifecycle state.
- MISSING_REQUIRED_ARTIFACTS (409)
  - stories_md artifact missing for the run.
- JIRA_CREATE_FAILED / JIRA_NETWORK_ERROR (502)
  - Jira API failure or network issue; inspect retries and Jira service status.
- JIRA_EPIC_PILOT_PROJECT_NOT_ALLOWED (403)
  - Project key not in JIRA_EPIC_PILOT_PROJECT_KEYS.
- JIRA_SPRINT_PILOT_BOARD_NOT_ALLOWED (403)
  - Board id not in JIRA_SPRINT_PILOT_BOARD_IDS.

## Observability
- Metrics:
  - jira_pull_events_total with event labels:
    - pull_started
    - pull_completed
    - pull_failed
  - jira_pull_duration_ms
  - jira_epics_created_total
  - jira_sprints_created_total
  - jira_story_epic_assign_failed_total
  - jira_story_sprint_assign_failed_total
  - jira_planning_duration_ms
- Error responses redact sensitive fields.

## Rollback
Immediate kill switch:
- INTEGRATIONS_JIRA_ENABLED=0

Scoped rollback switches:
- JIRA_ENABLE_SPRINT_AUTOMATION=0 (disable sprint writes)
- JIRA_ENABLE_EPIC_AUTOMATION=0 (disable epic writes)
- JIRA_EPIC_PILOT_PROJECT_KEYS=<empty> (remove pilot gating after disabling)
- JIRA_SPRINT_PILOT_BOARD_IDS=<empty> (remove pilot gating after disabling)

Expected effect:
- Jira dry-run and pull endpoints return integration disabled error.
- Existing run artifacts remain available for audit.

## Handover Notes
1. Keep JIRA_ALLOW_REPEAT_PULLS=0 in pilot and production.
2. If emergency rerun is needed, enable JIRA_ALLOW_REPEAT_PULLS=1 only for a short window and document run ids.
3. Always capture pull report, mapping, and planning preview URLs in pilot evidence.
