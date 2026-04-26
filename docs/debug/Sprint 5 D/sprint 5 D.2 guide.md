# Sprint 5D.2 — Complete Fix Guide

## Remove double-fallback in BA and make runner the only source selector

Yes — the problem you found is the right one.

The BA state shows AF was called, returned output, and passed schema, but still ended up as `af_fallback_to_native`, while AF/native previews look the same and quality compare stayed empty. That is exactly what you would expect from an AF self-fallback + runner fallback chain.

## Fix goal

Make this true:

- AF agent generates AF candidate output and reports diagnostics.
- Runner is the only place allowed to choose:
- AF
- fallback to native

And remove this bad path:

- AF decides it is bad.
- AF swaps itself to native.
- Runner sees fallback flag.
- Runner falls back again.

## 1. What is broken now

### Current bad flow

```text
AF draft
  ↓
AF internal quality check
  ↓
AF swaps payload to native
  ↓
AF returns fallback_applied=true
  ↓
Runner sees fallback_applied
  ↓
Runner forces af_fallback_to_native
```

### Why this is wrong

The runner never gets a real AF candidate to compare.

That explains why your state shows:

- `ba_source = "af_fallback_to_native"`
- `af_called = true`
- `af_returned = true`
- `af_schema_valid = true`
- `ba_quality_compare` all zeros
- `ba_quality_breakdown` empty

## 2. Correct target architecture

### New flow

```text
Native BA candidate
AF BA candidate
        ↓
Runner validates both
        ↓
Runner compares quality
        ↓
Runner selects final source
```

### Rule

Only the runner may set:

- `ba_source`
- `ba_fallback_reason`
- final selected stories

AF may report diagnostics, but AF must not replace itself with native.

## 3. Files to change

### Primary files

- `apps/api/af/agents/business_analyst.py`
- `apps/api/maf/runner.py`

### Optional supporting files

- any BA quality scoring helper
- any AF schema/normalization helper if status shape needs cleanup

## 4. Fix `apps/api/af/agents/business_analyst.py`

### Step 4.1 — Stop AF from swapping to native stories

Find the block where AF does:

- compute `_quality_bad`
- if bad:
- `stories_list = generate_stories(...)`
- `_af_fallback_reason = "af_quality_failed"`

This must change.

### Replace with

If AF quality is weak:

- keep the AF-generated stories as AF output
- return quality diagnostics
- do not call native generation inside AF

Old behavior:

```python
if _quality_bad:
    stories_list = generate_stories(...)
    _af_fallback_reason = "af_quality_failed"
    _fallback_applied = True
```

New behavior:

```python
if _quality_bad:
    _af_fallback_reason = "af_quality_failed"
    _fallback_applied = False   # important
    # keep AF stories_list unchanged
```

### Step 4.2 — Return diagnostics, not replacement

AF BA should return a contract like:

```python
{
    "stories": af_stories,
    "derived_nfrs": af_derived_nfrs,
    "af_status": {
        "mode": "active",
        "quality_passed": not _quality_bad,
        "fallback_applied": False,
        "fallback_reason": "af_quality_failed" if _quality_bad else None,
        "quality_signals": _quality,
    }
}
```

Important:

`fallback_applied` should almost always be `False` now.

AF is no longer allowed to apply fallback itself.

### Step 4.3 — Replace `any(v > 0 ...)` with graded quality

Current rule is too strict.

Bad:

```python
_quality_bad = any(v > 0 for v in _quality.values())
```

That means one weak signal kills AF.

Better: split signals into:

- critical failures
- soft quality penalties

Example:

```python
critical_failures = [
    "schema_invalid",
    "invalid_persona",
    "invalid_journey",
    "nfr_leakage_critical",
]

critical_bad = any(_quality.get(k, 0) > 0 for k in critical_failures)

soft_penalty = sum(v for k, v in _quality.items() if k not in critical_failures)

_quality_bad = critical_bad
_af_quality_score = max(0.0, 1.0 - soft_penalty * 0.1)
```

Meaning:

