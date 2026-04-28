# Sprint 5D Debug Guide

## Find the exact reason AF loses to native in `Business_Analyze`

You have already solved the first half:

- AF is running.
- AF is returning output.
- Schema is valid.
- Fallback is explicit.
- Final source is visible as `af_fallback_to_native` with `af_quality_failed`.

Now the job is to make the quality failure explainable.

## Goal

Find the exact answer to this question:

Why did AF lose the quality gate even though it returned 20 stories with the same coverage counts as native?

## Expected outcome

After this debug work, each BA run should clearly tell you:

- AF score vs native score.
- Which quality checks AF failed.
- Which stories or fields caused failure.
- Whether the issue is:
- AC repetition
- Weak specificity
- Lower traceability quality
- NFR leakage
- Weaker evidence use
- Quality delta too small
- Or something else

## 1. Confirm current baseline

From the latest BA state:

- `ba_source = af_fallback_to_native`
- `ba_fallback_reason = af_quality_failed`
- `af_called = true`
- `af_returned = true`
- `af_schema_valid = true`
- `af_quality_passed = false`
- No normalization errors

Do not debug schema or normalization first. Debug the quality scoring path.

## 2. Find where BA quality decision is made

### Files to inspect first

- `apps/api/maf/runner.py`
- `apps/api/af/agents/business_analyst.py`
- `apps/api/maf/agents/business_analyst.py`

Also inspect helper code used by runner for:

- Normalization
- Comparison
- Quality gating
- Scoring
- Coverage validation
- Story linting

### What to locate

Find the code block that decides AF vs native selection, for example:

```python
if af_quality_passed:
    select_af()
else:
    fallback_to_native()
```

Identify:

- Where AF and native are compared.
- Which metrics are used.
- Which threshold triggers `af_quality_failed`.

## 3. Add a dedicated BA quality comparison object

Persist this in BA state:

```json
{
  "ba_quality_compare": {
    "native_score": 0.0,
    "af_score": 0.0,
    "delta": 0.0,
    "winner": "native",
    "threshold": 0.05
  }
}
```

Why:

- It shows whether AF was close.
- It shows whether AF lost badly.
- It shows whether the gate is too strict.

## 4. Add category-level quality breakdown

Persist this:

```json
{
  "ba_quality_breakdown": {
    "native": {
      "coverage": 1.0,
      "governance": 1.0,
      "schema": 1.0,
      "nfr_separation": 1.0,
      "ac_diversity": 0.80,
      "story_specificity": 0.84,
      "traceability": 0.79,
      "evidence_quality": 0.76
    },
    "af": {
      "coverage": 1.0,
      "governance": 1.0,
      "schema": 1.0,
      "nfr_separation": 1.0,
      "ac_diversity": 0.61,
      "story_specificity": 0.72,
      "traceability": 0.68,
      "evidence_quality": 0.70
    }
  }
}
```

Minimum categories:

- `coverage`
- `governance`
- `nfr_separation`
- `ac_diversity`
- `story_specificity`
- `traceability`
- `evidence_quality`

## 5. Add explicit `ba_af_quality_errors`

Persist:

```json
{
  "ba_af_quality_errors": [
    "ac_diversity_below_native",
    "story_specificity_below_threshold",
    "trace_hint_quality_below_native"
  ]
}
```

Use deterministic, machine-readable error tokens. Recommended set:

- `coverage_below_threshold`
- `coverage_below_native`
- `governance_violation_detected`
- `nfr_separation_failed`
- `ac_diversity_below_threshold`
- `ac_diversity_below_native`
- `story_specificity_below_threshold`
- `story_specificity_below_native`
- `traceability_below_native`
- `evidence_quality_below_native`
- `quality_delta_below_threshold`

## 6. Add per-story comparison diagnostics

Persist sampled per-story differences:

```json
{
  "ba_story_quality_samples": [
    {
      "slot": 0,
      "native_title": "Patient Schedule Appointment",
      "af_title": "Patient Schedule Appointment",
      "native_scores": {
        "ac_diversity": 0.9,
        "specificity": 0.85
      },
      "af_scores": {
        "ac_diversity": 0.6,
        "specificity": 0.74
      },
      "winner": "native",
      "reasons": [
        "ac_diversity_below_native"
      ]
    }
  ]
}
```

Why:

- Reveals whether AF is weaker overall.
- Reveals whether only a few weak stories drag AF down.

## 7. Capture true raw AF sample before normalization

Current summary-level fields can hide content differences. Add raw previews:

