---
name: Validator Gap Runner Fixes
overview: Fix 13 identified issues across the Validator, Gap Agent, and Runner pipeline covering dedupe ordering, AF type safety, canonicalization caps, update field protection, silent failures, dynamic floors, field name normalization, mock-mode parity, and 3 extra hardening steps.
todos:
  - id: fix-4-canonicalize-cap
    content: Fix broken max_stories cap in both gap agents; thread state.max_stories through to call sites
    status: completed
  - id: fix-1-10-dedupe-order
    content: Dedupe first, filter story_scores to kept_ids (no empty-string IDs), recompute global_summary with strict status mapping, then compute score
    status: completed
  - id: fix-8-ac-key
    content: Drop all AC aliases (acceptance_criteria, acceptanceCriteria) in _schema_guard.py canonicalize_story_dict
    status: completed
  - id: fix-5-allowlist
    content: Add _SAFE_UPDATE_FIELDS allowlist + track blocked_updates in patch meta
    status: completed
  - id: fix-2-type-checks
    content: Strengthen AF quality_report acceptance with isinstance + normalize status/story_id values
    status: completed
  - id: fix-7-dynamic-floor
    content: Capture baseline_story_count once before VALIDATE loop; use max(5, int(0.8*baseline)) as floor in GAP_APPLY
    status: completed
  - id: fix-3-dead-code
    content: Remove dead _gr_valid variable from runner.py and add comment
    status: completed
  - id: fix-6-unknown-ids
    content: Track unknown_story_ids + invalid_ops + blocked_updates in _apply_af_gap_actions patch meta
    status: completed
  - id: fix-9-mock-parity
    content: Rewrite GapAFAgent._forced_response_text to emit actions format so mock runs through _apply_af_gap_actions
    status: completed
  - id: fix-11-stable-order
    content: Ensure story list is deterministically sorted (journey, persona, id) after every GAP_APPLY
    status: completed
  - id: fix-12-idempotent-dedupe
    content: Run lightweight stable-id dedupe after _apply_af_gap_actions to block add_story reintroducing duplicates
    status: completed
  - id: fix-13-action-validation
    content: Validate each action dict (op present, required keys exist, fields is dict) before applying; log malformed actions in patch meta
    status: completed
isProject: false
---

# Validator + Gap + Runner — 13-Issue Fix Plan

## Files Changed

- `[apps/api/maf/runner.py](apps/api/maf/runner.py)` — fixes 1/10, 2, 3, 7
- `[apps/api/af/agents/gap_agent.py](apps/api/af/agents/gap_agent.py)` — fixes 4, 5, 6, 9, 11, 12, 13
- `[apps/api/maf/agents/gap_agent.py](apps/api/maf/agents/gap_agent.py)` — fix 4 (same canonicalize bug in native agent)
- `[apps/api/maf/agents/_schema_guard.py](apps/api/maf/agents/_schema_guard.py)` — fix 8 (drop all stale AC alias keys)

---

## Fix 1 + 10 — Dedupe FIRST, filter `story_scores`, strict status recount (`runner.py`)

Current broken order in the `VALIDATE` step (~lines 1689–1724):

1. Patch `global_summary` using `len(state.stories)` — pre-dedupe count
2. Compute quality score
3. Call `_apply_dedupe_merges()` — stories shrink
4. Write state — totals now stale

### Tweak A — filter empty IDs from `kept_ids`

```python
# Bad — "" can accidentally match malformed story_scores:
kept_ids = {str(s.get("id") or "") for s in deduped_stories}

# Good — exclude empty strings:
kept_ids = {sid for sid in (str(s.get("id") or "") for s in deduped_stories) if sid}
```

### Tweak B — strict status normalization when recounting

Use a strict alias map instead of bare `.lower()` to handle LLM format drift:

```python
def _norm_status(raw: str) -> str:
    v = str(raw).strip().lower()
    if v in ("pass", "passed"):    return "pass"
    if v in ("warn", "warning", "warned"): return "warn"
    if v in ("fail", "failed"):    return "fail"
    return ""
```

### Full corrected VALIDATE block

```python
# 1. Dedupe first — stories are the ground truth
deduped_stories = _apply_dedupe_merges(list(state.stories or []), gap_report)
kept_ids = {sid for sid in (str(s.get("id") or "") for s in deduped_stories) if sid}

# 2. Filter story_scores to kept IDs only
_ss_raw = quality_report.get("story_scores") or []
filtered_ss = [
    sq for sq in _ss_raw
    if isinstance(sq, dict) and str(sq.get("story_id") or "") in kept_ids
]
quality_report["story_scores"] = filtered_ss

# 3. Recompute global_summary from filtered scores (strict status map)
_gs = quality_report.get("global_summary")
if isinstance(_gs, dict):
    _gs["total_stories"] = len(deduped_stories)
    _gs["passed"] = sum(1 for sq in filtered_ss if _norm_status(sq.get("status","")) == "pass")
    _gs["warned"] = sum(1 for sq in filtered_ss if _norm_status(sq.get("status","")) == "warn")
    _gs["failed"] = sum(1 for sq in filtered_ss if _norm_status(sq.get("status","")) == "fail")

# 4. Compute quality score on corrected report
prev_score = _normalize_quality_score_0_1(state.quality_score)
score = _quality_score_from_report(quality_report, gap_report=gap_report)
```

