# Jira Epic and Sprint Automation Implementation Plan

Date: 2026-03-21
Scope: Extend existing Jira pull pipeline to optionally create Epics and Sprints and assign generated Stories during pull.

## 1. Objective

Add Epic and Sprint automation to the current story-level Jira pull flow while preserving:
- existing export-eligibility guards
- existing one-time pull guard
- current story creation and custom-field mapping
- current artifact persistence and telemetry

## 2. Current Baseline

Current Jira pull behavior:
- creates Story issues only
- maps story metadata into description, labels, and custom fields
- persists pull report and issue mapping artifacts
- blocks duplicate pull by run_id unless repeat-pull flag is enabled

Not implemented yet:
- Epic creation
- Sprint creation
- story-to-epic assignment
- story-to-sprint assignment

## 3. Target Behavior

When enabled, pull flow should:
1. infer epic groups from generated stories (or use a single epic mode)
2. create Epic issue(s)
3. create Story issues and link each story to its epic
4. create Sprint(s) on configured Jira board
5. assign created stories into sprint(s)
6. persist full mapping (story -> issue -> epic -> sprint)

## 4. Non-Goals (Initial Release)

- no two-way sync from Jira to local system
- no automatic sprint balancing after Jira-side edits
- no automatic workflow transitions post-creation

## 5. API Contract Changes

Extend Jira pull request options:
- enable_epic_creation: bool (default false)
- enable_sprint_creation: bool (default false)
- auto_group_epics: bool (default true)
- auto_plan_sprints: bool (default true)
- epic_count_target: int (default 3, min 1, max 10)
- sprint_count_target: int (default 2, min 1, max 10)
- board_id: int | null (required when enable_sprint_creation is true)
- epic_name_prefix: string | null
- sprint_name_prefix: string | null
- epic_link_mode: enum(parent, epic_link)

Extend pull response:
- created_epics: list
- created_sprints: list
- story_assignments: list
- planning_summary: object

Extend dry-run response:
- proposed_epics
- proposed_sprints
- assignment_preview
- warnings

## 6. Planning Rules

Use deterministic rules first.

Epic grouping:
- cluster stories by objective similarity + persona + journey
- enforce epic size window (6 to 12 stories where possible)
- merge very small clusters
- split oversized clusters

Sprint planning:
- score stories by priority and dependency
- place dependency-foundation stories first
- apply sprint capacity cap
- assign remaining stories by descending score

Naming:
- Epic: Domain | Capability | Outcome
- Sprint: Sprint N | Focus | Date Range

## 7. Provider Layer Enhancements

Add methods in Jira provider:
- create_epic(...)
- create_sprint(...)
- assign_story_to_epic(...)
- add_issues_to_sprint(...)

Technical notes:
- Sprint APIs use Jira Agile endpoints and require board context.
- Epic link mode must support both parent and epic-link custom field based projects.

## 8. Orchestration Flow

Updated pull flow:
1. existing guards and dry-run eligibility
2. build planning model from story set
3. create Epic(s) when enabled
4. create Story issues
5. assign Story -> Epic
6. create Sprint(s) when enabled
7. assign Story -> Sprint
8. persist artifacts
9. emit telemetry

Failure policy:
- partial success is allowed
- failures captured per item
- return clear result with created, failed, and assignment errors

## 9. Persistence and Artifacts

Extend existing artifacts:
- jira_pull_report_json:
  - include epic and sprint sections
  - include assignment outcomes
- jira_issue_mapping_json:
  - include epic_key and sprint_id for each story issue

Add optional artifact:
- jira_planning_preview_json

## 10. Configuration

New environment variables:
- JIRA_ENABLE_EPIC_AUTOMATION=0|1
- JIRA_ENABLE_SPRINT_AUTOMATION=0|1
- JIRA_DEFAULT_BOARD_ID=<int>
- JIRA_EPIC_ISSUE_TYPE=Epic
- JIRA_EPIC_LINK_FIELD=<customfield_xxx> (when epic_link mode is used)
- JIRA_DEFAULT_EPIC_LINK_MODE=parent|epic_link

## 11. Observability

Add metrics:
- jira_epics_created_total
- jira_sprints_created_total
- jira_story_epic_assign_failed_total
- jira_story_sprint_assign_failed_total
- jira_planning_duration_ms

Add structured logging fields:
- run_id
- board_id
- epic_count
- sprint_count
- assignment_failures

## 12. Test Plan

Functional:
1. dry-run returns deterministic epic and sprint proposal
2. pull creates epics, stories, sprints when enabled
3. stories are assigned to epic and sprint
4. pull still works with automation flags off

Negative:
1. missing board_id when sprint enabled returns clear error
2. insufficient Jira permission for sprint endpoints returns controlled failure
3. invalid epic-link configuration returns controlled failure

Contract:
1. pull report schema includes epic and sprint sections
2. mapping schema includes epic_key and sprint_id

Non-functional:
1. planning latency target for 30 stories
2. logs contain no secrets

## 13. Rollout Plan

Phase A:
- dry-run planning only
- no Jira writes for epic/sprint

Phase B:
- Epic creation enabled for pilot project(s)
- Sprint creation disabled

