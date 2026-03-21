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
6. Confirm second pull attempt is blocked with JIRA_PULL_ALREADY_COMPLETED.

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

## Observability
- Metrics:
  - jira_pull_events_total with event labels:
    - pull_started
    - pull_completed
    - pull_failed
  - jira_pull_duration_ms
- Error responses redact sensitive fields.

## Rollback
Immediate kill switch:
- INTEGRATIONS_JIRA_ENABLED=0

Expected effect:
- Jira dry-run and pull endpoints return integration disabled error.
- Existing run artifacts remain available for audit.
