# Sprint 5F - Complete Step-by-Step Implementation Guide

Universal Anti-Generic Story Fix for AF Business Analyst.
This sprint forces AF BA to produce operationally specific stories anchored to selected flows and capabilities, not generic CRUD-style paraphrases.

Sprint 5F is a precision fix sprint, not a redesign sprint.
The goal is to eliminate structurally weak stories that pass schema validation but fail as real requirements artifacts.
Every fix must be universal — it must work on any domain brief (hospital, finance, ecommerce), not only the current benchmark.

## 1. Sprint 5F objective

Main goal:

Make AF `Business_Analyze` output:

- zero unrepaired generic stories
- every story anchored to at least one selected flow from the rich brief
- every story scoring at or above the minimum specificity threshold
- every capability cluster represented by at least one concrete operational story
- all anti-generic rules enforced consistently regardless of domain

## 2. What makes a story generic

A story is too generic when it has most of these traits:

- Vague action: view, manage, update, process
- Vague object: records, data, system, information
- Weak business value: "so that efficiency improves"
- No selected flow linkage
- No operational constraint
- No event or state transition
- No domain-specific noun phrase

Generic title patterns to detect:

- "view records"
- "manage data"
- "update system"
- "process information"
- "review details"
- "track progress"
- "access record"
- "generate report"

Generic object words: data, record, records, information, system, details

Generic value patterns:

- "so that efficiency is improved"
- "so that time is saved"
- "so that quality is improved"

## 3. Architecture reminder: AF path

Sprint 5F targets the AF path.

The AF path is the Agent Framework path where the language model generates stories directly.
The MAF path is the native deterministic path that implements explicit business logic.

Sprint 5F rule:

- implement the specificity scorer, generic detector, and repair logic as Python utilities
- apply them as a post-generation repair pass after AF returns stories
- also add universal anti-generic instructions directly to the AF BA generation prompt
- never let AF output generic stories that pass without either being repaired or flagged

Relevant files:

- `apps/api/af/agents/business_analyst.py`
- `apps/api/maf/agents/business_analyst.py` (for parity where applicable)

## 4. Current known issues

Issue A - Generic story titles:

AF produces stories with titles like:

- "Doctor views medical records"
- "User generates report"
- "Receptionist registers information"
- "Admin updates system settings"

These satisfy story grammar but carry no operational information.

Issue B - Missing selected flow linkage:

AF stories do not reference the selected flows from the rich brief.
A story about scheduling does not state whether it targets appointment booking, follow-up scheduling, or walk-in registration.

Issue C - Shallow acceptance criteria:

Generic stories produce generic ACs:

- "System allows user to view records."
- "Information is updated successfully."

No operational business rule, no edge case, no measurable outcome.

Issue D - Capability blindspot:

AF can generate 20 stories that cluster around two or three easy journeys while leaving entire capability blocks (billing, emergency, pharmacy) underrepresented.

## 5. Sprint 5F scope

In scope:

- AF story schema: add `selected_flow_refs` and `capability_name` fields
- Specificity scorer: `score_story_specificity()`
- Generic detector: `detect_generic_stories()`
- Repair pass: `repair_generic_stories()`
- Capability-to-journey map builder
- Capability quota enforcement
- AF BA prompt additions
- Per-story debug fields
- Per-run genericity summary debug fields
- Sprint 5F tests

Out of scope:

- DDA redesign
- RAG engine redesign
- System Analyst redesign
- UIUX redesign
- LeadDev redesign
- MAF-specific business logic changes beyond parity alignment

## 6. Sprint 5F deliverables

Create these docs:

- `docs/debug/Sprint 5F/sprint 5F guide.md` (this file)
- `docs/debug/SPRINT5F_PLAN.md`
- `docs/debug/SPRINT5F_BAD_BASELINE.md`
- `docs/debug/SPRINT5F_SCORECARD.md`
- `docs/debug/SPRINT5F_FIXED_RESULT.md`

Create tests under:

- `apps/api/tests/sprint5f/`

Recommended tests:

- `test_ba_af_story_has_flow_refs.py`
- `test_ba_af_story_specificity_threshold.py`
- `test_ba_af_rejects_generic_titles.py`
- `test_ba_af_capability_quota.py`
- `test_ba_af_prompt_not_hospital_specific.py`

## 7. Step 1 - Capture Sprint 5F baseline

Before changing any code, document current broken state.