---

## Fix 2 — Strengthen AF `quality_report` acceptance type checks + normalize IDs (`runner.py`)

Current check (~line 1663):

```python
_qr_valid = isinstance(qr, dict) and "global_summary" in qr and "story_scores" in qr
```

Replace with deeper structural gate plus `story_id` normalization before membership tests:

```python
_qr_valid = (
    isinstance(qr, dict)
    and isinstance(qr.get("global_summary"), dict)
    and isinstance(qr.get("story_scores"), list)
    and all(
        isinstance(sq, dict)
        and "story_id" in sq
        and "status" in sq
        for sq in qr["story_scores"]
    )
)
# Normalize story_id to str before kept_ids membership tests (handles UUID objects)
if _qr_valid:
    for sq in qr["story_scores"]:
        sq["story_id"] = str(sq.get("story_id") or "")
        sq["status"]   = _norm_status(sq.get("status") or "")
```

---

## Fix 3 — Remove dead `_gr_valid` logic (`runner.py`)

`_gr_valid` is computed but never used. Remove and add an explanatory comment:

```python
# gap_report is always native in active mode — the LLM cannot run
# compute_coverage() deterministically. AF gap_report is intentionally ignored.
gap_report = native_gap_report
```

---

## Fix 4 — Fix broken `max_stories` cap; thread `state.max_stories` through (`runner.py`, both gap files)

`max(len(result), 50)` is a floor disguised as a cap. If the story list grows past 50 the clamp is bypassed.

### `maf/agents/gap_agent.py` — `apply_gap_patches()` (~line 176)

Add `max_stories` parameter, default `50`:

```python
def apply_gap_patches(*, gap_report, quality_report, stories, domain_pack,
                      max_patches=5, max_stories: int = 50):
    ...
    new_stories = canonicalize_stories(new_stories, max_stories=max_stories)
```

### `af/agents/gap_agent.py` — `_apply_af_gap_actions()` (~line 44)

```python
def _apply_af_gap_actions(stories, actions, *, max_stories: int = 50):
    ...
    return canonicalize_stories(result, max_stories=max_stories)
```

### `runner.py` — pass `state.max_stories` at both native and AF call sites

```python
_gap_max_stories = int(state.max_stories or 50)

# native call
native_new_stories, _native_patch = await run_gap_agent(
    ..., max_patches=5, max_stories=_gap_max_stories, ...
)

# AF acceptance
if isinstance(s, list) and len(s) >= _AF_STORY_FLOOR:
    new_stories = _apply_af_gap_actions(_stories_d, actions, max_stories=_gap_max_stories)
```

---

## Fix 5 — Add allowlist for `update_story` + track blocked updates (`af/agents/gap_agent.py`)

```python
_SAFE_UPDATE_FIELDS: frozenset[str] = frozenset({
    "title", "story", "objective", "flow",
    "ac", "acceptance_criteria", "tags", "journey", "persona",
})
```

In the `update_story` branch:

```python
safe   = {k: v for k, v in fields.items() if k in _SAFE_UPDATE_FIELDS}
blocked = [k for k in fields if k not in _SAFE_UPDATE_FIELDS]
if blocked:
    logger.warning("AF gap update_story: blocked protected fields %r on %r", blocked, sid)
target.update(safe)
# Accumulate for patch meta (see Fix 13)
blocked_updates.extend(blocked)
```

---

## Fix 6 + 13 — Full action telemetry in patch meta (`af/agents/gap_agent.py`)

`_apply_af_gap_actions` returns a `(stories, meta)` tuple. `meta` contains:

```python
meta = {
    "unknown_story_ids":   unknown_ids,      # sid not found in index
    "unknown_story_id_count": len(unknown_ids),
    "blocked_updates":     blocked_updates,   # fields rejected by allowlist
    "invalid_actions":     invalid_actions,   # missing "op" or required keys
    "invalid_action_count": len(invalid_actions),
}
```

Invalid action pre-validation (add before the `op` dispatch):

```python
invalid_actions: list[dict] = []

def _validate_action(action: dict) -> str | None:
    op = action.get("op")
    if op not in ("add_story", "update_story", "add_tag"):
        return f"unknown op {op!r}"
    if op == "add_story" and not isinstance(action.get("story"), dict):
        return "add_story missing 'story' dict"
    if op == "update_story" and not isinstance(action.get("fields"), dict):
        return "update_story missing 'fields' dict"
    if op == "add_tag" and not action.get("tag"):
        return "add_tag missing 'tag'"
    return None

for action in actions:
    err = _validate_action(action)
    if err:
        invalid_actions.append({"action": action, "error": err})
        logger.warning("AF gap invalid action skipped: %s", err)
        continue
    # ... existing op dispatch ...
```