- critical issues can still hard-fail
- soft issues become scoring input for runner comparison

### Step 4.4 — Return raw AF preview early

Capture AF output immediately after generation, before normalization or mutation.

```python
af_raw_preview = {
    "titles": [s.get("title") for s in af_stories[:5]],
    "first_story": {
        "title": af_stories[0].get("title"),
        "story": af_stories[0].get("story"),
        "journey": af_stories[0].get("journey"),
        "persona": af_stories[0].get("persona"),
        "ac": af_stories[0].get("ac", [])[:3],
    } if af_stories else None,
}
```

Return that with AF payload.

## 5. Fix `apps/api/maf/runner.py`

### Step 5.1 — Remove hard short-circuit on AF self-fallback

Current branch does:

```python
if af_status.fallback_applied:
    ba_source = "af_fallback_to_native"
    _candidate_from_af = False
```

That is the second fallback.

Replace with:

Runner should ignore `fallback_applied` for selection, or treat it as diagnostic only.

New behavior:

```python
af_status = af_result.get("af_status", {})
af_quality_passed = af_status.get("quality_passed", True)
af_quality_signals = af_status.get("quality_signals", {})
```

Runner should still compare AF candidate if:

- AF returned stories
- AF schema valid
- AF normalization valid enough to produce candidate

### Step 5.2 — Build both candidates explicitly

Always keep two separate candidate objects:

```python
native_candidate = {
    "stories": native_stories,
    "derived_nfrs": native_derived_nfrs,
    "source": "native",
}

af_candidate = {
    "stories": af_stories,
    "derived_nfrs": af_derived_nfrs,
    "source": "af",
    "quality_signals": af_quality_signals,
}
```

Do not overwrite one with the other before comparison.

### Step 5.3 — Normalize both, then compare

Runner should perform:

1. native BA generation
2. AF BA generation
3. AF schema validation
4. AF normalization
5. quality scoring on native
6. quality scoring on AF
7. select winner

Example:

```python
native_breakdown = score_ba_output(native_candidate, context_pack, allowed_roles)
af_breakdown = score_ba_output(af_candidate, context_pack, allowed_roles)

native_score = aggregate_ba_score(native_breakdown)
af_score = aggregate_ba_score(af_breakdown)
```

### Step 5.4 — Use runner-only selection

Example rule:

```python
if af_score >= native_score + threshold:
    selected = af_candidate
    ba_source = "af_llm"
    ba_fallback_reason = None
else:
    selected = native_candidate
    ba_source = "af_fallback_to_native"
    ba_fallback_reason = "af_quality_failed"
```

You can allow ties to prefer native for determinism.

## 6. Implement real quality scoring in runner

Current state shows:

- `af_score = 0.0`
- `native_score = 0.0`
- empty breakdown

So scorer is either not running or returns defaults.

### Step 6.1 — Add `score_ba_output()`

Use deterministic scoring:

```python
def score_ba_output(candidate, context_pack, allowed_roles):
    stories = candidate.get("stories", [])

    return {
        "coverage": score_coverage(stories, context_pack),
        "governance": score_governance(stories, allowed_roles, context_pack),
        "nfr_separation": score_nfr_separation(stories, candidate.get("derived_nfrs", [])),
        "ac_diversity": score_ac_diversity(stories),
        "story_specificity": score_story_specificity(stories),
        "traceability": score_traceability(stories),
        "evidence_quality": score_evidence_quality(stories),
    }
```

### Step 6.2 — Add `aggregate_ba_score()`

```python
def aggregate_ba_score(breakdown):
    weights = {
        "coverage": 0.20,
        "governance": 0.20,
        "nfr_separation": 0.10,
        "ac_diversity": 0.15,
        "story_specificity": 0.15,
        "traceability": 0.10,
        "evidence_quality": 0.10,
    }
    return round(sum(breakdown[k] * weights[k] for k in weights), 4)
```

## 7. Populate quality error reasons

### Step 7.1 — Derive explicit reasons when AF loses

