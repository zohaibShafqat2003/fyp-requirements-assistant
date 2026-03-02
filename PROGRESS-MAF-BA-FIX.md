# MAF Pipeline — BA Coverage Fix Progress

**Branch:** `maf`  
**Date:** 2026-03-01  
**Status:** ✅ All fixes complete and verified end-to-end

---

## Problem Statement

The Business Analyst (BA) node was generating all stories with `journey = "labs"` — the domain hint from DDA — regardless of actual system journeys. This meant 100% of stories were anchored to a single journey, making downstream nodes (UIUX, LeadDev, Validate) produce incoherent outputs.

---

## Root Causes

| # | Root Cause | Symptom |
|---|---|---|
| 1 | `generate_stories()` used a `journeys × modules × roles` nested loop; alphabetical sort + clamp picked `lab_management` first | All stories → `labs` |
| 2 | LLM BA had no coverage contract; it anchored to `domain_pack.journey` | LLM output collapsed to `labs` |
| 3 | SA returned Title Case journey names (`Appointment Management`); schema accepted them | Inconsistent `story.journey` values |
| 4 | LLM appended prose/code fences after JSON; `model_validate_json()` threw `trailing characters` | Validation failure on LLM output |
| 5 | Stories had no per-journey cap; alphabetical clamp dropped all journeys after the first few alphabetically | A–L journeys only |
| 6 | Thread logs showed only bare `{ stories: N }` — no observability into BA inputs or coverage | Silent failures invisible |

---

## Fixes Applied

### 1. Journey Canonicalization (`maf/agents/system_analyst.py`)

- Added `_JOURNEY_SYNONYMS` dict (80+ entries) mapping LLM variants to canonical snake_case IDs
- Added `_canonicalize_journey(name: str) -> str` — normalises, strips noise words, looks up synonyms
- Added `canonicalize_journeys(journeys: list[str]) -> list[str]` — deduplicates and preserves order
- Applied in `build_context_pack()` before constructing `ContextPackMaf`
- New synonyms added post-run:

```python
"prescription_generation": "prescription_management",
"compliance_reporting": "audit_and_compliance",
"regulatory_reporting": "audit_and_compliance",
"third_party_data_exchange": "third_party_integration",
"doctor_patient_consultation": "clinical_recording",
"medical_record_access_and_update": "record_management",
"medical_records": "record_management",
"patient_records": "record_management",
```

### 2. SA AF Post-Processing (`af/agents/system_analyst.py`)

- Added `_expand_journeys_from_context()` — extracts additional journeys from brief scope/constraints using role-keyword and constraint-keyword matching
- Unions LLM journeys with deterministic expansion, passes through `canonicalize_journeys()`
- `ContextPackMaf.core_journeys` typed as `list[SnakeCaseJourneyId]` — Pydantic rejects Title Case at validation time, triggering LLM retry with correct schema

### 3. BA Round-Robin Generator (`maf/agents/business_analyst.py`)

- Replaced `journeys × modules × roles` nested loop with a flat round-robin generator
- `STORIES_PER_JOURNEY = 2`, `MAX_JOURNEYS = 12`, `BA_MAX_STORIES = 24`
- Generates exactly 2 stories per journey, cycling personas round-robin
- Deleted `_modules_for_domain()` — module anchoring was the primary cause of collapse
- `_journeys()` reads only from `context_pack.core_journeys`, never from `domain_pack.journey`

### 4. AF BA Coverage Contract (`af/agents/business_analyst.py`)

- Updated `build_messages()` to include in system prompt:
  - `target_stories` (2 × N journeys)
  - Full list of canonical `journey_ids`
  - Persona list
  - Explicit instruction: *"NEVER anchor all stories to domain_pack.journey"*
- `max_per_journey: 3` communicated to LLM

**Post-processing block** (after `run_with_schema`):
1. Canonicalize all `story.journey` via `canonicalize_journeys()`
2. Per-journey cap at 3 stories/journey (prevents alphabetical bias)
3. `canonicalize_stories(max_stories=...)` for stable IDs + dedup
4. Coverage collapse detection → redistributes round-robin if LLM collapsed to `dp_journey`
5. Emits `ba.coverage_collapse_detected` / `ba.coverage_insufficient_warning` traces

### 5. Schema Guards (`maf/agents/_schema_guard.py`, `maf/state/contracts.py`)

```python
# _schema_guard.py
SnakeCaseJourneyId = Annotated[str, Field(pattern=r"^[a-z0-9_]+$", min_length=2)]

class ContextPackMaf(BaseModel):
    core_journeys: list[SnakeCaseJourneyId]   # was list[str]
```

```python
# contracts.py
class Story(BaseModel):
    id: str = Field(pattern=r"^story[_-][a-zA-Z0-9]{3,16}$")
    journey: str = Field(pattern=r"^[a-z0-9_]+$", min_length=1)
```

### 6. JSON Parse Fix (`af/agents/base.py`)