Stored in `patch_meta` before returning from `run_gap_agent_af`:

```python
patch_meta.update(meta)
```

---

## Fix 7 — Capture baseline story count before the validate loop; use it for AF floor (`runner.py`)

The floor must not drift downward across iterations (stories shrink after dedupe).

Capture baseline **once** right after `BUSINESS_ANALYZE` completes:

```python
# In the BUSINESS_ANALYZE step, after state.model_copy(update={"stories": stories}):
state = state.model_copy(update={"stories": stories, "baseline_story_count": len(stories)})
```

Add `baseline_story_count: int | None = None` to `RunState` in `contracts.py`.

In the `GAP_APPLY` section of runner.py:

```python
_baseline = int(state.baseline_story_count or len(list(state.stories or [])))
_AF_STORY_FLOOR = max(5, int(0.8 * _baseline))
```

---

## Fix 8 — Drop ALL stale AC alias keys after normalization (`_schema_guard.py`)

`canonicalize_story_dict` already reads both aliases but only writes `ac`. Add removals for all known aliases:

```python
out["ac"] = _clamp_list(ac, max_items=max_ac)
out.pop("acceptance_criteria", None)   # LLM alias
out.pop("acceptanceCriteria", None)    # camelCase alias
```

Only remove aliases that are definitively not used as primary keys anywhere else in the pipeline (confirmed: `ac` is the canonical key in `StoryForValidation`, `contracts.py`, and all native agents).

---

## Fix 9 — Mock mode produces actions, exercises post-processor (`af/agents/gap_agent.py`)

Replace `_forced_response_text` so it emits the same `{"actions": [...], "patch": {}}` format the real LLM returns:

```python
def _forced_response_text(self, *, messages, context_items, model_config):
    payload     = context_items[0] if context_items else {}
    gap_report  = payload.get("gap_report")
    domain_pack = payload.get("domain_pack")
    max_patches = int(payload.get("max_patches") or 5)
    domain      = str((domain_pack or {}).get("domain") or "generic")

    from maf.agents.gap_agent import _sorted_gaps, _make_story_for_gap
    gaps    = _sorted_gaps(gap_report)[:max_patches]
    actions = [{"op": "add_story", "story": _make_story_for_gap(gap=g, domain=domain)}
               for g in gaps]
    # Return actions format — BaseAFAgent parses as GapAgentOut,
    # then run_gap_agent_af calls _apply_af_gap_actions (same path as real LLM).
    return json.dumps({"actions": actions, "patch": {}},
                      sort_keys=True, ensure_ascii=False, separators=(",", ":"))
```

---

## Fix 11 — Deterministic story ordering after every GAP_APPLY (`af/agents/gap_agent.py`)

`canonicalize_stories` already sorts by `(journey, persona, title, id)`. This is preserved as long as Fix 4 passes `max_stories` correctly. No separate change needed — confirmed by `_schema_guard.py` line 144–151. Document this explicitly in the function's docstring.

---

## Fix 12 — Idempotent dedupe after `_apply_af_gap_actions` (`af/agents/gap_agent.py`)

`canonicalize_stories` already deduplicates by stable ID hash (lines 131–141 of `_schema_guard.py`). Since Fix 9 routes mock mode through `_apply_af_gap_actions → canonicalize_stories`, this is covered. No separate code change needed — verified by code reading.

---

## Fix 13 — Action validation errors in patch meta

Covered in Fix 6+13 above. The `invalid_actions` list is collected before the op dispatch loop and merged into `patch_meta` at the end of `run_gap_agent_af`.

---

## Execution Order

1. Fix 4 — canonicalize cap + `max_stories` threading (both gap files + runner)
2. Fix 1+10 — dedupe-before-patch, strict status recount (runner)
3. Fix 8 — drop all AC alias keys (schema guard)
4. Fix 5 — `update_story` allowlist (AF gap)
5. Fix 6+13 — full action telemetry (AF gap)
6. Fix 2 — AF quality_report type checks + ID normalization (runner)
7. Fix 7 — baseline story count in state + dynamic floor (contracts + runner)
8. Fix 3 — remove dead `_gr_valid` (runner)
9. Fix 9 — mock mode action parity (AF gap)

---

## Merge Verification Checklist

- `global_summary.total_stories` equals `len(state.stories)` **after** dedupe
- `story_scores` list never references a dropped story ID
- GAP_APPLY actions targeting nonexistent IDs appear in `patch_meta.unknown_story_ids`
- Canonical story objects do NOT contain `acceptance_criteria` or `acceptanceCriteria` keys
- Mock gap run exercises `_apply_af_gap_actions` (confirm via `patch_meta.af_actions_count > 0`)
- Story list ordering is stable across two identical runs (SHA-256 match)

