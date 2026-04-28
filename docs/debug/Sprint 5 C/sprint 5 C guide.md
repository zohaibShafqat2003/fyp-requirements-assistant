# Sprint 5C - Complete Step-by-Step Implementation Guide

Business_Analyze cleanup for NFR separation, AC quality, RAG diversity, and missing coverage.
Includes both MAF (native deterministic path) and AF (Agent Framework path).

Sprint 5C is a refinement sprint, not a redesign sprint.
The goal is to close the remaining BA issues after Sprint 5B so you can confidently move to the next agent.

Latest BA runs are already strong in role governance, story grammar, and downstream usability, but there are still four remaining issues:

- standalone NFR-style items are still leaking into `stories[]`, including availability and performance journeys
- acceptance criteria are still too repetitive across unrelated stories
- evidence reuse is still concentrated on a small recurring set of hit IDs across many stories
- some hospital-critical flows from System Analyst are still underrepresented in BA compared with benchmark scope, such as triage, bed allocation, insurance, and dispensing depth

## 1. Sprint 5C objective

Main goal:

Make `Business_Analyze` output:

- only real business workflow stories
- no standalone NFR stories inside `stories[]`
- more journey-specific and less templated ACs
- more diverse evidence per story
- stronger coverage of missing core business flows
- consistent behavior in both:
- MAF native path
- AF path

## 2. Important architecture reminder: MAF and AF

The system has two BA execution paths:

MAF:

- native deterministic Business Analyst path
- implement core logic changes here first

Typical files:

- `apps/api/maf/agents/business_analyst.py`
- `apps/api/maf/runner.py`

AF:

- Agent Framework path, used in shadow or active mode
- must preserve same contract and governance rules as MAF

Typical files:

- `apps/api/af/agents/business_analyst.py`
- `apps/api/af/runner.py`

Rule for Sprint 5C:

- implement logic first in MAF
- then align AF prompts, normalization, and post-processing
- never let AF look better while violating MAF rules
- never let MAF and AF drift on schema, journey rules, or story filtering

The project already treats BA as a dual-path node with native generation plus AF integration and normalization, so Sprint 5C must preserve parity.

## 3. Current known issues from latest run

Issue A - NFR leakage:

`stories.json` still contains:

- `journey: "availability"` -> "Hospital Admin Monitors System Availability"
- `journey: "performance"` -> "Doctor Assesses Patient Load Performance"

These are not business workflow stories.

Issue B - AC repetition:

Many stories still reuse the same compliance-heavy AC pattern:

- audit log persistence
- UTC timestamp and actor ID
- 403 unauthorized
- reason code validation
- P95 timing phrases

Issue C - RAG concentration:

BA still overuses same evidence IDs in many stories:

- `US-C2-3127`
- `US-C2-3063`
- `US-C2-3388`

Issue D - Missing domain coverage:

System Analyst confirms broader hospital scope than BA currently reflects, including:

- emergency / triage
- bed allocation
- insurance-assisted billing
- pharmacy dispensing depth

## 4. Sprint 5C scope

In scope:

- BA story filtering
- BA AC generation
- BA evidence selection
- BA coverage planner
- BA normalization/linting
- BA MAF/AF parity

Out of scope:

- DDA redesign
- System Analyst redesign
- core RAG engine redesign
- UIUX redesign
- LeadDev redesign

## 5. Sprint 5C deliverables

Create these docs:

- `docs/debug/SPRINT5C_PLAN.md`
- `docs/debug/SPRINT5C_BAD_BASELINE.md`
- `docs/debug/SPRINT5C_SCORECARD.md`
- `docs/debug/SPRINT5C_FIXED_RESULT.md`

Create tests under:

- `apps/api/tests/sprint5c/`

Recommended tests:

- `test_ba_no_nfr_stories.py`
- `test_ba_nfrs_separated.py`
- `test_ba_ac_diversity.py`
- `test_ba_rag_diversity.py`
- `test_ba_missing_hospital_flows.py`
- `test_ba_story_contract_regression.py`
- `test_ba_maf_af_parity.py`

## 6. Step 1 - Capture Sprint 5C baseline

Before changing code, document current broken state.

Save in `SPRINT5C_BAD_BASELINE.md`.

Record:

- standalone NFR stories present in `stories[]`
- repeated AC patterns
- repeated evidence IDs across unrelated stories
- missing journey coverage compared with SA output

Use current run as evidence:

- BA state
- BA diff
- BA RAG
- SA state
- final stories output

## 7. Step 2 - Add explicit NFR separation in MAF BA

This is the highest-priority fix.

Problem:

NFR-like items are being emitted as normal stories.

Fix:

Add deterministic NFR classifier before final BA story emission.

Implementation in MAF:

In `apps/api/maf/agents/business_analyst.py`, add helper:

```python
NFR_KEYWORDS = {
    "availability",
    "performance",
    "latency",
    "uptime",
    "backup",
    "recovery",
    "scalability",
    "throughput",
    "resilience",
    "monitoring",
    "reliability",
}

def looks_like_nfr_story(title: str, journey: str, tags: list[str], story: str) -> bool:
    text = " ".join([
        title or "",
        journey or "",
        story or "",
        " ".join(tags or []),
    ]).lower()
    return any(k in text for k in NFR_KEYWORDS)
```

Then before appending to `stories[]`:

```python
if looks_like_nfr_story(
    candidate.get("title", ""),
    candidate.get("journey", ""),
    candidate.get("tags", []),
    candidate.get("story", ""),
):
    derived_nfrs.append(convert_story_to_nfr(candidate))
    continue
```

## 8. Step 3 - Define where separated NFRs go

Two options:

Option A (recommended):

Add proper state field:

```python
state["derived_nfrs"] = [...]
```

Option B (temporary):

- keep them in BA-local collection
- expose via debug notes
- pass later to Validator/LeadDev

Suggested NFR object shape:

```json
{
  "id": "NFR-AVAIL-001",
  "category": "availability",
  "title": "System Availability Monitoring",
  "statement": "The system shall monitor availability of critical services and alert on downtime exceeding configured thresholds.",
  "metrics": [
    "Monthly uptime >= 99.95%",
    "Critical outage alert <= 5 minutes",
    "P95 response time < 500 ms for key endpoints"
  ],
  "source": "business_analyst",
  "linked_story_ids": [],
  "evidence_ids": []
}
```

## 9. Step 4 - Enforce BA journey allowlist

Problem:

BA currently allows invalid story journeys like availability and performance.

Fix:

Only permit BA stories whose journeys are included in `context_pack.core_journeys` from System Analyze.

Implementation:

```python
allowed_journeys = set(context_pack.get("core_journeys", []))

def validate_story_journey(story: dict, allowed_journeys: set[str]) -> bool:
    return story.get("journey") in allowed_journeys
```

Before finalizing a story:

```python
if not validate_story_journey(candidate, allowed_journeys):
    if looks_like_nfr_story(...):
        derived_nfrs.append(convert_story_to_nfr(candidate))
        continue
    candidate = remap_story_to_allowed_journey(candidate, allowed_journeys)
```

Rule:

If story is not a valid business journey and looks like NFR, remove from `stories[]`.

## 10. Step 5 - Refactor AC generation into layered templates

Problem:

ACs are still too repetitive across unrelated stories.

Fix:

Generate ACs in layers:

- one journey-specific business rule set
- one persona-specific operational rule
- one shared compliance/security rule
- optional one performance/edge-case rule only if relevant

A. Common fragments (use sparingly):

```python
COMMON_AC_FRAGMENTS = {
    "audit": "Action is recorded with actor ID, UTC timestamp, and correlation ID.",
    "rbac": "Only authorized roles can perform this action; unauthorized attempts return 403.",
    "reason_code": "Exception or override actions require a reason code before completion.",
}
```

B. Journey-specific AC fragments:

```python
JOURNEY_ACS = {
    "appointment_management": [
        "Slot availability is revalidated before confirmation.",
        "Overlapping appointments are blocked before save.",
        "Queue conflicts trigger notification to impacted staff and patient."
    ],
    "lab_management": [
        "Sample barcode and patient identity must match the ordered test.",
        "Critical thresholds require escalation within configured SLA.",
        "Result release is blocked until quality checks pass."
    ],
    "patient_onboarding": [
        "Admission cannot complete without verified demographics and emergency contact.",
        "Insurance or billing classification must be validated before inpatient assignment.",
        "Bed or care-location assignment is recorded before handoff."
    ],
    "prescription_management": [
        "Allergy and contraindication checks must complete before approval.",
        "Unsafe renewals are blocked pending review.",
        "Substitutions require explicit pharmacist confirmation."
    ],
    "transaction_processing": [
        "Charge codes must be validated before invoice generation.",
        "Insurance-adjusted and self-pay amounts are calculated separately.",
        "Payment settlement updates outstanding balance immediately."
    ],
    "clinical_recording": [
        "Patient identity must be verified before note entry.",
        "Signed notes become read-only except through amendment workflow.",
        "Mandatory clinical fields are required before save."
    ],
    "patient_monitoring": [
        "Critical thresholds trigger alerts immediately.",
        "Acknowledged alerts require escalation or intervention note.",
        "Trend panels display latest clinically relevant values."
    ],
    "record_management": [
        "Before/after values are retained for approved updates.",
        "Record version increments after authorized changes.",
        "Role-restricted sections remain masked for unauthorized users."
    ],
    "audit_and_compliance": [
        "Exception approvals require documented justification.",
        "Sensitive audit views are restricted to approved roles.",
        "High-risk events are filterable by actor, period, and category."
    ],
    "reporting_analytics": [
        "Report filters are validated before generation.",
        "Published reports include freshness timestamp.",
        "Restricted metrics are masked for unauthorized viewers."
    ],
}
```

C. Persona refinement:

Add one persona-driven AC where useful.

Examples:

- Receptionist: queue handling, demographic capture
- Billing Officer: settlement, aging bucket, claims
- Lab Technician: barcode, sample, result verification
- Pharmacist: substitution, allergy checks, dispense confirmation

## 11. Step 6 - Add AC de-dup and repetition guard

Even good templates can drift into repetition.

Implementation:

```python
def normalize_ac(ac: str) -> str:
    return ac.lower().strip()

def dedupe_acs(acs: list[str]) -> list[str]:
    seen = set()
    out = []
    for ac in acs:
        norm = normalize_ac(ac)
        if norm not in seen:
            out.append(ac)
            seen.add(norm)
    return out
```

Then add a pattern-family limiter:

```python
GENERIC_PATTERNS = [
    "utc timestamp",
    "actor id",
    "unauthorized attempts return 403",
    "reason code",
    "audit log",
]

def generic_pattern_count(acs: list[str]) -> int:
    text = " ".join(acs).lower()
    return sum(1 for p in GENERIC_PATTERNS if p in text)
```

Rule:

Do not allow too many generic control patterns in same story unless journey truly requires them.

## 12. Step 7 - Improve per-story RAG selection in MAF

Problem:

BA still attaches very similar evidence bundles across unrelated stories.

Fix:

Select evidence per story using journey plus persona first.

Implementation:

```python
def select_story_rag_hits(all_hits: list[dict], journey: str, persona: str, k: int = 3) -> list[dict]:
    exact = [
        h for h in all_hits
        if normalize_journey(h.get("journey")) == normalize_journey(journey)
        or normalize_persona(h.get("persona")) == normalize_persona(persona)
    ]

    chosen = diversify_hits(exact, k=k)
    if len(chosen) < k:
        fallback = diversify_hits(all_hits, k=10)
        for hit in fallback:
            if hit not in chosen:
                chosen.append(hit)
            if len(chosen) == k:
                break
    return chosen[:k]
```

Diversification helper:

```python
def diversify_hits(hits: list[dict], k: int) -> list[dict]:
    out = []
    seen_titles = set()
    seen_sources = set()
    for h in sorted(hits, key=lambda x: x.get("score", 0), reverse=True):
        title = (h.get("title") or "").lower()
        source = h.get("source") or ""
        if title in seen_titles and source in seen_sources:
            continue
        out.append(h)
        seen_titles.add(title)
        seen_sources.add(source)
        if len(out) == k:
            break
    return out
```

Expected result:

- appointment stories use appointment evidence
- lab stories prefer lab and result evidence
- compliance stories prefer compliance and access evidence
- billing stories should not look like appointment stories

## 13. Step 8 - Improve AF BA path to match MAF

After MAF logic is fixed, align AF.

In AF path (`apps/api/af/agents/business_analyst.py`), update instructions so model:

- never emits NFR-only items as business stories
- only uses allowed business journeys from context
- produces fewer generic ACs
- varies evidence by story purpose
- prefers business workflows over system-quality themes unless explicitly linked as NFR

Example AF instruction additions:

- "Only generate functional business user stories."
- "Do not create standalone stories for availability, performance, backup, recovery, scalability, or uptime."
- "If non-functional requirements are implied, return them as derived NFR candidates rather than business stories."
- "Only use journey IDs from context_pack.core_journeys."
- "Acceptance criteria must be specific to the story journey and persona; avoid repeating same audit/log phrasing across all stories."