```python
quality_errors = []

for key in native_breakdown:
    if af_breakdown.get(key, 0) < native_breakdown.get(key, 0):
        quality_errors.append(f"{key}_below_native")
```

### Step 7.2 — Store them

```python
state["ba_af_quality_errors"] = quality_errors
state["ba_quality_breakdown"] = {
    "native": native_breakdown,
    "af": af_breakdown,
}
state["ba_quality_compare"] = {
    "native_score": native_score,
    "af_score": af_score,
    "delta": round(af_score - native_score, 4),
    "winner": "af" if selected["source"] == "af" else "native",
    "threshold": threshold,
}
```

## 8. Fix preview capture timing

Current AF/native previews are identical, likely captured too late.

### Step 8.1 — Capture AF preview immediately after AF return

Before:

- compatibility adapter
- normalization
- fallback
- comparison

### Step 8.2 — Capture native preview immediately after native generation

Same rule.

This ensures previews reflect true candidate outputs, not post-selection state.

## 9. Clarify `af_normalized`

Current state is confusing:

- `af_schema_valid = true`
- `af_normalized = false`
- no normalization errors

Fix options:

### Option A — Rename it

Rename `af_normalized` to `af_selected_after_normalization`.

### Option B — Keep name, fix semantics

Only set `af_normalized = false` when normalization truly fails.

Recommended:

- keep `af_schema_valid`
- add `af_candidate_built`
- add `af_selected`

Example:

```python
"af_candidate_built": True,
"af_selected": False,
```

That is much clearer.

## 10. Update terminal logs

### Current problem

You only see `AF_QUALITY_FAILED`, but not why.

### New terminal output

```text
[BA][MODE=ACTIVE][SOURCE=AF_FALLBACK_TO_NATIVE][REASON=AF_QUALITY_FAILED]
af_score=0.74 native_score=0.83 delta=-0.09
failed_checks=ac_diversity_below_native,story_specificity_below_native
```

If AF wins:

```text
[BA][MODE=ACTIVE][SOURCE=AF_LLM]
af_score=0.86 native_score=0.82 delta=0.04
```

## 11. Add tests

### `test_ba_af_no_internal_fallback.py`

Ensure AF BA never swaps to native internally.

Expected:

- `fallback_applied == False`
- returned stories are AF candidate stories

### `test_ba_runner_compares_af_and_native.py`

Ensure runner computes:

- `ba_quality_compare`
- `ba_quality_breakdown`

### `test_ba_quality_errors_present_on_af_loss.py`

If fallback reason is `af_quality_failed`, then:

- `ba_af_quality_errors` must not be empty

### `test_ba_previews_are_true_candidates.py`

Ensure AF preview is captured before runner selection.

### `test_ba_source_selected_only_by_runner.py`

Ensure `ba_source` is set only in runner logic.

## 12. Suggested implementation order

### Phase 1 — remove double fallback

1. Stop AF from generating native fallback internally.
2. Return AF diagnostics only.
3. Remove runner short-circuit on `fallback_applied`.

### Phase 2 — make scoring real

4. Implement `score_ba_output()`.
5. Implement `aggregate_ba_score()`.
6. Populate `ba_quality_compare`.
7. Populate `ba_quality_breakdown`.
8. Populate `ba_af_quality_errors`.

### Phase 3 — make debug trustworthy

9. Move AF/native preview capture earlier.
10. Clarify `af_normalized`.
11. Improve terminal logs.
12. Add tests.

## 13. Success criteria

You are done when a BA run clearly shows one of these:

### AF wins

- `ba_source = "af_llm"`
- non-zero AF/native scores
- populated breakdown
- no fallback reason

### Native wins

- `ba_source = "af_fallback_to_native"`
- non-zero AF/native scores
- non-empty `ba_af_quality_errors`
- previews show true AF vs native differences

## Final recommendation

This is not a redesign.
It is a control-flow cleanup + scoring activation fix.

Key principle:

- AF agent should generate and report.
- Runner should compare and select.
- AF agent should not self-fallback to native.

That is the complete fix.

One useful next step is turning this into exact code-level pseudocode for the two files you named so implementation is direct.