```json
{
  "ba_af_raw_preview": {
    "titles": ["...", "...", "..."],
    "first_story": {
      "title": "...",
      "story": "...",
      "journey": "...",
      "persona": "...",
      "ac": ["...", "..."]
    }
  }
}
```

Also add native preview:

```json
{
  "ba_native_preview": {
    "titles": ["...", "...", "..."],
    "first_story": {
      "title": "...",
      "story": "...",
      "journey": "...",
      "persona": "...",
      "ac": ["...", "..."]
    }
  }
}
```

Why:

- Enables direct pre-selection comparison.

## 8. Instrument quality scoring code

Where AF vs native scoring happens, persist every component:

```python
native_breakdown = score_ba_output(native_output)
af_breakdown = score_ba_output(af_output)

native_score = aggregate_ba_score(native_breakdown)
af_score = aggregate_ba_score(af_breakdown)

quality_errors = []

if af_breakdown["ac_diversity"] < native_breakdown["ac_diversity"]:
    quality_errors.append("ac_diversity_below_native")
if af_breakdown["story_specificity"] < native_breakdown["story_specificity"]:
    quality_errors.append("story_specificity_below_native")
if af_breakdown["traceability"] < native_breakdown["traceability"]:
    quality_errors.append("traceability_below_native")

state["ba_quality_breakdown"] = {
    "native": native_breakdown,
    "af": af_breakdown,
}
state["ba_quality_compare"] = {
    "native_score": native_score,
    "af_score": af_score,
    "delta": af_score - native_score,
    "winner": "af" if af_score >= native_score else "native",
    "threshold": 0.05,
}
state["ba_af_quality_errors"] = quality_errors
```

## 9. Improve terminal quality failure logs

Current log is too coarse:

`REASON=AF_QUALITY_FAILED`

Upgrade to include scores and failed checks:

```text
[BA][MODE=ACTIVE][SOURCE=AF_FALLBACK_TO_NATIVE][REASON=AF_QUALITY_FAILED] af_score=0.74 native_score=0.83 delta=-0.09 failed_checks=ac_diversity_below_native,story_specificity_below_native
```

Why:

- Faster debugging without reopening full state payloads.

## 10. Add quality comparison trace event

Emit a deterministic event:

```json
{
  "type": "runner.ba_quality_compare",
  "af_score": 0.74,
  "native_score": 0.83,
  "delta": -0.09,
  "winner": "native",
  "errors": [
    "ac_diversity_below_native",
    "story_specificity_below_native"
  ]
}
```

Useful for:

- Logs
- Replay
- Debugging
- Dashboards

## 11. Write tests for debug instrumentation

Create focused tests:

- `test_ba_quality_compare_persisted.py`
- `test_ba_quality_failure_reason_specific.py`
- `test_ba_quality_log_output.py`
- `test_ba_raw_preview_persisted.py`

Checks to include:

- State contains `ba_quality_compare`, `ba_quality_breakdown`, `ba_af_quality_errors`.
- If AF loses, `ba_fallback_reason = af_quality_failed`.
- `ba_af_quality_errors` is non-empty on quality fallback.
- Terminal/log contains AF score, native score, failed checks.
- AF raw preview and native preview are persisted.

## 12. Re-run one controlled benchmark

Use the same hospital benchmark so only debug instrumentation changes.

Inspect:

- `GET /maf/debug/state/{run_id}/Business_Analyze`
- Terminal logs
- BA thread summary (if extended)

After rerun, you must answer:

Not only:

- "AF quality failed"

But:

- "AF lost because AC diversity and story specificity were below native by X amount."

## 13. Recommended implementation order

1. Find quality gate code in runner.
2. Add `ba_quality_compare`.
3. Add `ba_quality_breakdown`.
4. Add `ba_af_quality_errors`.
5. Add `ba_af_raw_preview` and `ba_native_preview`.
6. Improve terminal fallback logs with scores + failed checks.
7. Add quality comparison trace event.
8. Add tests.
9. Re-run hospital benchmark.

## 14. What not to do yet

Do not:

- Remove fallback.
- Loosen quality gate blindly.
- Rewrite AF prompts before knowing exact failure.
- Add full AF refinement loops yet.

First make failure fully visible.

## Final outcome

After Sprint 5D debug work, each BA run should show:

- Whether AF lost.
- By how much AF lost.
- Which quality categories AF failed.
- Which sample stories reveal the problem.

This enables targeted AF fixes instead of guesswork.
