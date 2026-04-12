# Jira Phase 0 Board and Permission Validation Evidence

Date: 2026-03-21
Environment: Jira Cloud (team-fyp.atlassian.net)
Pilot project tested: HE

## Evidence Summary

Project lookup:
- project_id=10033
- key=HE
- name=he

Boards (global listing):
- board_id=1 | name=SCRUM board | type=simple | location.projectKey=SCRUM
- board_id=34 | name=FYP board | type=simple | location.projectKey=FYP

Boards filtered by HE:
- board_count_he=0

Issue type checks:
- Story exists
- Epic exists

Epic linkage field checks:
- Epic Link exists: customfield_10014
- Parent exists: parent
- Parent Link exists: customfield_10018

Create meta checks for HE + Story:
- has_parent=false
- epic_link_candidates=none_detected in create-meta payload

Permission checks (explicit mypermissions for project HE):
- CREATE_ISSUES=True
- BROWSE_PROJECTS=True
- EDIT_ISSUES=True
- MANAGE_SPRINTS_PERMISSION=False

## Interpretation

1. Epic linkage strategy should default to epic_link mode for this project context.
2. Sprint automation is not yet ready for HE due to missing Manage Sprints permission.
3. Board linkage for HE is not currently discoverable via `projectKeyOrId=HE` and requires Jira admin confirmation.

## Required Admin Actions

1. Grant Manage Sprints permission to the integration user/token identity.
2. Confirm the target board for HE and provide its board_id.
3. Verify that HE stories can be added to the chosen board's sprint.

## Revalidation Commands

PowerShell commands used (redacted for token safety):

```powershell
# Project lookup
GET /rest/api/3/project/HE

# Board listing
GET /rest/agile/1.0/board?maxResults=20
GET /rest/agile/1.0/board?projectKeyOrId=HE&maxResults=20

# Permission check
GET /rest/api/3/mypermissions?permissions=CREATE_ISSUES,BROWSE_PROJECTS,EDIT_ISSUES,MANAGE_SPRINTS_PERMISSION&projectKey=HE

# Field checks
GET /rest/api/3/field/search?query=Epic
GET /rest/api/3/field/search?query=Epic%20Link
GET /rest/api/3/field/search?query=Parent
GET /rest/api/3/issue/createmeta?projectKeys=HE&issuetypeNames=Story&expand=projects.issuetypes.fields
```