Save in `SPRINT5F_BAD_BASELINE.md`.

Record:

- count of AF stories with generic title patterns
- count of AF stories with empty `selected_flow_refs`
- count of AF stories with specificity score below 0.75
- capability clusters with zero story coverage
- per-story list of titles that are too generic

Use current run as evidence:

- BA state from `GET /maf/debug/state/{run_id}/Business_Analyze`
- BA diff from `GET /maf/debug/diff/{run_id}/Business_Analyze`
- final `stories.json`
- AF thread output if shadow mode is active

## 8. Step 2 - Add selected flow fields to AF story schema

This is the most important structural fix.

Each AF story must carry:

```json
{
  "capability_name": "Appointments and OPD",
  "selected_flow_refs": ["appointment booking", "follow-up booking"]
}
```

Implementation:

In `apps/api/af/agents/business_analyst.py`, update the story schema or TypedDict to include these two fields.

Update the AF BA prompt to require these fields in every generated story.

Validation rule:

Any story with empty or missing `selected_flow_refs` is sent to the repair pass before being emitted.

Why this matters:

This forces AF to generate from what the user actually asked for via the rich brief, not from a generic domain template.

## 9. Step 3 - Implement the universal specificity scorer

Add this function to BA scoring utilities.

```python
def score_story_specificity(story: dict) -> float:
    score = 0.0

    title = (story.get("title") or "").lower()
    text = (story.get("story") or "").lower()
    flow = story.get("flow") or []
    entities = story.get("entities") or []
    selected_flow_refs = story.get("selected_flow_refs") or []

    # concrete operational action
    specific_verbs = [
        "book", "reschedule", "cancel", "triage", "admit", "discharge",
        "dispense", "reconcile", "verify", "escalate", "allocate",
        "transfer", "approve", "tag", "track", "generate"
    ]
    if any(v in title or v in text for v in specific_verbs):
        score += 0.20

    # concrete business object
    if len(entities) >= 2:
        score += 0.15

    # explicit selected-flow linkage
    if selected_flow_refs:
        score += 0.25

    # multi-step workflow present
    if len(flow) >= 3:
        score += 0.15

    # operational value, not vague value
    vague_values = ["improve efficiency", "save time", "improve quality"]
    business_value = (story.get("business_value") or "").lower()
    if business_value and business_value not in vague_values:
        score += 0.10

    # trace richness
    trace = story.get("trace_hints") or {}
    if len(trace.get("api_hints", [])) >= 2 and len(trace.get("entity_hints", [])) >= 2:
        score += 0.15

    return round(min(score, 1.0), 4)
```

Minimum passing threshold:

```python
MIN_SPECIFICITY_SCORE = 0.75
```

Stories below threshold are sent to repair first, then rejected if repair cannot raise them above threshold.

## 10. Step 4 - Implement the generic-story detector

This is a separate rule, not just scoring. Some stories score low but are not generically phrased. Some stories score okay but match known generic title patterns. Both must be caught.

```python
GENERIC_TITLE_PATTERNS = [
    "view records",
    "manage data",
    "update system",
    "process information",
    "review details",
    "track progress",
    "access record",
    "generate report",
]

GENERIC_OBJECT_WORDS = {
    "data", "record", "records", "information", "system", "details"
}

GENERIC_VALUE_PATTERNS = [
    "so that efficiency is improved",
    "so that time is saved",
    "so that quality is improved",
]

def detect_generic_stories(stories: list[dict]) -> list[dict]:
    flagged = []
    for story in stories:
        title = (story.get("title") or "").lower()
        business_value = (story.get("business_value") or "").lower()
        selected_flow_refs = story.get("selected_flow_refs") or []

        has_generic_title = any(p in title for p in GENERIC_TITLE_PATTERNS)
        has_generic_value = any(p in business_value for p in GENERIC_VALUE_PATTERNS)
        has_no_flow_refs = not selected_flow_refs

        if has_generic_title and has_generic_value and has_no_flow_refs:
            story["genericity_flags"] = ["generic_title", "generic_value", "missing_flow_refs"]
            story["generic_story_detected"] = True
            flagged.append(story)

    return flagged
```

## 11. Step 5 - Implement the repair pass

Do not immediately discard generic stories. Repair them first.

Repair strategy:

1. Identify journey for the story.
2. Identify compatible capability from `capability_journey_map`.
3. Choose one selected flow from that capability.
4. Rewrite title, story body, and objective around that selected flow.

