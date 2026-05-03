# Sprint 12.2 Implementation Plan

## Flow-Targeted AF Generation and Semantic Winner Selection

## Goal

Make required flow count drive BA generation targets and enforce standalone, persona-correct, capability-correct flow stories so AF can be selected safely without native+repair inflation.

## Problems Addressed

- AF prompt currently allows capability-level coverage and flow merging.
- target policy is persona-driven but not flow-driven.
- runner UI contract target is too low for rich flow briefs.
- AF/native comparison can favor structural quality over semantic correctness.
- native fallback can become generic + appended flow repairs (inflated counts).

## Implementation Order

### 1) Flow-based Story Target Policy (`business_analyst.py`)

- Add `_ba_stories_per_flow()` (`BA_STORIES_PER_FLOW`, default `1`).
- Add `_story_target_from_flows(required_flow_count, persona_count, max_stories, stories_per_flow)`.
- Replace persona-only target bump with flow+persona policy:
  - `target_min >= max(required_flow_count, persona_count)`
  - `target_recommended >= required_flow_count * stories_per_flow`
  - `target_final_generation_limit >= target_recommended`

### 2) Prompt Contract: Per-Flow Standalone Coverage (`business_analyst.py`)

- Replace capability-block coverage language with explicit flow-matrix contract:
  - at least `stories_per_flow` story per required flow
  - standalone per flow
  - one primary `selected_flow_ref` per story in rich flow mode
- Include preferred persona hints per flow in prompt block.

### 3) AF Runtime Instructions Alignment (`business_analyst.py`)

- In `run_business_analyst_agent_af(...)`, update `_story_target_meta` using the same flow-target policy.
- Strengthen instruction section:
  - flow-level standalone coverage
  - actor consistency
  - no unrelated multi-flow merges.

### 4) Runner Coverage Contract Target (`runner.py`)

- In BA step prompt-context logging, replace generic `target_stories` formula with:
  - `required_flow_count * stories_per_flow` (fallback to legacy only when no flow matrix).

### 5) Stricter Specificity Scoring (`runner.py`)

- Upgrade `_ba_story_specificity_score` to include:
  - bonuses for `capability_name`, `selected_flow_refs`, `integrations`
  - penalties for empty flow/capability and generic phrases.

### 6) Native Fallback De-Inflation (`runner.py`)

- When selected source is native fallback and flow matrix exists:
  - use flow-grounded baseline set (not generic native + appended flow stories).

### 7) Tests

- Add tests for:
  - flow target policy (`stories_per_flow=1/2`).
  - generic story specificity penalty.
  - runner `target_stories` reflects flow policy when rich flow matrix exists.

## Acceptance Criteria

- For a 22-flow rich brief and `BA_STORIES_PER_FLOW=1`:
  - `target_recommended >= 22`
  - AF prompt explicitly requires standalone flow stories
  - selected flow refs are one-primary-flow in rich flow mode
  - no native+append inflation behavior.

- For `BA_STORIES_PER_FLOW=2`:
  - `target_recommended >= 44`.

- Semantic selection remains strict:
  - AF selected only when semantic report passes.
