# Sprint 5E - AF BA Quality Alignment Sprint

Goal: make AF competitive with native on coverage, evidence quality, and traceability.

## Sprint Execution Status (Updated 2026-04-23)

- Step 1 baseline freeze: complete (`docs/debug/SPRINT5E_BASELINE.md`)
- Step 2 missing-journey diagnostics: complete
- Step 3 hard journey coverage enforcement: complete
- Step 4 grounding prompt block + rules: complete
- Step 5 per-story evidence attachment: complete
- Step 6 journey/persona-aware evidence selection: complete
- Step 7 trace hint enrichment and deterministic fallback hints: complete
- Step 8/9 benchmark alignment prompt hardening: complete
- Step 10 scoring-targeted improvements implemented: complete
- Step 11 AF self-check and repair pass: complete
- Step 12 BA AF grounding/trace summaries in state: complete
- Step 13 Sprint 5E tests added: complete
- Step 15 trace hint specificity upgrade: complete (action-specific endpoint/screen/entity mapping)
- Step 16 AF+deterministic trace-hint merge (non-overwrite): complete
- Step 17 action extraction from story text to API hints: complete
- Step 18 audit/compliance hook injection for traceability: complete
- Step 19 minimum trace depth enforcement (`api>=2`, `entity>=2`, `screen>=1`): complete
- Step 20 traceability richness boost (2-3 APIs, richer entities/screens): complete
- Verification: complete (`11` Sprint 5E tests + `17` related BA regression tests passing)

Your latest BA run shows AF is now generating its own stories, but it still loses to native because of three concrete gaps: coverage, evidence quality, and traceability. In this run, AF scored 0.8735 vs native 0.963, with explicit failures for `coverage_below_native`, `coverage_below_threshold`, `evidence_quality_below_native`, `quality_delta_below_threshold`, and `traceability_below_native`. AF also covered 9 journeys vs native 10.

So Sprint 5E should focus only on these gaps.

## Sprint 5E Objective

### Success target

Make AF BA output good enough that:

- AF covers all required journeys
- AF stories are grounded in retrieved evidence
- AF stories include stronger trace hooks
- AF score reaches native or gets close enough to pass your threshold
- runner can select AF without fallback on the hospital benchmark

## Sprint 5E Scope

### In scope

- AF Business Analyst generation quality
- AF prompt construction
- AF grounding injection
- AF journey coverage enforcement
- AF traceability hints
- AF quality scoring support

### Out of scope

- UIUX redesign
- LeadDev redesign
- full AF refinement loop
- major RAG engine redesign
- removing native fallback

## Sprint 5E Workstreams

1. Coverage completion
AF must produce stories for all required journeys.

2. Evidence grounding
AF must use retrieved evidence in a visible, scorable way.

3. Traceability enhancement
AF must emit stronger trace hooks so downstream nodes can trust it.

4. Score calibration
AF output should improve specifically on the categories where it lost.

## Step-by-step implementation guide

### Step 1 - Freeze the baseline

What to record

Before changing code, save this run as your Sprint 5E baseline:

- `run_id = ce679df8-1071-435f-b2ad-9f7e9b3b8124`
- AF score `0.8735`
- native score `0.963`
- AF unique journeys `9`
- native unique journeys `10`
- AF failures:
- `coverage_below_native`
- `coverage_below_threshold`
- `evidence_quality_below_native`
- `quality_delta_below_threshold`
- `traceability_below_native`

Create:

- `docs/debug/SPRINT5E_BASELINE.md`

Include:

- raw score summary
- AF preview titles
- native preview titles
- failed checks
- candidate compare

### Step 2 - Identify the missing journey

AF has 9 journeys while native has 10.

What to do:

Compare:

- `context_pack.core_journeys`
- AF generated journeys

From the run, required journeys are:

- `appointment_management`
- `audit_and_compliance`
- `clinical_recording`
- `lab_management`
- `patient_monitoring`
- `patient_onboarding`
- `prescription_management`
- `record_management`
- `reporting_analytics`
- `transaction_processing`

Implementation in `apps/api/af/agents/business_analyst.py`:

```python
required_journeys = set(context_pack.get("core_journeys", []))
generated_journeys = {s.get("journey") for s in af_stories if s.get("journey")}
missing_journeys = sorted(required_journeys - generated_journeys)

af_debug["required_journeys"] = sorted(required_journeys)
af_debug["generated_journeys"] = sorted(generated_journeys)
af_debug["missing_journeys"] = missing_journeys
```