Repair priority order:

1. Missing flow anchor
2. Vague title
3. Vague value
4. Shallow ACs
5. Missing operational noun phrase

The repair output depends on selected flows from the rich brief, not on domain-hardcoded rules. This makes the fix universal.

```python
def repair_generic_stories(
    stories: list[dict],
    rich_capabilities: list[dict],
    capability_journey_map: dict,
    context_pack: dict,
    rag_hits: list[dict],
) -> list[dict]:
    repaired = []
    for story in stories:
        if not story.get("generic_story_detected"):
            repaired.append(story)
            continue

        journey = story.get("journey")
        capability = resolve_capability_for_journey(journey, capability_journey_map)
        selected_flows = get_selected_flows_for_capability(capability, rich_capabilities)

        if not selected_flows:
            story["repair_status"] = "no_flow_available"
            repaired.append(story)
            continue

        chosen_flow = selected_flows[0]
        story["selected_flow_refs"] = [chosen_flow]
        story["capability_name"] = capability
        story["title"] = build_specific_title(story, chosen_flow, context_pack)
        story["story"] = build_specific_story_text(story, chosen_flow, context_pack)
        story["business_value"] = build_specific_value(story, chosen_flow)
        story["generic_story_detected"] = False
        story["repair_status"] = "repaired"
        repaired.append(story)

    return repaired
```

Example universal repair outcome:

Instead of "Doctor views medical records":

- "Doctor reviews prior consultation history before follow-up decision" (if follow-up booking is a selected flow)
- "Doctor verifies discharge summary before inpatient release" (if inpatient discharge is a selected flow)

The exact rewrite depends on selected flows, not hospital-specific hardcoding.

## 12. Step 6 - Build the capability-to-journey map dynamically

Do not hardcode this map. Derive it from the rich brief at runtime.

```python
def build_capability_journey_map(rich_capabilities: list[dict]) -> dict:
    cap_map = {}
    for cap in rich_capabilities:
        cap_name = cap.get("name") or cap.get("capability_name", "")
        journeys = cap.get("journeys") or []
        cap_map[cap_name] = journeys
    return cap_map
```

Then require:

- every story maps back to one capability cluster
- every major capability produces at least one story

This prevents AF from over-focusing on easy generic stories while ignoring entire capability areas.

## 13. Step 7 - Add capability quota enforcement

Universal rule:

For each capability block in the rich brief, at least one story must directly reference one selected flow from that capability.

```python
def check_capability_quota(
    stories: list[dict],
    rich_capabilities: list[dict],
) -> list[str]:
    covered = {story.get("capability_name") for story in stories if story.get("capability_name")}
    missing = []
    for cap in rich_capabilities:
        cap_name = cap.get("name") or cap.get("capability_name", "")
        if cap_name not in covered:
            missing.append(cap_name)
    return missing
```

If any capability is missing, trigger targeted story generation for one selected flow from that capability before finalizing output.

This is stronger than journey coverage alone because it prevents AF from covering all journeys but still ignoring explicitly listed capability areas from the brief.

## 14. Step 8 - Add universal anti-generic instructions to AF BA prompt

Add these instructions to the AF BA generation prompt:

- Do not generate generic stories.
- Every story must map to at least one selected flow from the input brief.
- Prefer operational workflows over broad CRUD-style statements.
- Avoid vague titles like "View Records", "Manage Data", "Update System", or "Generate Report" unless they are qualified by a concrete business workflow.
- Each story must include: a concrete business action, a concrete business object, a selected flow reference, and operational acceptance criteria tied to real workflow behavior.
- If two candidate stories are possible, choose the more operationally specific one.
- Every story must include `capability_name` and `selected_flow_refs` fields.

These instructions are domain-neutral and will work for hospital, finance, ecommerce, or any other domain.

## 15. Step 9 - Wire post-generation repair pass into BA pipeline

After AF returns stories, run the repair pass before writing to state.

```python
generic_flags = detect_generic_stories(af_stories)

if generic_flags:
    af_stories = repair_generic_stories(
        stories=af_stories,
        rich_capabilities=rich_capabilities,
        capability_journey_map=capability_journey_map,
        context_pack=context_pack,
        rag_hits=rag_hits,
    )
```

Then run quota check:

