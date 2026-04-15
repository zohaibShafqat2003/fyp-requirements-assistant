# Gap Agent Guide

Last updated: 2026-04-14
Status: Source-of-truth guide for current implementation

## 1) What this agent does

Gap agent applies targeted remediation after validation. It patches story set quality/coverage gaps while enforcing deterministic constraints and role governance.

Primary output:
- patched stories list
- optional patch metadata

## 2) Where it lives (MAF and AF)

MAF deterministic implementation:
- apps/api/maf/agents/gap_agent.py

AF wrapper:
- apps/api/af/agents/gap_agent.py

Orchestration:
- apps/api/maf/runner.py (Gap_Apply step)
- apps/api/af/runner.py
- apps/api/maf/workflow.py

Prompt asset reference:
- apps/api/prompts/v1/gap.md

## 3) Pipeline position

Node id:
- Gap_Apply

Order:
- Runs after Validate
- Iterative remediation node before Compose

## 4) Inputs

Gap agent consumes:
- gap_report
- quality_report
- stories
- domain_pack
- brief
- max_patches and max_stories controls
- rich_roles (AF/runner governance)

## 5) Output contract

Native path returns updated stories based on deterministic patching from sorted gaps.

AF wrapper returns action-based patch format:
- actions: add_story / update_story / add_tag
- patch metadata

AF actions are post-processed deterministically to produce final stories.

## 6) MAF native behavior

Implementation entry:
- run_gap_agent / apply_gap_patches in apps/api/maf/agents/gap_agent.py

Native patch behavior:
- sorts gaps by severity/type/id deterministically
- generates coverage stories per gap type with testable AC patterns
- canonicalizes story output and IDs
- applies max bounds

## 7) AF behavior

Wrapper entry:
- run_gap_agent_af in apps/api/af/agents/gap_agent.py

AF wrapper design:
- requests compact patch actions (not full free-form rewrite)
- validates action structure
- applies only safe update fields
- blocks protected field updates
- logs unknown IDs / invalid actions
- canonicalizes final stories via canonicalize_stories

Modes:
- native: use deterministic patching
- shadow: compare AF patch result to native
- active: use AF patched stories if they pass guards

## 8) MAF runner merge and floor safeguards

In apps/api/maf/runner.py Gap_Apply block:
1. native patched stories generated
2. AF node invoked
3. shadow compare trace emitted in shadow mode
4. active AF stories accepted only if count meets dynamic floor baseline
5. BA normalization and role filtering run on accepted AF stories
6. iter_no increments

This protects against partial AF outputs causing story collapse.

## 9) Governance and safety

Safety controls include:
- safe field allowlist for update_story
- protected-field blocklist behavior
- unknown story ID skip behavior
- canonical role filtering against state.rich_roles in runner

## 10) State impact and debug

Gap_Apply updates:
- state.stories
- state.iter_no

Debug endpoints:
- GET /maf/debug/state/{run_id}/Gap_Apply
- GET /maf/debug/diff/{run_id}/Gap_Apply
- GET /maf/debug/rag/{run_id}/Gap_Apply

## 11) Downstream dependencies

Compose consumes remediated stories to build final artifacts.

## 12) Relevant settings

Config sources:
- apps/api/config.py
- apps/api/af/config.py

Operational controls:
- max_patches, max_stories (node/runtime)
- AF mode and schema retry behavior

## 13) Testing references

Useful tests:
- apps/api/tests/phase10/test_phaseC_gap_agent_shadow_parity.py
- apps/api/tests/phase10/test_af_agents_use_run_with_schema.py
- apps/api/tests/debug and benchmark suites

## 14) Troubleshooting

Symptom: Gap_Apply produces too few stories.
- check dynamic AF floor logic in runner.
- inspect if AF output was ignored due to floor violation.

Symptom: update actions have no effect.
- check unknown_story_ids and invalid_actions metadata.
- verify story_id exists after canonicalization.

Symptom: role drift after patching.
- runner filters personas against state.rich_roles.
- check warnings for dropped persona stories.

Symptom: repeated low-quality patching.
- inspect gap severity ordering and generated gap-specific AC quality.
- review validator recommendations feeding gap loop.

## 15) Practical flow summary

1. Validate emits quality_report and gap_report.
2. Gap_Apply builds native patch result.
3. AF may shadow/replace with action-driven patches.
4. Runner enforces floor + role normalization.
5. Patched stories checkpointed and passed to Compose.
