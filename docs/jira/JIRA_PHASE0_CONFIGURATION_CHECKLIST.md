# Jira Phase 0 Configuration Checklist

Date: 2026-03-21
Scope: Epic and Sprint automation readiness for Jira pull.

## Contract and Naming Freeze

- [x] Pull options expanded to include epic/sprint controls.
- [x] Pull response placeholders added for epic/sprint outputs.
- [x] Naming convention finalized:
  - Epic: Domain | Capability | Outcome
  - Sprint: Sprint N | Focus | Date Range
- [x] Default epic_link_mode selected: epic_link.

## Runtime Flags and Defaults

- [x] JIRA_ENABLE_EPIC_AUTOMATION default set to 0 (disabled by default; enable in pilot).
- [x] JIRA_ENABLE_SPRINT_AUTOMATION default set to 0 (disabled by default; enable in pilot).
- [x] JIRA_DEFAULT_EPIC_LINK_MODE default set to epic_link.
- [ ] JIRA_DEFAULT_BOARD_ID finalized for pilot board.

## Jira Pilot Validation

- [x] Jira project key for current pull path identified: HE.
- [x] Story and Epic issue types exist.
- [x] Epic Link field exists: customfield_10014.
- [x] Parent field exists in global schema.
- [x] Board discovery successful.
- [ ] Board linked to HE project confirmed.
- [ ] Manage Sprints permission enabled for integration identity.

## Blockers to Resolve Before Sprint Automation

1. `MANAGE_SPRINTS_PERMISSION` is currently false for integration identity.
2. No board was returned for `projectKeyOrId=HE`; board/project linkage needs admin confirmation.

## Phase 0 Exit Gate

Phase 0 is complete for contract freeze and epic-link strategy.
Sprint automation remains blocked until board linkage and sprint permissions are confirmed.