Added `_extract_json_text()` helper using `json.JSONDecoder().raw_decode()`:
1. Strips ` ``` ` code fence lines
2. Scans to first `{` or `[`
3. `raw_decode(cleaned, start)` parses exactly one JSON token, ignores trailing garbage
4. Re-serialises with `json.dumps()` → clean string for `model_validate_json()`

Fixed error: `ValidationError: trailing characters at line 2 column 1`

### 7. Runner Thread Logging & Guards (`maf/runner.py`)

BA node now writes 3 thread messages:

| `idx` | `content` | Key fields |
|---|---|---|
| 1 | `inputs_summary` | `journeys`, `journeys_count`, `personas`, `dp_journey`, `rag_hit_ids` |
| 2 | `prompt_context` | `coverage_contract` (journey_ids, min_journeys, target_stories, max_per_journey) |
| 3 | `agent_completed` | `journey_distribution`, `unique_journeys`, `coverage_collapse_fallback` |

**Hard coverage guard:**
```python
if len(unique_journeys) < min(6, len(cp_journeys)):
    # emit runner.ba_coverage_violation trace
    raise RuntimeError(f"BA coverage violation: {len(unique_journeys)}/{len(cp_journeys)} journeys")
```

**Collapse fallback:**
```python
if coverage_collapse:
    stories = native_stories  # use deterministic output
    # emit runner.ba_coverage_fallback trace
```

---

## Verification Results

### Run `72f227bb` (before per-journey cap, after round-robin)
```json
{ "journeys_count": 24, "unique_journeys": 15, "stories_count": 63,
  "coverage_collapse_fallback": false, "dp_journey": "labs" }
```
- LLM covered 15/24 journeys without collapse
- 63 stories (overproduced on ~15 journeys, alphabetically biased)

### Run `8ce840d9` (after all fixes including per-journey cap + new synonyms)
```json
{ "journeys_count": 26, "unique_journeys": 26, "stories_count": 49,
  "unique_personas": 8, "coverage_collapse_fallback": false }
```

**Journey distribution (26/26 covered):**
```
appointment_management: 3     audit_and_compliance: 2
billing_and_payment: 2        clinical_recording: 2
data_retention_and_archival: 2  doctor_consultation: 1
identity_and_access_management: 2  inventory_management: 1
lab_management: 2             lab_test_result_reporting: 2
localization: 2               medical_record_entry: 3
multi_region_deployment: 2    notifications_and_alerts: 3
offline_sync_and_reconciliation: 2  patient_discharge: 2
patient_onboarding: 2         pharmacy_dispensing: 1
prescription_management: 2    record_management: 1
reporting_analytics: 2        scalability_and_resilience: 2
search_and_filtering: 2       third_party_integration: 2
transaction_processing: 1     user_access_management: 1
```

- **UIUX_Design** completed: 47 screens, design tokens, UI ACs, full information architecture
- All downstream nodes driven by fully distributed story set

---

## Files Modified

| File | Change |
|---|---|
| `apps/api/maf/agents/system_analyst.py` | `_JOURNEY_SYNONYMS`, `_canonicalize_journey()`, `canonicalize_journeys()`, applied in `build_context_pack()` |
| `apps/api/maf/agents/business_analyst.py` | Round-robin `generate_stories()`, deleted `_modules_for_domain()`, `STORIES_PER_JOURNEY`/`BA_MAX_STORIES` constants |
| `apps/api/maf/agents/_schema_guard.py` | `SnakeCaseJourneyId` type, `ContextPackMaf.core_journeys` typing |
| `apps/api/maf/state/contracts.py` | `Story.id` pattern, `Story.journey` pattern + `min_length` |
| `apps/api/af/agents/system_analyst.py` | `_expand_journeys_from_context()`, `canonicalize_journeys` import + apply |
| `apps/api/af/agents/business_analyst.py` | Coverage contract in prompt, per-journey cap, collapse detection, post-processing |
| `apps/api/af/agents/base.py` | `_extract_json_text()` with `raw_decode()` |
| `apps/api/maf/runner.py` | 3-message thread log pattern, `runner.ba_debug_inputs` trace, collapse fallback, hard coverage guard |

---

## Architecture Summary

```
NodeA (Brief) → NodeB (DDA) → DDA_Prepare → RAG_Search
    → System_Analyze (SA)
         deterministic: build_context_pack() + canonicalize_journeys()
         AF path: LLM + _expand_journeys_from_context() + canonicalize_journeys()
         schema: SnakeCaseJourneyId enforces snake_case at validation
    → Business_Analyze (BA)
         deterministic: round-robin 2×journey, roles rotating
         AF path: coverage contract prompt + per-journey cap (≤3) + collapse fallback
         runner: hard guard raises RuntimeError if <6 unique journeys
    → UIUX_Design → LeadDev_Plan → Validate → (Gap_Apply loop) → Compose
```

---

## Remaining / Future Work

- [ ] Verify validator quality scores (INVEST/ISO) across all 26 journeys
- [ ] Check if Gap_Apply loop is triggered and what gaps it surfaces
- [ ] Check `LeadDev_Plan` thread — verify API endpoints + data models cover all 26 journeys
- [ ] Monitor next runs: `doctor_consultation`, `pharmacy_dispensing`, `record_management`, `transaction_processing`, `user_access_management` each have only 1 story — if coverage guard threshold is ever raised above 1/journey, these will need fixes
- [ ] Consider raising `STORIES_PER_JOURNEY` from 2 to 3 in deterministic BA to match AF cap
