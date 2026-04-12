# Jira Phase 5 Go/No-Go Recommendation

Date: 2026-03-22
Decision owner: <to-fill>

## Decision

Recommendation: CONDITIONAL GO

## Why

1. Phase 0-4 capabilities are implemented with tests.
2. Phase 5 pilot guardrails are implemented:
- project allowlist for Epic automation
- board allowlist for Sprint automation
- tuned pilot defaults
- rollback switches and runbook updates
3. Artifact traceability is complete for pull results and planning preview.

## Preconditions Before Broad Rollout

1. Jira pilot identity has stable sprint permissions.
2. Pilot board mapping remains explicit and validated.
3. Pilot scenario matrix has documented evidence links.

## Quantitative Gates

1. No duplicate epic/sprint creation under idempotent mode for pilot runs.
2. Assignment failure counters remain within threshold:
- jira_story_epic_assign_failed_total
- jira_story_sprint_assign_failed_total
3. Pull failures do not exceed agreed operational threshold.

## Rollback Plan

Immediate rollback:
- INTEGRATIONS_JIRA_ENABLED=0

Scoped rollback:
- JIRA_ENABLE_SPRINT_AUTOMATION=0
- JIRA_ENABLE_EPIC_AUTOMATION=0

## Sign-off

- Product: <pending>
- Engineering: <pending>
- Operations: <pending>