```python
missing_caps = check_capability_quota(af_stories, rich_capabilities)
if missing_caps:
    af_stories = fill_missing_capability_slots(
        stories=af_stories,
        missing_capabilities=missing_caps,
        rich_capabilities=rich_capabilities,
        capability_journey_map=capability_journey_map,
        context_pack=context_pack,
    )
```

Then score all stories:

```python
for story in af_stories:
    story["specificity_score"] = score_story_specificity(story)
```

## 16. Step 10 - Add debug fields

Persist per-run genericity summary in BA state:

```json
{
  "ba_af_genericity_summary": {
    "generic_story_count_before_repair": 0,
    "generic_story_count_after_repair": 0,
    "stories_missing_flow_refs": 0,
    "stories_below_specificity_threshold": 0
  }
}
```

Persist per story:

```json
{
  "specificity_score": 0.86,
  "genericity_flags": [],
  "generic_story_detected": false,
  "repair_status": null,
  "selected_flow_refs": ["appointment booking"],
  "capability_name": "Appointments and OPD"
}
```

These fields allow you to inspect whether Sprint 5F is working for any domain brief without re-reading the story text manually.

## 17. Step 11 - Add Sprint 5F tests

`test_ba_af_story_has_flow_refs.py`:

Assert every AF story has non-empty `selected_flow_refs`.

```python
for story in af_stories:
    assert story.get("selected_flow_refs"), f"Story missing flow refs: {story.get('title')}"
```

`test_ba_af_story_specificity_threshold.py`:

Assert every AF story has `specificity_score >= 0.75`.

```python
for story in af_stories:
    score = story.get("specificity_score", 0)
    assert score >= 0.75, f"Story below threshold ({score}): {story.get('title')}"
```

`test_ba_af_rejects_generic_titles.py`:

Assert no story has an unrepaired generic title pattern.

```python
for story in af_stories:
    title = (story.get("title") or "").lower()
    for pattern in GENERIC_TITLE_PATTERNS:
        assert pattern not in title or story.get("repair_status") == "repaired", \
            f"Unrepaired generic title: {story.get('title')}"
```

`test_ba_af_capability_quota.py`:

Assert each rich capability contributes at least one story.

```python
missing = check_capability_quota(af_stories, rich_capabilities)
assert not missing, f"Missing capability coverage: {missing}"
```

`test_ba_af_prompt_not_hospital_specific.py`:

Use a finance or ecommerce brief and verify the same anti-generic rules still fire.
This test is critical: the fix must be universal, not hospital-specific.

```python
# Run AF BA against a non-hospital brief (e.g. loan origination or order fulfillment)
# Assert selected_flow_refs populated
# Assert specificity_score >= 0.75
# Assert no unrepaired generic title patterns
# Assert capability coverage
```

## 18. Step 12 - Re-run and inspect exact outputs

After implementation, rerun pipeline and inspect:

- `GET /maf/debug/state/{run_id}/Business_Analyze`
- `GET /maf/debug/diff/{run_id}/Business_Analyze`
- final `stories.json`
- `ba_af_genericity_summary` in BA state
- per-story `specificity_score` and `genericity_flags`

Expected before/after change:

Before:

- "Doctor views records"
- "User generates report"
- "Receptionist registers information"

After:

- "Receptionist registers walk-in patient and captures emergency contact"
- "Billing Officer tags invoice for insurance claim review"
- "Pharmacist verifies substitution warning before dispense confirmation"
- "Hospital Admin reviews consent history before access exception approval"

Stories improve because they derive from selected flow + capability + operational business action, not from domain-specific hardcoding.

## 19. Validation command

`.\.venv\Scripts\python.exe -m pytest apps/api/tests/sprint5 apps/api/tests/sprint5c apps/api/tests/sprint5f -q`

## 20. Sprint 5F success criteria

Sprint 5F can close only when all are true:

- AF produces zero unrepaired generic stories on the hospital benchmark
- AF produces zero unrepaired generic stories on a non-hospital brief (finance or ecommerce)
- Every story has `selected_flow_refs` populated
- Every story has `specificity_score >= 0.75`
- Every capability cluster has at least one concrete operational story
- `ba_af_genericity_summary` shows zero `generic_story_count_after_repair`
- All Sprint 5F tests pass alongside Sprint 5 and 5C tests

Sprint 5F is not about rewriting the Business Analyst from scratch.
It is about adding a universal specificity layer so AF stories become genuinely usable as implementation-ready requirements, regardless of domain.
