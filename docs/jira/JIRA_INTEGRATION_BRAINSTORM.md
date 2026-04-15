# Jira Integration Brainstorm

Date: 2026-03-21
Scope: Integrate Jira with the Requirements Assistant pipeline (API + agents + artifacts)

## 1. Why Integrate Jira

Primary value:
- Let users pull generated stories/tasks into Jira only when they decide the run is ready.
- Keep traceability between generated requirements and delivery execution.
- Reduce manual copy/paste from generated artifacts into Jira.
- Enable basic Jira visibility after pull (what was created and linked).

Project-specific value:
- This system already creates structured artifacts (stories, traceability, API specs).
- Jira can become the execution layer for outputs from BA, UIUX, LeadDev, and validation.

## 2. Integration Goals

Must-have goals:
- Create Jira issues from generated stories.
- Preserve evidence links (RAG hits, run_id, artifact references) in Jira fields/comments.
- Use idempotent pull behavior to avoid accidental duplicate creation.
- Provide dry-run mode for safe testing.

Nice-to-have goals:
- Move issues through workflow based on validation gates.
- Pull Jira status back into dashboard/report artifacts.

## 3. Integration Model (Current Scope)

### User-Initiated Pull To Jira (MVP Only)
Flow:
- Requirements Assistant run completes successfully.
- Artifacts are created and available.
- User clicks "Pull to Jira".
- Jira adapter creates issues.

Pros:
- Fastest to ship.
- Low complexity.
- User controls when data is sent to Jira.

Cons:
- No live status feedback from Jira unless polled.

Out of scope for now:
- No rerun/replay pull.
- No write-back updates to existing Jira issues.
- No bi-directional sync.

## 4. Proposed Architecture

Components:
- `jira_provider.py`: Jira API client wrapper.
- `jira_sync_service.py`: mapping + one-time create orchestration.
- `jira_contracts.py`: typed request/response contracts.
- Optional queue worker for async pull execution.

Suggested location:
- `apps/api/integrations/jira/`

Trigger points:
- Only manual trigger after run status is eligible and artifacts exist.

Integration style:
- Synchronous for MVP (small batch sizes, user-triggered).
- Async background job for larger runs.

Preconditions for pull:
- Run status is eligible for export (`persisted_storage`, `completed_with_storage_errors`, or equivalent completed state in the active flow).
- Required artifacts exist and are discoverable from download metadata (at minimum stories artifact).
- Validation/gating policy allows export.

## 5. Data Mapping (Assistant -> Jira)

Epic-level mapping:
- Project/initiative title -> Epic summary.
- Business objective -> Epic description.
- Domain/journey tags -> Jira labels/components.

Story-level mapping:
- Story title -> Jira summary.
- Story body -> Jira description.
- Acceptance criteria -> checklist/description section.
- Priority/risk -> Jira priority.
- Persona/journey/domain -> labels/custom fields.
- `run_id`, `story_id` -> external id/custom field for idempotency.

Evidence mapping:
- RAG evidence IDs and manifest hash -> custom fields or comment block.
- Artifact links (traceability CSV, SRS section) -> remote links.

LeadDev/API mapping:
- API endpoints -> technical sub-tasks or linked tasks.

## 6. Idempotency and One-Time Pull Control

Unique key strategy:
- `external_sync_key = {run_id}:{story_id}`.

One-time behavior:
1. Search run-level pull marker by `run_id`.
2. If already pulled, reject request.
3. If not pulled, create issues and persist mapping.

Conflict policy for current scope:
- Not applicable in create-only mode.

## 7. Security and Compliance

Credentials:
- Use Jira API token from env vars only.
- Never store tokens in artifacts.

Env vars (example):
- `JIRA_BASE_URL`
- `JIRA_EMAIL`
- `JIRA_API_TOKEN`
- `JIRA_PROJECT_KEY`
- `JIRA_EPIC_ISSUE_TYPE`
- `JIRA_STORY_ISSUE_TYPE`

Controls:
- Strict timeout and retry with backoff.
- Redact secrets from logs/traces.
- Optional allowlist for project keys.

## 8. API and UX Surface Ideas

API endpoints:
- `POST /integrations/jira/pull/{run_id}`
- `POST /integrations/jira/dry-run/{run_id}`
- `GET /integrations/jira/status/{run_id}`
- `GET /integrations/jira/mapping/{run_id}`

