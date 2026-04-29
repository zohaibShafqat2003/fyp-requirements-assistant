# UIUX Agent Guide

Last updated: 2026-04-14
Status: Source-of-truth guide for current implementation

## 1) What this agent does

UIUX agent transforms validated stories into a UIUX pack:
- screen specs
- information architecture
- UI acceptance criteria
- design tokens
- UI contracts
- risks

This agent bridges product story intent into screen-level and interaction-level contracts.

## 2) Where it lives (MAF and AF)

MAF deterministic implementation:
- apps/api/maf/agents/uiux_agent.py

AF wrapper:
- apps/api/af/agents/uiux_agent.py

Selection and orchestration:
- apps/api/maf/runner.py (UIUX_Design step)
- apps/api/af/runner.py
- apps/api/maf/workflow.py

Prompt asset reference:
- apps/api/prompts/v1/uiux.md

## 3) Pipeline position

Node id:
- UIUX_Design

Order:
- Runs after Business_Analyze
- Feeds LeadDev_Plan and Validate

## 4) Inputs

UIUX consumes:
- stories (selected subset from story selector in runner)
- context_pack
- domain_pack
- rag_hits/rag manifest context

Runner performs diversity-preserving story preselection before calling the agent.

## 5) Output contract

Primary output shape is UIUXPack model from state contracts, including:
- information_architecture
- screens
- design_tokens
- ui_acceptance_criteria
- ui_contracts
- risks

Each screen carries traceability fields such as:
- screen_id
- derived_from_story_ids
- journey
- permissions_required
- states
- ui_acceptance_criteria

## 6) MAF native behavior

Implementation entry:
- run_uiux_agent in apps/api/maf/agents/uiux_agent.py

Native behavior includes:
- builds screens from story set deterministically
- enforces screen caps using round-robin selection
- creates ui_contracts derived from screens
- applies role permission validation against key_personas

## 7) AF behavior

Wrapper entry:
- run_uiux_agent_af in apps/api/af/agents/uiux_agent.py

AF wrapper enforces:
- strict schema output via run_with_schema
- role governance for permissions_required
- required top-level keys and screen contract rules
- screen coverage across journeys

Post-processing in AF wrapper includes:
- cap screens to hard limit
- assign missing journey values
- fill ui_contracts when missing/under-populated

## 8) MAF runner merge and guards

In apps/api/maf/runner.py for UIUX_Design:
1. stories are subset-selected (story selector)
2. native UIUX pack is generated
3. AF node runs (shadow/active)
4. active AF output may replace native
5. runner canonicalizes permissions_required to brief-governed canonical roles
6. runner enforces guards on:
   - screen count hard limit
   - total UI AC hard limit

## 9) Governance and role safety

Role governance is strict for screen permissions:
- non-canonical roles are dropped/warned
- pseudo roles are disallowed in later downstream validations

References:
- apps/api/maf/agents/normalize_guard.py
- apps/api/maf/runner.py UIUX block

## 10) State effects and debug

UIUX updates:
- state.uiux_pack

Debug endpoints:
- GET /maf/debug/state/{run_id}/UIUX_Design
- GET /maf/debug/diff/{run_id}/UIUX_Design
- GET /maf/debug/rag/{run_id}/UIUX_Design

Runner emits thread logs with selected story/journey counts.

## 11) Downstream dependencies

LeadDev uses UIUX pack for:
- UI contracts and endpoint mapping context

Validator uses UIUX pack for:
- cross-artifact checks
- role catalog consistency checks

## 12) Relevant flags and constants

UIUX selection/limits are controlled by constants in:
- apps/api/maf/agents/story_selector.py
- apps/api/maf/agents/uiux_agent.py

RAG behavior still governed by global MAF RAG settings in config.

## 13) Testing references

Useful tests:
- apps/api/tests/phase10/test_af_agents_use_run_with_schema.py
- apps/api/tests/debug/test_maf_debug_read_apis.py
- benchmark/debug suites for end-to-end validation

## 14) Troubleshooting

Symptom: Too many screens produced.
- Check round-robin cap and hard limit guard traces.
- Verify select_screens_round_robin behavior.

Symptom: Screens missing journey.
- AF post-processing assigns missing journeys from known cycle.
- Check uiux.screens_journey_assigned trace.

Symptom: Invalid permission roles on screens.
- Check allowed roles from context_pack.key_personas/rich_roles.
- Inspect runner warnings for dropped roles.

Symptom: Missing ui_contracts.
- AF wrapper can synthesize contracts when omitted.
- Ensure screen list has valid IDs and names.

## 15) Practical flow summary

1. stories are selected for UIUX diversity.
2. native UIUX pack generated.
3. AF may shadow or replace.
4. permissions and limits normalized/guarded.
5. state.uiux_pack checkpointed for LeadDev and Validate.

## 16) Sprint 6 Output Selection Trace

Sprint 6 adds a UIUX-specific runner trace event emitted from `UIUX_Design`:

- trace type: `runner.uiux_output_selected`
- emitter: `uiux_agent`
- location: `apps/api/maf/runner.py`

Purpose:
- make source selection explicit (`native`, `af`, `fallback_native`)
- show AF validation outcome before active adoption
- provide compact summaries for native/AF/selected outputs

Trace payload fields:
- `node_id`
- `af_mode` (`native` | `shadow` | `active`)
- `selected_source` (`native` | `af` | `fallback_native`)
- `fallback_reason` (`af_uiux_validation_failed` | `af_uiux_not_available` | `null`)
- `native_summary` (from `summarize_uiux_pack`)
- `af_summary` (from `summarize_uiux_pack`, nullable)
- `af_validation` (from `validate_uiux_pack`, nullable)
- `selected_validation` (from `validate_uiux_pack`)

Example shape:

```json
{
  "type": "runner.uiux_output_selected",
  "data": {
    "node_id": "UIUX_Design",
    "af_mode": "active",
    "selected_source": "fallback_native",
    "fallback_reason": "af_uiux_validation_failed",
    "native_summary": {
      "present": true,
      "screen_count": 11,
      "contract_count": 11
    },
    "af_summary": {
      "present": true,
      "screen_count": 10,
      "contract_count": 10
    },
    "af_validation": {
      "ok": false,
      "mapping_coverage": 0.83,
      "problem_count": 4
    },
    "selected_validation": {
      "ok": true,
      "mapping_coverage": 0.92,
      "problem_count": 0
    }
  }
}
```