Also keep AF normalization in runner (`apps/api/af/runner.py` or BA post-processing):

- filter NFR leakage
- normalize journeys to allowed set
- run same story lint as MAF

## 14. Step 9 - Add missing hospital coverage slots

Problem:

System Analyze confirms hospital benchmark scope includes key flows still not strongly represented.

Fix:

Add deterministic required story slots if normal generation misses them.

Required coverage list:

Guarantee at least one story each for:

- emergency triage prioritization
- bed allocation / inpatient placement
- insurance claim handling
- medication dispensing / substitution

Implementation:

Map to existing SA journeys if you do not want new journey IDs:

```python
REQUIRED_STORY_SLOTS = [
    {"journey": "patient_onboarding", "persona": "Nurse", "theme": "triage"},
    {"journey": "patient_onboarding", "persona": "Receptionist", "theme": "bed_allocation"},
    {"journey": "transaction_processing", "persona": "Billing Officer", "theme": "insurance_claim"},
    {"journey": "prescription_management", "persona": "Pharmacist", "theme": "dispensing"},
]
```

If normal planner does not create them, inject using deterministic templates.

## 15. Step 10 - Add final BA story linter

Before BA writes stories to state, lint each story.

Required lint checks:

Reject or reroute story if:

- invalid journey
- malformed story grammar
- looks like NFR-only topic
- missing flow for functional story
- empty or overly generic ACs
- evidence IDs too concentrated for unrelated story type

Example:

```python
def lint_ba_story(story: dict, allowed_journeys: set[str]) -> list[str]:
    errors = []

    if story.get("journey") not in allowed_journeys:
        errors.append("invalid_journey")

    text = story.get("story", "")
    if not ("As a " in text and " I want to " in text and " so that " in text):
        errors.append("invalid_story_grammar")

    if looks_like_nfr_story(
        story.get("title", ""),
        story.get("journey", ""),
        story.get("tags", []),
        story.get("story", "")
    ):
        errors.append("nfr_leakage")

    if story.get("journey") in allowed_journeys and not story.get("flow"):
        errors.append("missing_flow")

    if len(story.get("ac", [])) == 0:
        errors.append("missing_ac")

    return errors
```

Rule:

- NFR leakage -> reroute to `derived_nfrs`
- malformed story -> rewrite
- invalid journey -> remap or reject

## 16. Step 11 - Add Sprint 5C tests

`test_ba_no_nfr_stories.py`:

Assert no BA story has journey in:

- availability
- performance
- backup
- recovery

`test_ba_nfrs_separated.py`:

Assert NFR-like items are stored outside `stories[]`.

`test_ba_ac_diversity.py`:

Assert unrelated journey stories do not share near-identical AC bundles.

`test_ba_rag_diversity.py`:

Assert evidence IDs are not identical across unrelated journeys.

`test_ba_missing_hospital_flows.py`:

Assert at least one story exists for:

- triage
- bed allocation / placement
- insurance claim
- dispensing/substitution

`test_ba_story_contract_regression.py`:

Ensure all remaining BA stories still match canonical story schema.

`test_ba_maf_af_parity.py`:

Run same input through native and AF-normalized BA path and ensure:

- no NFR leakage in either
- allowed journeys only
- similar coverage structure

## 17. Step 12 - Re-run and inspect exact outputs

After implementation, rerun pipeline and inspect:

- `GET /maf/debug/state/{run_id}/Business_Analyze`
- `GET /maf/debug/diff/{run_id}/Business_Analyze`
- `GET /maf/debug/rag/{run_id}/Business_Analyze`
- final `stories.json`
- if AF active/shadow is enabled, compare thread output too

Expected:

- no availability story in `stories[]`
- no performance story in `stories[]`
- fewer repeated AC bundles
- more varied evidence IDs by story cluster
- missing hospital flows represented

## 18. Sprint 5C success criteria

Sprint 5C can close only when all are true:

- no standalone NFR stories in `stories[]`
- all story journeys come from allowed business journeys
- ACs are more journey-specific and less repetitive
- evidence IDs vary more across different stories
- missing hospital business flows are represented
- MAF and AF BA paths both preserve same cleanup rules
- downstream UIUX still consumes stories cleanly

Sprint 5C is not about rewriting Business Analyst.
It is about removing final structural defects so BA becomes a clean, reusable, system-wide requirements engine.
