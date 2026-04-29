# Sprint 6.1 Guide - UIUX Strict Coverage and Traceability

## Objective
Stabilize UIUX selection so only repaired and strictly validated output is persisted, while maintaining grouped screens and complete selected-story traceability.

## Problems Addressed
1. AF/native packs could pass with blank IDs and weak grounding.
2. Coverage checks were too light for selected stories.
3. Composer output looked good but hid coverage/debug truth.
4. Runner did not enforce strict `repair -> validate -> select -> persist` contract.

## Implementation Plan
1. Add deterministic repair utilities:
- `apps/api/maf/agents/uiux_repair.py`
- `repair_uiux_pack_from_stories(...)`
- `backfill_unmapped_stories_into_grouped_screens(...)`
2. Enforce strict validator:
- `apps/api/maf/agents/uiux_validator.py`
- coverage metrics + detailed problem taxonomy
3. Update UIUX runner stage:
- all-story scope in `depth=detailed` or `output_pack=full`
- strict validation for native/AF/selected packs
- AF selected only when strict validation passes in active mode
- fail-fast when selected pack is invalid
- persist only selected repaired pack
4. Expand thread/trace debug payload:
- include coverage scope, mapped/unmapped counts, validation summaries
5. Upgrade composer:
- top summary table
- per-screen trace fields (`screen_id`, grounding, evidence, story refs)
6. Add strict tests under `apps/api/tests/sprint6`.

## Test Matrix
1. `PYTHONPATH=apps/api .venv/Scripts/python.exe -m pytest apps/api/tests/sprint6/test_uiux_strict_validation.py -q`
2. `PYTHONPATH=apps/api .venv/Scripts/python.exe -m pytest apps/api/tests/sprint6 -q`
3. `PYTHONPATH=apps/api .venv/Scripts/python.exe -m pytest apps/api/tests/debug/test_maf_debug_read_apis.py -q`

## Acceptance Checklist
- `story_mapping_coverage == 1.0` for selected stories.
- no blank `screen_id` or `contract_id`.
- screens/contracts grounded as `supported` when evidence exists.
- runner thread includes source/fallback + compact validation details.
- composer exposes coverage summary and per-screen trace fields.
