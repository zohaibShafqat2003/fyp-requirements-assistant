# Sprint 5B - Business Analyst Refinement Guide

## NFR Leakage, Story Quality, AC Diversity, RAG Usage

## Execution Status (Updated 2026-04-22)

- Step 1 complete: NFR-topic guard added in BA native generator (`_is_nfr_topic`) with functional-story filtering and NFR link carry-over.
- Step 2 complete: story grammar guard enforced (`_is_valid_story`, `_rewrite_story`) before BA output canonicalization.
- Step 3 complete: journey-specific AC profiles added (`_AC_PATTERNS`, `_build_acceptance_criteria`) to reduce template repetition.
- Step 4 complete: per-journey RAG evidence assignment retained with deterministic cap (`_build_rag_ids_by_journey`, `_select_story_rag_ids`).
- Step 5 complete: story depth enrichment added for key journeys (`_enrich_story_goal`).
- Step 6 complete: deterministic 2-per-journey coverage logic preserved (`STORIES_PER_JOURNEY=2`).
- Step 7 complete: Sprint 5B quality tests added in `apps/api/tests/sprint5/test_business_analyst_sprint5b_refinement.py`.
- AF/MAF parity: AF quality guard now detects NFR leakage patterns and falls back to deterministic native BA when violated.

Verification:
- `.venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5 -q` -> 18 passed

## Sprint 5B Objective

Goal:

Fix BA output quality issues without changing architecture.

Specifically:

- Remove malformed stories
- Stop NFR leakage into BA
- Reduce AC templating
- Improve RAG diversity
- Improve story realism

## Sprint Scope

IN SCOPE:

- `Business_Analyze` logic
- story generation patterns
- AC generation
- NFR handling inside BA
- RAG usage inside BA

OUT OF SCOPE:

- DDA
- RAG architecture
- System Analyst
- UIUX / LeadDev

## Step-by-Step Implementation

### Step 1 - Fix NFR Leakage (Critical)

Current problem:

Stories like:

- "As a Hospital Admin, I want to data backup and recovery strategy."
- "As a Hospital Admin, I want to system availability monitoring."

These are not valid functional user stories.

What to implement:

Rule: BA must generate only functional user stories.

Implementation:

Add a filter before story creation:

```python
def is_nfr_topic(title, story):
    keywords = [
        "availability", "backup", "recovery",
        "performance", "scalability", "uptime"
    ]
    return any(k in title.lower() or k in story.lower() for k in keywords)
```

Then:

```python
if is_nfr_topic(...):
    # DO NOT create BA story
    # Instead attach as:
    linked_nfr_ids = [...]
    continue
```

Result:

- BA outputs functional stories only
- NFRs flow to Validator, LeadDev, and `linked_nfr_ids`

### Step 2 - Enforce Valid Story Grammar

Current problem:

Broken structure:

- "I want to data backup and recovery strategy"

Rule:

Every story must follow:

`As a <Persona>, I want to <ACTION VERB + OBJECT>, so that <BUSINESS VALUE>`

Implementation:

Add validator:

```python
def is_valid_story(story_text):
    return (
        "As a" in story_text and
        "I want to" in story_text and
        "so that" in story_text
    )
```

Enforce:

```python
if not is_valid_story(story):
    story = rewrite_story(story, persona, journey)
```

Rewrite template:

```python
f"As a {persona}, I want to {action}, so that {value}."
```

### Step 3 - Fix Acceptance Criteria Templating

Current problem:

Repeated AC pattern across all journeys:

- filter by date
- RBAC
- audit log
- reason code

Solution: AC generator by journey type.

Implementation:

Create AC profiles:

```python
AC_PATTERNS = {
    "appointment_management": [
        "System shall validate slot availability before booking.",
        "System shall prevent double booking.",
        "System shall send confirmation notification."
    ],
    "lab_management": [
        "System shall validate sample identity before processing.",
        "System shall ensure test result accuracy validation.",
        "Critical results shall trigger alert notification."
    ],
    "transaction_processing": [
        "System shall generate invoice with correct billing items.",
        "System shall validate payment method before processing.",
        "System shall log all financial transactions."
    ],
}
```

Apply:

```python
acs = AC_PATTERNS.get(journey, default_ac)
```

Result:

- journey-specific ACs
- realistic ACs
- non-repetitive ACs

### Step 4 - Improve RAG Diversity

Current problem:

Many stories use the same RAG IDs repeatedly.

Goal:

Different journeys should use different evidence.

Implementation:

Step 1: group RAG hits by journey.

```python
rag_by_journey = group_rag_hits_by_journey(rag_hits)
```

Step 2: assign journey-relevant evidence per story.

```python
story.links["rag_hit_ids"] = rag_by_journey[journey][:3]
```

Optional diversity boost:

```python
sample(rag_hits, k=3)
```

Result:

- better grounding
- less repetition
- more realistic BA behavior

### Step 5 - Improve Story Depth

Current problem:

Stories are structurally correct but shallow.

Add depth using:

1. edge cases
2. constraints
3. exceptions

Example upgrade:

Before: `Patient schedules appointment`

After: `Patient schedules appointment with validation for slot conflicts and emergency override handling`

Implementation:

```python
def enrich_story(action, journey):
    if journey == "appointment_management":
        return action + " with validation for slot conflicts and emergency overrides"
    return action
```

### Step 6 - Coverage Control (Important)

Problem:

Uneven story distribution across journeys.

Solution:

```python
stories_per_journey = 2
for journey in journeys:
    generate_n_stories(journey, n=2)
```

Result:

- balanced coverage
- deterministic output

### Step 7 - Add BA Quality Tests

Required tests:

1. No NFR stories

```python
assert "backup" not in story.title.lower()
```

2. Valid grammar

```python
assert "As a" in story.story
assert "I want to" in story.story
assert "so that" in story.story
```

3. AC diversity

```python
assert len(set(ac_patterns)) > threshold
```

4. Journey coverage

```python
assert all(j in used_journeys for j in context_pack.journeys)
```

5. Persona governance

```python
assert persona in allowed_roles
```

## Sprint 5B Success Criteria

Must pass all:

- no malformed stories
- no NFR leakage
- ACs are diverse
- stories are domain-specific
- RAG IDs vary across stories
- coverage balanced across journeys
- deterministic output

## When to Move Forward

Move to next sprint if:

- BA stories look realistic
- no template patterns dominate
- Validator output improves
- UIUX gets better input