Success check:

- `missing_journeys == []`

### Step 3 - Add hard journey coverage enforcement

Right now AF is allowed to generally cover the space. That is not enough.

Fix:

Before finalizing AF output, enforce at least one story per required journey.

Option A - prompt-level enforcement

Strengthen AF instructions:

```text
You must produce at least one story for each required journey listed below.
Do not omit any journey.
Required journeys:
- appointment_management
- audit_and_compliance
- clinical_recording
- lab_management
- patient_monitoring
- patient_onboarding
- prescription_management
- record_management
- reporting_analytics
- transaction_processing
```

Option B - post-generation completion pass

After AF returns:

```python
if missing_journeys:
    af_stories = complete_missing_journeys_with_af(
        af_stories=af_stories,
        missing_journeys=missing_journeys,
        context_pack=context_pack,
        rag_hits=rag_hits,
    )
```

Recommended:

- Do both:
- strong prompt constraint
- deterministic completion guard

### Step 4 - Improve AF grounding input

This is the most important quality fix because AF evidence quality is 0.0 right now.

Problem:

AF is producing plausible stories, but they are not anchored tightly enough to the retrieved evidence.

Fix:

Change the AF BA prompt from generate stories from context to generate stories grounded in these evidence items.

Build a structured evidence block:

```text
Retrieved evidence to ground your stories:
1. [US-C2-3127] Update Clinical System for Patient Care
   persona=Nurse
   journey=emergency_intake
   snippet=as a medical staff member, i need to update clinical so that patient care is improved.

2. [US-C2-3063] View Medical Records for Compliance
   persona=Doctor
   journey=approvals_compliance
   snippet=as a doctor, i need to view medical records so that clinical compliance is ensured.
```

Use actual IDs/snippets from the BA rag hits.

Add hard grounding rules:

- Every story must visibly align to at least one retrieved evidence item.
- Reuse domain terminology from the evidence where appropriate.
- Each story must include 1-3 `evidence_ids` that support it.
- If no evidence supports a story, do not generate that story.

### Step 5 - Force evidence attachment per story

Problem:

AF may be writing good stories but not attaching usable evidence references.

Fix:

Every AF story must include:

- `evidence_ids`
- `links.rag_hit_ids`

Implementation:

```python
def attach_story_evidence(story, rag_hits, k=3):
    matched = select_story_rag_hits(
        rag_hits,
        journey=story.get("journey"),
        persona=story.get("persona"),
        title=story.get("title"),
        text=story.get("story"),
        k=k,
    )
    story["evidence_ids"] = [h["evidence_id"] for h in matched]
    story.setdefault("links", {})["rag_hit_ids"] = [h["evidence_id"] for h in matched]
    return story
```

Apply to all AF stories.

Success condition:

- No AF story should have empty `evidence_ids`
- Evidence must be semantically relevant, not generic reuse only

### Step 6 - Improve evidence selection quality

Problem:

AF may be attaching weak or generic evidence.

Fix:

Use journey + persona constrained evidence selection first.

```python
def select_story_rag_hits(rag_hits, journey, persona, title, text, k=3):
    same_journey = [h for h in rag_hits if normalize(h.get("journey")) == normalize(journey)]
    same_persona = [h for h in rag_hits if normalize(h.get("persona")) == normalize(persona)]

    pool = dedupe_hits(same_journey + same_persona + rag_hits)
    ranked = rank_hits_for_story(pool, title=title, text=text)
    return ranked[:k]
```

Important preference order:

- same journey
- same persona
- same operational theme

Then fallback to broader RAG hits.

### Step 7 - Add stronger trace hooks to AF output

AF lost on traceability too.

Fix:

Make AF emit richer `trace_hints`.

Every AF story should include:

- `api_hints`
- `entity_hints`
- `screen_hints`
- `nfr_hint_ids` when relevant

Prompt instruction:

```text
For each story, include trace_hints with probable:
- api_hints
- entity_hints
- screen_hints
- nfr_hint_ids
Use consistent names aligned with the journey and business action.
```

Post-process fallback:

If AF leaves them empty, derive deterministic hints from journey:

```python
TRACE_HINTS_BY_JOURNEY = {
    "appointment_management": {
        "api_hints": ["/appointment-management"],
        "screen_hints": ["Appointment Management Screen"],
        "entity_hints": ["AppointmentManagement", "AuditLog", "User"],
    },
    ...
}
```

