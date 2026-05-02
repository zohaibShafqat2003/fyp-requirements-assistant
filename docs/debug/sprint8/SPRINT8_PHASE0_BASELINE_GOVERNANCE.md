# Sprint 8/9 Phase 0 Baseline

Date: 2026-04-30  
Branch: `sprint-8-9-governance-loop`  
Reference run: `01e9ff1b-76bc-49ff-92d5-c25f2f0c02f6`

## Baseline Snapshot

### Validate #1
- `stories`: 42
- `decision`: `gap_apply`
- `quality_score`: `0.73`
- `gaps_count`: 4
- Missing NFR categories: `availability`, `performance`, `reliability`, `scalability`

### Gap_Apply
- `stories_before`: 42
- `stories_after`: 45
- `story_delta`: +3
- Patch effect: coverage partially improved but new low-quality stories introduced.

### Validate #2
- `quality_score_prev`: `0.73`
- `quality_score_new`: `0.522727`
- `quality_delta`: `-0.2073`
- `gaps_count`: 1
- Remaining missing NFR category: `availability`

### Routing fields
- `last_decision`: `compose`
- `last_guard`: `poison_pill`
- `stop_reason`: `delta -0.2073 < min_quality_delta 0.05`
- `iter_no`: 1

## Baseline Acceptance Statement

This baseline is intentionally marked as **known broken** for Sprint 8/9 governance hardening:
the run proceeds to compose after GapApply even when the post-gap quality score regresses materially.