Phase C:
- Sprint creation enabled for pilot board only
- monitor failure profile

Phase D:
- broader rollout after pilot acceptance

## 14. Acceptance Criteria

- Epic and Sprint automation can be enabled/disabled independently
- existing story-only flow remains stable when flags are off
- assignment mapping is persisted and retrievable
- no duplicate epic/sprint creation for same run under idempotent mode
- pilot success/failure profile meets runbook thresholds

## 15. Estimated Effort

- contract and provider updates: 1 to 2 days
- planning and orchestration changes: 2 to 3 days
- UI dry-run preview updates: 1 to 2 days
- test hardening and pilot rollout: 2 to 3 days

Total: approximately 7 to 10 working days.

## 16. Phase-wise Implementation Plan

### Phase 0: Design Freeze and Readiness (Day 1)

Scope:
- freeze payload contracts and naming conventions for Epic and Sprint
- confirm Jira board and issue-type configuration for pilot project

Implementation tasks:
1. finalize request/response schema changes
2. finalize epic_link_mode strategy (parent vs epic_link)
3. validate pilot board_id and permissions for sprint APIs
4. define rollout flags and default values

Deliverables:
- contract spec approved
- configuration checklist completed
- pilot board validation evidence

Validation:
- schema review sign-off
- permission smoke test against Jira sandbox

Exit criteria:
- no unresolved contract ambiguity
- board and permission prerequisites confirmed

Phase 0 outputs:
- checklist: docs/jira/JIRA_PHASE0_CONFIGURATION_CHECKLIST.md
- validation evidence: docs/jira/JIRA_PHASE0_BOARD_VALIDATION_EVIDENCE.md

### Phase 1: Contracts and Provider Foundations (Day 2 to Day 3)

Scope:
- implement contract extensions and Jira provider methods for epic/sprint operations

Implementation tasks:
1. add new options to pull/dry-run contracts
2. implement create_epic provider method
3. implement create_sprint provider method
4. implement assign_story_to_epic and add_issues_to_sprint
5. extend error taxonomy for epic/sprint operations

Deliverables:
- updated contracts
- provider API methods with retries and error handling
- provider-level unit tests

Validation:
- provider tests pass
- manual sandbox verification for one epic and one sprint creation

Exit criteria:
- provider supports all required epic/sprint actions
- errors are classified and surfaced cleanly

### Phase 2: Planning Engine and Dry-run Preview (Day 4 to Day 5)

Scope:
- implement deterministic grouping and sprint assignment planning without write-side dependency

Implementation tasks:
1. add planning module for epic clustering
2. add sprint allocation logic with capacity limits
3. implement naming formatter for epics and sprints
4. integrate planning output into dry-run response
5. add warnings/confidence fields for low-quality groupings

Deliverables:
- planning engine module
- enriched dry-run payload with assignment preview
- planning unit tests

Validation:
- deterministic results for identical input run
- expected grouping for curated sample runs

Exit criteria:
- dry-run can preview epic/sprint plan without writing to Jira
- deterministic behavior verified

### Phase 3: Pull Orchestration Integration (Day 6 to Day 7)

Scope:
- integrate epic/sprint write operations into pull flow with feature flags

Implementation tasks:
1. add epic creation branch to pull orchestration
2. link created stories to epic according to selected link mode
3. add sprint creation branch with board validation
4. assign created issues into sprint(s)
5. preserve partial-success behavior and detailed failure reporting

Deliverables:
- updated sync service orchestration
- integration tests for full pull path
- feature-flagged runtime behavior

Validation:
- story-only mode remains unchanged when flags are off
- epic+sprint mode succeeds on pilot sandbox run

Exit criteria:
- pull supports both legacy and epic/sprint modes
- no regression in existing story-only paths

### Phase 4: Persistence, Observability, and UI Preview (Day 8)

Scope:
- persist full mapping and expose plan/results to users and operators

Implementation tasks:
1. extend pull report and mapping artifact schemas
2. add planning preview artifact persistence
3. add epic/sprint telemetry counters and latency metrics
4. update UI to show epic/sprint preview and pull results

Deliverables:
- artifact schema updates
- metrics and logs for epic/sprint operations
- UI preview and result rendering updates

Validation:
- artifact contract tests pass
- metrics visible in monitoring output
- UI reflects assignments accurately

Exit criteria:
- full traceability available (story -> issue -> epic -> sprint)
- operators can diagnose failures from logs and metrics

### Phase 5: Pilot Rollout and Hardening (Day 9 to Day 10)

Scope:
- controlled release to pilot board/project and operational stabilization

Implementation tasks:
1. enable epic creation for pilot project allowlist
2. enable sprint creation for pilot board only
3. run pilot scenarios (happy, partial, failure)
4. tune defaults for epic_count_target and sprint_count_target
5. finalize rollback instructions and handover notes

Deliverables:
- pilot execution report
- tuned defaults and runbook updates
- go/no-go recommendation for broader rollout

Validation:
- pilot success/failure profile within expected thresholds
- no duplicate epic/sprint creation under idempotent mode

Exit criteria:
- team sign-off for broader rollout
- rollback path tested and documented
