# MAF Pipeline — Inter-Agent Data Flow & State Architecture

> **Location:** `docs/agents/MAF-PIPELINE-STATE-ARCHITECTURE.md`  
> **Last Updated:** 2026-03-04  
> **Scope:** RunState lifecycle, agent I/O contracts, VALIDATE logic, GAP_APPLY correction mechanism, AF active-mode execution paths, RichBrief V2 field injection, 13-issue hardening round

---

## Table of Contents

1. [The Central Object: RunState](#the-central-object-runstate)
2. [Pipeline Step Sequence](#pipeline-step-sequence)
3. [Agent I/O Contract — What Each Step Reads and Writes](#agent-io-contract--what-each-step-reads-and-writes)
4. [The VALIDATE Step — Detailed Logic](#the-validate-step--detailed-logic)
5. [The Routing Decision After Validation](#the-routing-decision-after-validation)
6. [The GAP_APPLY Step — Detailed Correction Mechanism](#the-gap_apply-step--detailed-correction-mechanism)
7. [The Feedback Loop: VALIDATE → GAP_APPLY → VALIDATE](#the-feedback-loop-validate--gap_apply--validate)
8. [Persistence Contract](#persistence-contract)
9. [Active Mode: Full Execution Path for Validator and Gap Agent](#active-mode-full-execution-path-for-validator-and-gap-agent)
10. [Native vs Active Mode Decision Matrix](#native-vs-active-mode-decision-matrix)
11. [Hardening Round — 13 Issues Fixed](#hardening-round--13-issues-fixed)

---

## The Central Object: RunState

Every agent in the MAF pipeline operates on a **single immutable `RunState` Pydantic object**. No agent mutates it in place — each step returns a new RunState via:

```python
state = state.model_copy(update={...})
```

`RunState` is the **single source of truth**, persisted as a JSON checkpoint to Postgres after every step via `save_checkpoint()`. If the process crashes, the runner resumes from the last saved checkpoint using `get_latest_checkpoint()` and `load_state_from_checkpoint()`.

### RunState Field Lifecycle

```
RunState
├── brief                      ← set at init from user payload (legacy / backward compat)
│
│   ── RichBrief V2 fields (set at init when schema_version == "v2") ──
├── rich_brief_schema_version  ← "v2" flag
├── primary_objective          ← raw primary objective text
├── rich_roles                 ← sorted, deduped roles from intake
├── rich_capabilities          ← [{module_id, flows, entity_hints}, ...]
├── rich_quality_flags         ← {security:{rbac,mfa,...}, performance:{...}, ...}
├── output_pack                ← "stories" | "spec" | "build"
├── depth                      ← "quick" | "standard" | "detailed"
├── max_stories                ← 10 | 20 | 30 (respected as a hard cap in GAP_APPLY)
│
├── domain_pack    ← set by DDA_PREPARE
├── agent_kit      ← set by DDA_PREPARE
├── rag_hits       ← set by RAG_SEARCH
├── context_pack   ← set by SYSTEM_ANALYZE (journeys, personas, NFRs)
├── stories        ← set by BUSINESS_ANALYZE, mutated by GAP_APPLY
├── baseline_story_count ← captured ONCE after BUSINESS_ANALYZE; used for dynamic AF floor
├── uiux_pack      ← set by UIUX_DESIGN
├── dev_plan       ← set by LEADDEV_PLAN
├── quality_report ← set by VALIDATE
├── gap_report     ← set by VALIDATE
├── quality_score  ← set by VALIDATE
├── routing        ← set by VALIDATE (the loop decision snapshot)
├── loop_history   ← appended by VALIDATE each iteration
├── iter_no        ← incremented by GAP_APPLY
└── artifacts      ← set by COMPOSE
```

> V2 fields are all `Optional` for backward compatibility with pre-V2 runs. The `RunState` model has `extra="forbid"` — injecting any undeclared field raises `ValidationError` immediately.

---

## Pipeline Step Sequence

```
NODE_A → NODE_B → DDA_PREPARE → RAG_SEARCH → SYSTEM_ANALYZE
       → BUSINESS_ANALYZE → UIUX_DESIGN → LEADDEV_PLAN
       → VALIDATE → [GAP_APPLY → VALIDATE → ...]* → COMPOSE
```

Steps marked `*` form a **feedback loop**. After VALIDATE, the runner calls `_decide_after_validate()` which decides whether to go to COMPOSE (done) or back to GAP_APPLY (another iteration).

The runner iterates over a `pending_steps: list[str]` queue, and **dynamically injects** `GAP_APPLY` back into the front of the queue when the decision is `"gap_apply"`.

---

## Agent I/O Contract — What Each Step Reads and Writes

Each agent is called with **explicit keyword arguments** sliced from `RunState`. The agent never sees the full state object. The return value is extracted and used to patch the state with `model_copy`:

| Step | Reads from `state.*` | Writes to `state.*` |
|------|---------------------|---------------------|
| `DDA_PREPARE` | `brief` | `domain_pack`, `agent_kit` |
| `RAG_SEARCH` | `brief.scope`, `domain_pack`, `pins.rag_manifest_hash` | `rag_hits`, `pins` |
| `SYSTEM_ANALYZE` | `brief`, `domain_pack`, `agent_kit`, `rag_hits` | `context_pack` |
| `BUSINESS_ANALYZE` | `context_pack`, `agent_kit`, `rag_hits` | `stories`, **`baseline_story_count`** |
| `UIUX_DESIGN` | `stories` (capped at `UIUX_MAX_STORIES`), `context_pack`, `domain_pack`, `rag_hits` | `uiux_pack` |
| `LEADDEV_PLAN` | `stories`, `uiux_pack`, `context_pack`, `domain_pack`, `rag_hits` | `dev_plan` |
| `VALIDATE` | `stories`, `domain_pack.domain`, `domain_pack.ontology_ref`, `context_pack.core_journeys`, `rag_hits` | `quality_report`, `gap_report`, `quality_score`, `quality_score_prev`, `routing`, `loop_history`, **`stories` (post-dedupe)** |
| `GAP_APPLY` | `gap_report`, `quality_report`, `stories`, `domain_pack`, `rag_hits`, **`baseline_story_count`**, **`max_stories`** | `stories`, `iter_no` |
| `COMPOSE` | entire `state.model_dump()` | `artifacts` |

---

## The VALIDATE Step — Detailed Logic

**File:** `maf/agents/validator.py` → `validate_outputs()`

The validator is **entirely deterministic** — it uses no LLM in the native path. It chains several evaluation sub-systems:

### 1. INVEST Scoring (`score_invest`)

Each story is scored **0–6** across the six INVEST dimensions:

> Independent · Negotiable · Valuable · Estimable · Small · Testable

**Threshold:** `avg_invest >= 4.3` needed for a story to "pass".

### 2. ISO 25010 Scoring (`score_iso`)

Each story is scored **0–5** for quality characteristics (functional completeness, performance efficiency, reliability, security, maintainability, usability).  
**Threshold:** `avg_iso >= 3.5`.

### 3. Story-Level Status (`aggregate_scores`)

Each story gets:
```
status = "pass" | "warn" | "fail"
thresholds_met: bool
```
A story is `"warn"` only if both `avg_invest` and `avg_iso` are close to their thresholds (`>= threshold - 0.5`). Both dimensions must be weak for a warn — a story with high INVEST but very low ISO correctly gets `"fail"`.

### 4. Ambiguity Detection (`detect_ambiguities`)

Scans acceptance criteria text for forbidden vague terms (e.g., `"fast"`, `"secure"`, `"user-friendly"`) — flags them for replacement with SLA-style measurable metrics.

### 5. Weak-AC Detection (`check_weak_acs`)

Finds acceptance criteria:
- Shorter than **8 words**, or
- Containing generic placeholders (`"system supports the described journey end-to-end"`)

### 6. NFR Over-linking (`check_nfr_over_linking`)

Catches stories that reference too many NFR IDs at once — a sign of hallucination or padding.

### 7. Coverage Computation (`compute_coverage`)

The `gap_report` is assembled here. Cross-references `story.journey`, `story.persona`, and `story.tags` against expected journeys from `context_pack.core_journeys` and the domain ontology. Produces:

```
coverage.gaps[]     ← each entry has type (journey | role | nfr_category | duplicate),
                       id, message, severity
dedupe.merges[]     ← near-duplicate pairs flagged for collapse
```

### 8. High-Severity Gap Penalty

If any `severity == "high"` coverage gaps exist, the global summary is **forcibly downgraded** from `"pass"` to `"warn"` — even if story-level scores are excellent.

### 9. Cross-Artefact Checks

- `check_empty_story_mapping(dev_plan)` — validates the dev plan's task list against the story set
- `check_role_catalogue_consistency(uiux_pack)` — validates consistency between UX roles and stories

### Count Reconciliation — Corrected Order (Post-Hardening)

The reconciliation order was fixed in the hardening round. The correct sequence in `runner.py` is:

```python
# 1. Deep-copy native outputs (prevents mutation of original objects)
quality_report = copy.deepcopy(native_quality_report)
gap_report = native_gap_report

# 2. [Optional] Accept AF quality_report if structurally valid (see Active Mode)

# 3. Dedupe FIRST — stories are the ground truth
deduped_stories = _apply_dedupe_merges(list(state.stories or []), gap_report)

# 4. Build kept_ids — empty strings excluded to prevent false matches
kept_ids = {sid for sid in (str(s.get("id") or "") for s in deduped_stories) if sid}

# 5. Filter story_scores to only stories that survived dedupe
filtered_ss = [sq for sq in story_scores if str(sq.get("story_id") or "") in kept_ids]
quality_report["story_scores"] = filtered_ss

# 6. Recompute global_summary from filtered scores using strict status normalizer
_gs["total_stories"] = len(deduped_stories)
_gs["passed"] = sum(1 for sq in filtered_ss if _norm_validate_status(sq["status"]) == "pass")
_gs["warned"] = sum(1 for sq in filtered_ss if _norm_validate_status(sq["status"]) == "warn")
_gs["failed"] = sum(1 for sq in filtered_ss if _norm_validate_status(sq["status"]) == "fail")

# 7. Compute quality score on corrected report
score = _quality_score_from_report(quality_report, gap_report=gap_report)
```

**Why this order matters:** The old code patched `global_summary` before deduplication, using `len(state.stories)` (pre-dedupe count). After dedupe, `state.stories` shrank but the summary totals stayed stale. Now `total_stories` always equals `len(state.stories)` after the step.

### Status Normalizer (`_norm_validate_status`)

Added to handle LLM format drift (the LLM may return `"Pass"`, `"PASS"`, `"passed"` etc.):

```python
def _norm_validate_status(raw: str) -> str:
    v = str(raw).strip().lower()
    if v in ("pass", "passed"):         return "pass"
    if v in ("warn", "warning", "warned"): return "warn"
    if v in ("fail", "failed"):         return "fail"
    return ""   # unrecognised values don't inflate any count
```

---

## The Routing Decision After Validation

**Function:** `_decide_after_validate()` — pure function of state. Returns `(decision, guard, reason, delta)`.

```
Quality passes AND no gaps AND no high-severity gaps
    → "compose"   guard="pass"          ← happy path

iter_no >= MAF_MAX_ITERS (default: 2)
    → "compose"   guard="max_iters"     ← hard stop

delta < MAF_MIN_QUALITY_DELTA (default: 0.05) AND no high-severity gaps
    → "compose"   guard="poison_pill"   ← stagnation stop

delta < 0 AND MAF_STOP_ON_REGRESSION=True
    → "compose"   guard="regression"    ← regression stop

Otherwise
    → "gap_apply"                       ← loop back for corrections
```

### Best-Effort Flag

The `guard` value determines `state.best_effort = True` (and a run warning is appended) for any non-`"pass"` compose. This flag propagates to the frontend so the UI can display **"Best Effort"** badges on the blueprint.

---

## The GAP_APPLY Step — Detailed Correction Mechanism

**File:** `maf/agents/gap_agent.py` → `apply_gap_patches()`

Also **fully deterministic** in the native path.

### 1. Sort Gaps by Severity (`_sorted_gaps`)

Gaps are priority-sorted: `high → medium → low`, then by type, then by id. This ensures the most impactful corrections happen within the `max_patches=5` budget.

### 2. Dedupe Enforcement First

Before adding any new stories, the `dedupe.merges` list from the gap report is processed. `drop_id` stories are removed from `state.stories` immediately. This happens in both:
- The native runner (via `_apply_dedupe_merges` in VALIDATE), and
- Inside `apply_gap_patches`

### 3. Story Generation Per Gap Type (`_make_story_for_gap`)

For each selected gap, a new story is synthesized with **gap-type-specific content**:

| Gap type | Generated story content |
|----------|------------------------|
| `journey` | 5 ACs covering validation, state transitions, UTC-timestamped audit logs, RBAC enforcement, and duplicate detection |
| `role` | ACs covering RBAC enforcement, role-specific audit events, HTTP 403 handling, and the role's dashboard view |
| `nfr_category` | ACs with measurable thresholds from `_nfr_ac_for_category()` — e.g., `"reliability"` maps to 5 ACs about 99.5% uptime, 60-second failover, retry logic |

Each generated story uses `stable_story_id()` to compute a **content-hash-based deterministic ID** — the same gap always produces the same story ID.

### 4. Canonicalization (`canonicalize_stories`) — Fixed Cap Logic

After all stories (original + patches) are assembled, the canonicalizer:

1. Normalizes field names: reads `acceptance_criteria` **and** `acceptanceCriteria` as input aliases, writes only to `ac`, then **removes both aliases** from the output dict — `ac` is the sole canonical key
2. Applies `auto_link_nfr_ids()` to backfill `linked_nfr_ids` via keyword rules
3. Enforces a **hard upper cap** via `max_stories` — now correctly threaded from `state.max_stories` (set from the intake's max stories slider)

> **Bug fixed:** The old call was `canonicalize_stories(result, max_stories=max(len(result), 50))` which acted as a *floor* (pushing toward 50), not a cap. The corrected call is `canonicalize_stories(new_stories, max_stories=max_stories)` where `max_stories` comes from `state.max_stories or 50`.

The patched story list is written back to `state.stories`, and `state.iter_no` is incremented.

### 5. `max_stories` Threading

`max_stories` is now threaded from `RunState` → runner → both gap agents:

```python
_gap_max_stories = int(state.max_stories or 50)

# native call
native_new_stories, _native_patch = await run_gap_agent(
    ..., max_patches=5, max_stories=_gap_max_stories, ...
)

# AF dispatch (af/runner.py _run_gap_apply)
return await run_gap_agent_af(
    ..., max_patches=5, max_stories=int(state.max_stories or 50), ...
)
```

---

## The Feedback Loop: VALIDATE → GAP_APPLY → VALIDATE

```
iter_no=0
    VALIDATE → quality_score=0.71, 3 high gaps → decision="gap_apply"
    GAP_APPLY → adds 3 coverage stories, iter_no=1
    VALIDATE → quality_score=0.84, 0 high gaps, delta=+0.13 → decision="compose"
    COMPOSE
```

The `loop_history` list in `RunState` records every iteration's snapshot as a `LoopRecord`:

```python
LoopRecord(
    iter_no, decision, guard, reason,
    quality_score, prev_score, delta
)
```

This is surfaced in the frontend's **Run Intelligence panel**.

---

## Persistence Contract

After every step, the runner calls:

```python
save_checkpoint(db, run_id=run_id, node_id=step, state=state.model_dump())
```

Before saving, `compute_state_sha256(state)` is computed and stored. This allows detecting whether a checkpoint is **identical to the previous one** (no-op).

On resume, `get_latest_checkpoint()` finds the last successfully saved node, and the runner rebuilds `pending_steps` as everything after that node — **skipping already-completed work without re-running any agent**.

---

## Active Mode: Full Execution Path for Validator and Gap Agent

### What "Active Mode" Means

`AF_AGENTS_MODE` is read from `AFConfig`. When it equals `"active"`:
- The LLM agent **replaces** native output (rather than running alongside it)
- Exceptions **propagate** (unlike `"shadow"` mode, which silently swallows them)
- The runner uses the LLM's output to update `RunState`, subject to structural validation guards

Two AF execution paths exist per agent:
- `run_with_schema()` — the real active-mode path that calls the LLM
- `BaseAFAgent._forced_response_text()` — used only when `AF_MOCK_MODE=1` (tests)

---

### Validator Active Mode — Step by Step

**Entry point:** `maf/runner.py` @ `VALIDATE` step

```python
af_res = await _af_run_node(VALIDATE, db=db, state=state, brief=..., run_id=..., session_id=...)
```

#### Step 1 — `af/runner.py → _run_validate()`

Extracts `domain` and `ontology_ref` from `state.domain_pack`, serialises `state.rag_hits`, then calls:

```python
return await run_validator_agent_af(
    brief=brief, stories=list(state.stories or []),
    domain=domain, ontology_ref=ontology_ref, ...
)
```

#### Step 2 — `af/agents/validator_agent.py → run_validator_agent_af()`

Goes directly to the `run_with_schema()` path. Constructs a system prompt specifying exactly two required top-level keys:

```json
{
  "quality_report": { "global_summary": {...}, "story_scores": [...] },
  "gap_report":     { "coverage": {...}, "dedupe": {...} }
}
```

Messages sent to the LLM:

```
system → [detailed schema instructions with quality_report + gap_report shapes]
user   → brief={...}
user   → stories=[{...}, ...]
user   → domain=finance
user   → ontology_ref=none
```

#### Step 3 — `af/agents/base.py → run_with_schema()`

Core retry loop:

```python
for attempt in range(3):  # max_retries=2, so 3 total attempts
    resp = await run_agent(af_agent, messages=msgs, ...)
    last_text = resp.text    # raw LLM text
    candidate = resp.value   # structured value if available
    try:
        if isinstance(candidate, dict):
            return AgentRunResult(value=ValidatorOut.model_validate(candidate), ...)
        else:
            inner = _extract_json_text(last_text)  # strips markdown fences, repairs JSON
            return AgentRunResult(value=ValidatorOut.model_validate_json(inner), ...)
    except ValidationError:
        parse_errors.append(err)
        msgs += [{"role": "system", "content": "<repair hint>"}]  # retry injection
```

#### Step 4 — `af/runtime.py → run_agent()`

Where the actual Gemini call happens:

- History is capped to `AF_MAX_HISTORY_MESSAGES=18` messages (preserving system + last user + last assistant + tail)
- Messages are converted to `ChatMessage` objects
- `agent.run(msgs)` calls the `ChatAgent` from `agent_framework`
- The `ChatAgent` delegates to `GeminiChatClient._inner_get_response()`

#### Step 5 — `af/gemini.py → GeminiChatClient._inner_get_response()`

Key detail: `response_mime_type="application/json"` is set in `GenerateContentConfig`. This **forces Gemini to return valid JSON** directly without markdown fences. Built-in 2 retries for `ResourceExhausted` (HTTP 429) errors with the server's specified retry delay.

#### Step 6 — Parse and validate in `run_with_schema()`

`_extract_json_text()` processes the raw response:

1. Strips markdown ` ``` ` fences
2. Finds the first `{` or `[`
3. Tries `json.JSONDecoder.raw_decode()` (handles trailing garbage)
4. Falls back to `json_repair.repair_json()` for internally broken JSON
5. Re-serialises to clean canonical JSON before Pydantic parses it

`ValidatorOut.model_validate_json(inner)` ensures the output has `quality_report: dict` and `gap_report: dict`.

#### Step 7 — `maf/runner.py` — Structural Validation Gate (Hardened)

After the LLM produces valid `ValidatorOut`, the runner applies a deep structural check:

```python
_qr_valid = (
    isinstance(qr, dict)
    and isinstance(qr.get("global_summary"), dict)    # was: just key existence
    and isinstance(qr.get("story_scores"), list)       # was: just key existence
    and all(
        isinstance(sq, dict) and "story_id" in sq and "status" in sq
        for sq in qr["story_scores"]
    )
)
# gap_report is always native in active mode — the LLM cannot run
# compute_coverage() deterministically. AF gap_report is intentionally ignored.
gap_report = native_gap_report

if _qr_valid:
    quality_report = copy.deepcopy(qr)   # deep copy — prevents _gs_patch mutations escaping
    for sq in quality_report["story_scores"]:
        sq["story_id"] = str(sq.get("story_id") or "")
        sq["status"]   = _norm_validate_status(sq.get("status") or "")
```

**What changed:**
- `_qr_valid` now validates the *types* of `global_summary` (must be `dict`) and `story_scores` (must be `list`) and that each score entry has both `story_id` and `status`
- `_gr_valid` was **removed** — it was computed but never used (the gap report is always native)
- `story_id` values are normalised to `str` and `status` values are normalised via `_norm_validate_status` before any membership tests
- `quality_report` is **deep-copied** (not shallow-copied) to prevent mutations from escaping back to the AF output object

---

### Gap Agent Active Mode — Step by Step

**Entry point:** `maf/runner.py` @ `GAP_APPLY` step

```python
af_res = await _af_run_node(GAP_APPLY, db=db, state=state, brief=..., ...)
```

#### Step 1 — `af/runner.py → _run_gap_apply()`

Passes `state.gap_report`, `state.quality_report`, `list(state.stories)`, `state.domain_pack`, `max_patches=5`, and **`max_stories=int(state.max_stories or 50)`** to `run_gap_agent_af()`.

#### Step 2 — `af/agents/gap_agent.py → run_gap_agent_af()`

Goes to `run_with_schema()`. Output schema is `GapAgentOut`:

```json
{
  "actions": [
    {"op": "add_story",    "story": {...}},
    {"op": "update_story", "story_id": "x", "fields": {...}},
    {"op": "add_tag",      "story_id": "x", "tag": "..."}
  ],
  "patch": {"summary": "..."}
}
```

The LLM returns **patch actions**, not a full story list. This is deliberate — the LLM output is bounded (`max_patches=5` actions) and deterministic post-processing applies them.

The system instruction enforces quality rules on generated stories:
- Every AC must be **at least 8 words** long
- Must include measurable keywords: `timestamp`, `role`, `RBAC`, `status change`, `403`, `P95`...
- Target: after applying actions, total story count should reach approximately **20**

Messages sent:

```
system → [instructions + GapAgentOut schema + quality rules]
user   → brief={...}
user   → gap_report={...}
user   → quality_report={...}
user   → stories=[...]
user   → domain_pack={...}
user   → max_patches=5
```

#### Step 3 — LLM call via `run_with_schema()`

Same flow as Validator: Gemini with JSON MIME type, `json_repair` fallback, `max_retries=2`.

#### Step 4 — Post-processing: `_apply_af_gap_actions()` (Hardened)

`_apply_af_gap_actions(stories, actions, *, max_stories)` now returns a `(patched_stories, action_meta)` tuple. Every action is pre-validated and only safe fields are writable:

```python
# Pre-validation — runs before any dispatch
def _validate_action(action) -> str | None:
    op = action.get("op")
    if op not in ("add_story", "update_story", "add_tag"):
        return f"unknown op {op!r}"
    if op == "add_story"    and not isinstance(action.get("story"), dict):
        return "add_story missing 'story' dict"
    if op == "update_story" and not isinstance(action.get("fields"), dict):
        return "update_story missing 'fields' dict"
    if op == "add_tag"      and not action.get("tag"):
        return "add_tag missing 'tag'"
    return None

# Allowlist — protects ID, domain, ontology_ref, and other structural fields
_SAFE_UPDATE_FIELDS = frozenset({
    "title", "story", "objective", "flow",
    "ac", "acceptance_criteria", "tags", "journey", "persona",
})

# Op: add_story    → append new story to result list
# Op: update_story → merge ONLY allowed fields; log + skip blocked ones
# Op: add_tag      → append tag to story.tags if not already present
# Unknown/invalid  → collected in invalid_actions, logged at WARNING, skipped
```

`action_meta` returned in the tuple:

```python
{
    "unknown_story_ids":       [...],   # story_ids targeted by update/tag but not found
    "unknown_story_id_count":  int,
    "blocked_updates":         [...],   # field names rejected by _SAFE_UPDATE_FIELDS
    "invalid_actions":         [...],   # {action, error} dicts for pre-validation failures
    "invalid_action_count":    int,
}
```

`action_meta` is merged into `patch_meta` which is stored in the output's `"patch"` dict and surfaces in the pipeline trace.

Final output: `{"stories": patched_stories, "patch": patch_meta}`.

#### Step 4b — Mock Mode (Fixed Parity)

> **Bug fixed:** The old mock path called `agent.run()` and returned the raw `AgentResult` directly. `_forced_response_text` produced `{"actions": [...], "patch": {}}` — but the runner's `af_res["output"].get("stories")` returned `None`, so mock mode always fell back to native silently.

The corrected mock path now applies the **same post-processing** as the real LLM path:

```python
if af_mock_mode():
    mock_result = await agent.run(...)
    # _forced_response_text emits {"actions": [...], "patch": {}} format
    mock_output  = mock_result.output if isinstance(mock_result.output, dict) else {}
    mock_actions = list(mock_output.get("actions") or [])
    mock_patched, mock_meta = _apply_af_gap_actions(
        _stories_d, mock_actions, max_stories=max_stories
    )
    mock_patch_meta = dict(mock_output.get("patch") or {})
    mock_patch_meta.setdefault("af_actions_count", len(mock_actions))
    mock_patch_meta.update(mock_meta)
    return AgentResult(
        output={"stories": mock_patched, "patch": mock_patch_meta}, ...
    )
```

`_forced_response_text` now emits `{"actions": [...], "patch": {}}` (not the old `{"stories": ..., "patch": ...}`) so it runs through the same action-dispatch path as real LLM output. Mock tests now exercise the allowlist, telemetry, canonicalization, and ID-targeting code.

#### Step 5 — `maf/runner.py` — Dynamic Floor Guard (Fixed)

```python
# Baseline was captured once after BUSINESS_ANALYZE — never drifts with dedupe
_baseline = int(state.baseline_story_count or len(list(state.stories or [])))
_AF_STORY_FLOOR = max(5, int(0.8 * _baseline))   # was: hardcoded 15

if isinstance(s, list) and len(s) >= _AF_STORY_FLOOR:
    new_stories = list(s)       # ← accept AF output
else:
    # AF returned fewer than floor stories — likely partial — fall back to native
    logger.warning("Gap_Apply AF returned %d stories vs floor %d", len(s), _AF_STORY_FLOOR)
```

**Why this was fixed:** The old hardcoded `_AF_STORY_FLOOR = 15` rejected valid AF output on small-scope projects (e.g., a user requesting 10 stories). The new floor is `max(5, int(0.8 × baseline))` where `baseline` is the story count immediately after `BUSINESS_ANALYZE` — so it scales with project size and never shrinks due to dedupe across loop iterations.

---

## Native vs Active Mode Decision Matrix

| Concern | Native Path | Active Mode |
|---------|------------|-------------|
| Validator runs | `validate_outputs()` in Python | Gemini LLM via `run_with_schema()` |
| `quality_report` source | Deterministic INVEST + ISO scoring | LLM (accepted if `global_summary` is dict + `story_scores` is list + entries have `story_id`/`status`) |
| `gap_report` source | `compute_coverage()` in Python | **Always native** — LLM value intentionally ignored |
| Count reconciliation | Dedupe first → filter scores → strict recount | Same runner block runs after AF acceptance |
| Gap agent actions | `_make_story_for_gap()` per gap | LLM returns `actions[]` (add/update/add_tag) via `_apply_af_gap_actions` |
| `update_story` field safety | N/A (native only adds stories) | `_SAFE_UPDATE_FIELDS` allowlist blocks protected keys |
| Gap story floor | All stories preserved | Rejected if `< max(5, int(0.8 × baseline))` stories; falls back to native |
| Failure mode | Raises (propagates) | Shadow: swallowed; Active: propagates |
| JSON repair | N/A | `_extract_json_text()` → `json_repair` library |
| Retry on parse fail | N/A | Up to 2 retries with repair hint injected into messages |
| Mock mode parity | N/A | `_forced_response_text` emits actions format → same `_apply_af_gap_actions` path |

---

## Hardening Round — 13 Issues Fixed

The following issues were identified and resolved in the hardening pass. They are documented here for auditing and regression context.

### Fix 1 + 10 — Dedupe before patch, strict status recount

**Problem:** `global_summary` totals were patched using `len(state.stories)` before `_apply_dedupe_merges()` ran. After dedupe the counts were stale. `story_scores` could reference dropped story IDs.

**Fix:** Dedupe runs first; `kept_ids` is built (empty strings excluded); `story_scores` is filtered to `kept_ids`; counts are recomputed via `_norm_validate_status`.

### Fix 2 — Stronger AF `quality_report` type checks

**Problem:** `_qr_valid` only checked key *existence*, not types. `story_scores` could be a dict or null; `global_summary` could be a string — both would pass the check and then crash downstream.

**Fix:** Added `isinstance(qr.get("global_summary"), dict)`, `isinstance(qr.get("story_scores"), list)`, and per-entry validation of `story_id` + `status`.

### Fix 3 — Removed dead `_gr_valid` variable

**Problem:** `_gr_valid` was computed but never used — the gap report is always native in active mode. The dead code created a false impression that AF gap reports could be accepted.

**Fix:** Removed. Added a comment: *"gap_report is always native in active mode — the LLM cannot run compute_coverage() deterministically."*

### Fix 4 — Correct `max_stories` cap in both gap agents

**Problem:** `canonicalize_stories(result, max_stories=max(len(result), 50))` was a *floor* not a cap. Lists could grow past 50 with no bound.

**Fix:** Both `apply_gap_patches()` and `_apply_af_gap_actions()` accept `max_stories: int = 50`. The runner passes `state.max_stories or 50`. The call is now `canonicalize_stories(new_stories, max_stories=max_stories)`.

### Fix 5 — `_SAFE_UPDATE_FIELDS` allowlist for `update_story`

**Problem:** `update_story` actions could overwrite `id`, `domain`, `ontology_ref`, and other structural fields, breaking determinism and downstream targeting.

**Fix:** Added `_SAFE_UPDATE_FIELDS` frozenset. Blocked fields are logged and collected into `blocked_updates` in patch meta.

### Fix 6 + 13 — Full action telemetry in patch meta

**Problem:** Silent failures when `update_story` or `add_tag` targeted a nonexistent story ID; no way to diagnose "gap ran but didn't help."

**Fix:** `_apply_af_gap_actions` now returns `(stories, action_meta)`. Meta contains `unknown_story_ids`, `blocked_updates`, `invalid_actions`, and their counts. Pre-validation via `_validate_action()` fires before any dispatch.

### Fix 7 — Dynamic AF story floor

**Problem:** Hardcoded `_AF_STORY_FLOOR = 15` rejected valid AF output on small-scope projects (< 15-story briefs).

**Fix:** `baseline_story_count` is captured in `RunState` once after `BUSINESS_ANALYZE`. Floor = `max(5, int(0.8 × baseline))`.

### Fix 8 — Drop all AC alias keys in `canonicalize_story_dict`

**Problem:** `acceptance_criteria` was read as an input alias but not removed from the output dict, so story objects could carry both `ac` and `acceptance_criteria`, confusing downstream consumers.

**Fix:** After writing `out["ac"]`, the canonicalizer now calls `out.pop("acceptance_criteria", None)` and `out.pop("acceptanceCriteria", None)`. `ac` is the sole canonical key.

### Fix 9 — Mock mode action parity

**Problem:** `_forced_response_text` returned `{"stories": ..., "patch": ...}` directly — bypassing `_apply_af_gap_actions` entirely. Mock tests never exercised the allowlist, telemetry, or ID-targeting logic.

**Fix:** `_forced_response_text` now emits `{"actions": [...], "patch": {}}`. The mock path in `run_gap_agent_af` applies `_apply_af_gap_actions` to the result, matching the real LLM path exactly.

### Fix 11 — Deterministic story ordering

`canonicalize_stories` already sorts by `(journey, persona, title, id)` — confirmed via `_schema_guard.py`. Covered by Fix 4 correctly threading `max_stories`.

### Fix 12 — Idempotent dedupe after `_apply_af_gap_actions`

`canonicalize_stories` already deduplicates by stable ID hash — confirmed. Fix 9 routing mock mode through `_apply_af_gap_actions → canonicalize_stories` covers this.

### Fix A (post-review) — Mock path post-processing gap

**Problem:** The mock path called `return await agent.run(...)` directly. `AgentResult.output` contained `{"actions": [...], "patch": {}}`. `run_node()` wrapped it verbatim. The runner's `af_res["output"].get("stories")` returned `None` — mock mode in active AF always fell back to native silently.

**Fix:** Mock path now extracts `actions` from `mock_result.output`, calls `_apply_af_gap_actions`, and returns `AgentResult(output={"stories": ..., "patch": ...})`.

### Fix B (post-review) — Deep copy before mutation

**Problem:** `quality_report = native_quality_report` (no copy). Mutations to `quality_report["story_scores"]` and `quality_report["global_summary"]` modified the original native output dict in place. When `_qr_valid=True`, `quality_report = dict(qr)` was a shallow copy — `_gs_patch` mutations escaped to the original `qr["global_summary"]`.

**Fix:** `quality_report = copy.deepcopy(native_quality_report)` at the start of the reconciliation block; `quality_report = copy.deepcopy(qr)` when accepting AF output. `import copy` added to `runner.py`.