Path note:
- Current backend mounts routers at root-style prefixes (for example `/maf`, `/download`, `/runs`), so Jira endpoints should follow the same pattern unless an API versioning wrapper is introduced.

Payload choices:
- Pull whole run once.
- Optional filter by artifact types only.

UI ideas:
- "Pull to Jira" button on run detail page (enabled only when run is successful).
- Dry-run preview table: create vs skip.
- Per-issue result with direct Jira links.

## 9. Error Handling and Observability

Error classes:
- Authentication failure.
- Jira field configuration mismatch.
- Rate limit responses.
- Network timeouts.

Telemetry to emit:
- pull_started/pull_completed/pull_failed.
- counts: created/skipped/failed.
- latency, retries, rate-limit events.

Artifacts to store:
- `jira_pull_report.json` (per run).
- `jira_issue_mapping.json` (run_id/story_id <-> issue_key).

## 10. MVP Delivery Plan

Target duration:
- 7 to 10 working days for MVP in production-safe mode.

Delivery constraints:
- Pull-only, user-initiated flow.
- One-time pull per run.
- No rerun/replay pull.
- No write-back updates to Jira issues.

### 10.1 Workstreams

Workstream A: Product and Mapping
- Finalize Jira issue hierarchy for MVP (Story only or Epic plus Story).
- Freeze required Jira fields and custom fields.
- Approve create-only mapping rules.

Workstream B: Backend Integration
- Add Jira provider, pull service, contracts, and API routes.
- Enforce export eligibility and one-time pull guard.
- Persist pull report and mapping artifacts.

Workstream C: CSV-first Validation
- Validate mapping in Jira sandbox before live API write path.
- Prove run metadata strategy (`run_id`, `story_id`, `external_sync_key`).

Workstream D: UX and Guardrails
- Add Pull to Jira and Dry-run actions on run details.
- Show clear blocked reasons when pull is not allowed.

Workstream E: Quality and Operations
- Add tests, telemetry, retry strategy, and secrets handling.
- Add rollout and rollback instructions.

### 10.2 Phase 0 (Preliminary, CSV-first, Day 1 to Day 2)

Objectives:
- Prove Jira import compatibility before coding API pull.

Implementation tasks:
1. Export BA stories from one successful run into candidate CSV.
2. Build field mapping table (assistant field -> Jira column).
3. Import into Jira sandbox and record field-level results.
4. Validate required metadata columns:
- `run_id`
- `story_id`
- `external_sync_key`
5. Create required Jira custom text fields before import:
- `Run ID`
- `Story ID`
- `External Sync Key`
- `Artifact Link`
- `RAG Evidence IDs`
- `Acceptance Criteria`
- `Persona`
- `Journey`
- `Objective`
6. Resolve mandatory-field or format failures.

Outputs:
- `docs/jira/jira_field_mapping.csv`
- `docs/jira/jira_import_sample.csv`
- `docs/jira/jira_precheck_report.md`

Exit criteria:
- CSV import completes in Jira sandbox without schema blockers.
- At least 20 sample stories imported with correct field mapping.
- Required Jira custom text fields are created and verified.
- Team approves mapping and one-time pull policy.

### 10.3 Phase 1 (Backend Foundations, Day 3 to Day 4)

Objectives:
- Implement minimal pull pipeline with dry-run.

Implementation tasks:
1. Add Jira integration module structure at `apps/api/integrations/jira/`.
2. Implement provider layer:
- auth
- issue create call
- rate-limit aware retry
3. Implement contracts:
- pull request options
- pull result model
- error model
4. Add endpoints:
- `POST /integrations/jira/dry-run/{run_id}`
- `POST /integrations/jira/pull/{run_id}`
5. Reuse approved Phase 0 BA mapping for create payload.

Exit criteria:
- Dry-run returns deterministic create/skip plan.
- Pull endpoint can create Jira issues from one run in sandbox.

### 10.4 Phase 2 (Guards, Persistence, Observability, Day 5 to Day 7)

Objectives:
- Make pull behavior safe, idempotent, and auditable.

Implementation tasks:
1. Add export-eligibility guard:
- run status export-eligible
- artifacts present in download metadata
- validation policy pass (if enabled)
2. Add one-time guard:
- block if same `run_id` already pulled
3. Add per-story idempotency field:
- `external_sync_key = {run_id}:{story_id}`
4. Write pull artifacts:
- `jira_pull_report.json`
- `jira_issue_mapping.json`
5. Emit telemetry:
- `pull_started`
- `pull_completed`
- `pull_failed`
6. Implement robust error taxonomy and HTTP responses.