Merge AF hints with deterministic hints instead of replacing blindly.

### Step 8 - Strengthen AF operational realism

AF titles are good, but some are more generic and portal-oriented than the benchmark wants.

Fix:

Add prompt guidance:

Stories must reflect hospital operational workflows, not generic consumer-app tasks only.
Prioritize workflows such as:

- admissions
- audit/compliance
- inpatient coordination
- billing/insurance
- diagnostics escalation
- discharge readiness
- pharmacy safety controls

Why:

This keeps AF from drifting too much toward simple online booking style stories.

### Step 9 - Add explicit benchmark alignment rules

Since native is tuned to this benchmark, AF must be nudged toward the same dimensions.

Add these instructions to AF BA prompt:

Optimize for:

- full required journey coverage
- role-preserving outputs using exact canonical labels
- measurable acceptance criteria
- auditable critical actions
- evidence-backed operational detail
- downstream traceability for UI, API, and validation

### Step 10 - Improve AF score specifically where it loses

From the run, AF breakdown is:

- `coverage = 0.9`
- `traceability = 0.885`
- `evidence_quality = 0.0`

So Sprint 5E should target these exact deltas.

Coverage fix target:

- AF unique journeys from `9` to `10`

Evidence fix target:

- AF `evidence_quality` from `0.0` to at least `0.7`

Traceability fix target:

- AF `traceability` from `0.885` to at least `0.97`

### Step 11 - Add validation checks before runner comparison

Inside AF BA path, before returning result, run a lightweight self-check:

```python
af_checks = {
    "missing_journeys": ...,
    "stories_without_evidence": ...,
    "stories_without_trace_hints": ...,
}
```

If issues exist:

- repair them
- then return

This is not fallback. It is AF output repair.

### Step 12 - Extend debug output

Add these fields to BA state for AF candidate:

```python
state["ba_af_grounding_summary"] = {
    "stories_with_evidence": ...,
    "stories_without_evidence": ...,
    "avg_evidence_per_story": ...,
}

state["ba_af_trace_summary"] = {
    "stories_with_api_hints": ...,
    "stories_with_entity_hints": ...,
    "stories_with_screen_hints": ...,
}
```

These will make Sprint 5E measurable.

### Step 13 - Update tests

Create tests under `apps/api/tests/sprint5e/`.

Suggested tests:

- `test_ba_af_covers_all_required_journeys.py`
Assert AF candidate covers all journeys in `context_pack.core_journeys`.

- `test_ba_af_attaches_evidence_ids.py`
Assert each AF story has non-empty `evidence_ids`.

- `test_ba_af_trace_hints_present.py`
Assert each AF story has usable `trace_hints`.

- `test_ba_af_quality_improves.py`
Assert:
- coverage increases
- evidence quality > 0
- traceability improves from baseline

- `test_ba_af_preserves_roles.py`
Ensure personas remain canonical.

### Step 14 - Rerun benchmark and evaluate

Use the same hospital benchmark prompt again.

Evaluate these exact fields:

- `ba_source`
- `ba_quality_compare`
- `ba_quality_breakdown`
- `ba_af_quality_errors`
- `ba_candidate_compare`
- `ba_af_raw_preview`

Desired result:

Best case:

- `ba_source = "af_llm"`

Acceptable interim result:

- fallback still happens, but
- AF score gap is much smaller
- `evidence_quality > 0`
- `coverage = 1.0`
- traceability close to native

## Sprint 5E Success Criteria

Minimum pass:

- AF unique journeys = 10
- `coverage_below_native` removed
- `coverage_below_threshold` removed
- `evidence_quality > 0`
- AF traceability improved

Strong pass:

- AF score within threshold of native
- only 1-2 minor AF errors left

Full pass:

- `ba_source = "af_llm"`

## Recommended implementation order

Phase A - coverage

- Add missing journey detection
- Add prompt constraint
- Add completion repair pass

Phase B - evidence

- Inject structured RAG block into AF prompt
- Attach per-story evidence IDs
- Improve evidence selection

Phase C - traceability

- Add trace_hints instruction
- Add deterministic trace hint enrichment

Phase D - debug/tests

- Add grounding summary
- Add trace summary
- Add Sprint 5E tests
- Rerun benchmark