Exit criteria:
- Second pull attempt for same run is rejected with clear error.
- Pull report and issue mapping are persisted and retrievable.
- All expected telemetry events are emitted.

### 10.5 Phase 3 (MVP Hardening and Controlled Rollout, Day 8 to Day 10)

Objectives:
- Production-safe rollout for BA stories only.

Implementation tasks:
1. Add role-based access checks for who can trigger pull.
2. Add UI states:
- enabled when export-eligible
- disabled with reason when blocked
3. Add config and secrets hardening:
- env validation on startup
- secret redaction in logs
4. Run controlled pilot:
- small project key scope
- limited user group
5. Publish runbook:
- operational checks
- common failures
- rollback toggle (`INTEGRATIONS_JIRA_ENABLED=0`)

Exit criteria:
- Pilot runs complete with expected success/failure profile.
- No duplicate pulls for same run.
- Team sign-off to move from pilot to broader use.

### 10.6 Test Plan (Required)

Functional tests:
1. Dry-run returns expected create and skip counts.
2. Pull creates Jira issues for eligible successful run.
3. Pull blocked when run is not export-eligible.
4. Pull blocked when required artifacts are missing.
5. Second pull for same run returns one-time guard error.

Negative tests:
1. Invalid Jira token returns auth error.
2. Missing mandatory Jira field mapping returns configuration error.
3. Jira rate limit response triggers retry and final controlled failure.

Contract tests:
1. Pull report schema validation.
2. Issue mapping schema validation.

Non-functional tests:
1. Pull latency for N stories (for example N=25) within accepted budget.
2. Log output contains no secrets.

### 10.7 MVP Go-Live Checklist

1. CSV mapping approved in sandbox.
2. Dry-run and pull endpoints tested end-to-end.
3. One-time guard verified in integration tests.
4. Pull artifacts generated and downloadable.
5. Feature flag ready for immediate disable.
6. Monitoring dashboard and alert conditions enabled.
7. Rollback steps documented and rehearsed.

## 11. Open Questions

Product questions:
- After one-time pull, should Jira become the operational source of truth for execution status?
- Which issue hierarchy should be used (Epic/Story/Sub-task)?
- Which custom fields are mandatory in your Jira workspace?

Technical questions:
- Do we need Jira Cloud only, or Server/Data Center support too?
- Is pull synchronous from API request or async via worker?

Governance questions:
- Which roles can trigger Jira pull?
- Do we require validation pass before pull?
- Should unsupported/low-grounded stories be blocked from pull?

## 12. Recommended First Implementation for This Repo

Recommended starting scope:
1. Start with CSV import validation in Jira sandbox for successful BA runs.
2. Pull only validated BA stories from successful runs.
3. Add `POST /integrations/jira/dry-run/{run_id}` before real pull endpoint.
4. Store `jira_pull_report.json` in artifacts with run metadata.
5. Add idempotency key using `run_id + story.id`.
6. Add feature flag: `INTEGRATIONS_JIRA_ENABLED=1`.
7. Add guard: reject pull if run status is not export-eligible or required artifacts are missing.
8. Add guard: reject pull if the same run was already pulled once.

Definition of MVP done:
- CSV mapping is proven in Jira sandbox before API rollout.
- One click dry-run and one click real pull to Jira.
- Pull is only allowed for export-eligible runs with artifacts.
- Pull can only be executed once per run.
- Pull report generated and linked in run artifacts.
- Secrets managed via env vars only.

## 13. Example Pull Report Shape

```json
{
  "run_id": "...",
  "project_key": "ABC",
  "started_at": "...",
  "finished_at": "...",
  "dry_run": false,
  "summary": {
    "created": 12,
    "skipped": 3,
    "failed": 1
  },
  "items": [
    {
      "story_id": "US-C1-602",
      "external_sync_key": "run123:US-C1-602",
      "action": "created",
      "jira_issue_key": "ABC-241",
      "status": "ok",
      "error": null
    }
  ]
}
```

---

If useful, next step is to turn this brainstorm into an implementation spec with exact module/file changes and endpoint contracts for this codebase.
