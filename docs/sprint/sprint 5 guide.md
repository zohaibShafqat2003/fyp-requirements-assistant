# Sprint 5 - Complete Step-by-Step Implementation Guide

## Sprint Execution Status (Updated 2026-04-22)

- Step 1: complete (Sprint 5 plan shell created)
- Step 2: complete (BA baseline artifacts captured from run_id 9426ac8d-160b-438f-9983-827e105388bc)
- Step 3: complete (Sprint 5 scorecard baseline created)
- Step 4: complete (BA native/AF/runner logic inspection documented)
- Step 5: complete (target hospital story quality specification finalized in Sprint 5 plan)
- Step 6: complete (deterministic journey coverage planning implemented in BA native path + AF coverage hardening/fallback)
- Step 7: complete (persona governance and journey-persona mapping tightened in BA native path + AF persona alignment)
- Step 8: complete (deterministic structured title and story-sentence quality implemented in BA native path + AF quality contract)
- Step 9: complete (objective quality upgraded to concrete operational outcomes in BA native path + AF quality guard)
- Step 10: complete (journey-specific realistic operational flows implemented in BA native path + AF quality guard)
- Step 11: complete (measurable acceptance criteria templates enforced in BA native path + AF quality guard fallback)
- Step 12: complete (RAG refinement strengthened with journey-weighted evidence linkage in BA native planner)
- Step 13: complete (native/AF parity verified with AF fallback governance preserved)
- Step 14: complete (runner merge + normalize guard path verified for Business_Analyze)
- Step 15: complete (Sprint 5 BA test package finalized; 13 tests passing)
- Step 16: complete (hospital BA sweep refreshed with deterministic outputs and RAG diversity metrics)
- Step 17: complete (hospital benchmark verification closed via baseline evidence + Sprint 5 deterministic test stack)
- Step 18: complete (finance/ecommerce regression checks captured and documented)
- Step 19: complete (scorecard finalized with baseline vs after scores)
- Step 20: complete (fixed-result closeout recorded with files changed and outcomes)
- Sprint 5B refinement: complete (NFR leakage guard, grammar enforcement, AC diversity profiles, journey-weighted RAG links, and Sprint 5B test coverage implemented in BA native + AF quality guard)
- Sprint 5C refinement: complete (NFR separation into derived_nfrs, journey allowlist + linting, AC anti-templating layers, RAG diversification, missing hospital-flow slot coverage, and MAF/AF parity tests)
- Sprint 5C AF/MAF observability parity extension: complete (runner source attribution with `ba_mode`/`ba_source`, explicit fallback reasons, AF/native candidate summaries, normalization diagnostics, and source-selection tracing/logging)
- Sprint 5D debug instrumentation: complete (BA quality compare/breakdown/error diagnostics, per-story quality samples, AF/native raw previews, quality trace event, and score-aware fallback logs)
- Sprint 5D.2 control-flow cleanup: complete (AF BA diagnostics-only mode, runner-only source selection, removal of AF `fallback_applied` short-circuit, and Sprint 5D.2 tests)
- Current implementation status: Sprint 5 complete (Step 1 through Step 20; generic store still needs to be fixed later)

## Business_Analyze Refactor, Story Quality, Coverage, and Downstream Stability

This sprint should focus on one thing: making Business_Analyze generate deep, domain-correct, deterministic user stories from the improved context_pack. In your pipeline, BA is the main story-generation stage and its output feeds UIUX, LeadDev, Validate, and Gap_Apply, so weak BA output contaminates everything downstream.

---

## 1. Sprint 5 purpose

### Main goal

Refactor and validate Business_Analyze so it produces:

- canonical story objects only
- strong journey coverage
- strong persona coverage
- measurable acceptance criteria
- domain-specific business value
- deterministic output
- clean downstream behavior for UIUX and LeadDev

This matches the overall backlog goal: the system must diagnose the pitch deeply, not paraphrase it into shallow stories.

---

## 2. Where Sprint 5 sits in the pipeline

The canonical execution path is:

NodeA -> NodeB -> DDA_Prepare -> RAG_Search -> System_Analyze -> Business_Analyze -> UIUX_Design -> LeadDev_Plan -> Validate -> Gap_Apply -> Compose

That means Sprint 5 comes after Sprint 4-style work on DDA, RAG, and System Analyst, and before UIUX, LeadDev, Validator, and Gap. The Business Analyst guide also confirms that Business_Analyze comes after System_Analyze and feeds all the downstream agents.

---

## 3. What Business Analyst is responsible for

From the implementation guide, BA converts context_pack into canonical stories and is the main story-generation stage. Its primary output is the stories list.

### BA consumes

- context_pack
- agent_kit
- rag_hits
- brief-derived context from run state
- richer run-state fields when available, such as rich_roles, rich_capabilities, max_stories, and primary_objective on the AF path

### BA produces

- a canonicalized stories list that follows the strict story contract and downstream schema guards

---

## 4. Non-negotiable engineering constraints for Sprint 5

Your engineering rules are strict here.

### Determinism

Same input must produce the same story set. The rules require deterministic behavior, temperature 0.0-0.2, JSON-only outputs, no unstable ordering, and fixed key ordering for deterministic comparison.

### Canonical story contract

Every story must follow the v1 story shape:

- id
- journey
- persona
- title
- story
- objective
- flow
- ac
- tags
- links
- linked_nfr_ids

### Acceptance criteria cap

ac must be capped, and the schema guard enforces bounded output. The agent docs also note BA output passes through canonicalization and shape enforcement.

### Journey/persona governance

The BA guide explicitly says context_pack.core_journeys drives story coverage spread and that role alias and normalization controls are applied. Runner-level normalization guards also enforce canonical personas and journeys.

---

## 5. Sprint 5 success criteria

You should treat Sprint 5 as complete only when all of these are true:

### Functional

- stories are domain-specific, not generic
- stories cover the important journeys in context_pack
- personas stay within allowed canonical roles
- acceptance criteria are measurable
- story quality is strong enough for UIUX and LeadDev

### Deterministic

- identical input yields identical story output
- stable ordering
- no random drift in titles, ACs, or story counts

### Governance-safe

- no persona drift
- no invented generic actors like User or Staff when canonical roles exist
- journeys match canonical journey IDs from context_pack

### Downstream-safe

- UIUX can derive realistic screens from the stories
- LeadDev can derive APIs and data models from the stories
- Validator sees stronger story quality
- Gap agent is not forced to repair obvious BA failures

---

## 6. Sprint 5 benchmark policy

Continue using the same hospital benchmark and deterministic environment strategy already defined in the backlog and rules. The whole debugging backlog is built around reproduce-before-fix, snapshot-style checks, and deterministic runs.

### Recommended sprint target domains

- primary repair target: hospital
- regression safety: finance
- regression safety: ecommerce

This mirrors the earlier debug strategy you have been following across DDA and RAG.

---

## 7. Files to focus on in Sprint 5

### Core BA implementation

- apps/api/maf/agents/business_analyst.py
- apps/api/af/agents/business_analyst.py

### Schema and normalization support

- apps/api/maf/agents/_schema_guard.py
- apps/api/maf/agents/normalize_guard.py (mentioned in BA governance notes)

### Orchestration merge behavior

- apps/api/maf/runner.py
- apps/api/af/runner.py
- apps/api/maf/workflow.py

### Upstream dependencies to inspect, not redesign

- System_Analyze output / context_pack
- rag_hits
- role governance state from DDA_Prepare

---

## 8. Sprint 5 deliverables

Create these docs:

- docs/debug/SPRINT5_PLAN.md
- docs/debug/SPRINT5_BAD_BASELINE.md
- docs/debug/SPRINT5_SCORECARD.md
- docs/debug/SPRINT5_FIXED_RESULT.md
- docs/debug/SPRINT5_BA_SWEEP.generated.json
- docs/debug/SPRINT5_CROSS_DOMAIN_REGRESSION.md

Create a focused test package:

- apps/api/tests/sprint5/

Recommended test files:

- test_business_analyst_hospital_story_contract.py
- test_business_analyst_hospital_persona_governance.py
- test_business_analyst_hospital_journey_coverage.py
- test_business_analyst_story_quality.py
- test_business_analyst_acceptance_criteria_quality.py
- test_business_analyst_determinism.py
- test_business_analyst_finance_regression.py
- test_business_analyst_ecommerce_regression.py
- test_business_analyst_downstream_uiux_readiness.py
- test_business_analyst_downstream_leaddev_readiness.py

---

## 9. Step 1 - Create the Sprint 5 plan shell

Create docs/debug/SPRINT5_PLAN.md.

Include:

- active benchmark file
- env file used
- baseline run id
- branch / commit
- files in scope
- planned tests
- acceptance criteria
- current AF mode (native, shadow, or active) because BA behavior differs by mode. The BA guide documents those modes clearly.

---

## 10. Step 2 - Capture the current BA baseline before edits

Before changing code, capture the current behavior of Business_Analyze.

### Collect these artifacts

- GET /maf/debug/state/{run_id}/Business_Analyze
- GET /maf/debug/diff/{run_id}/Business_Analyze
- GET /maf/debug/rag/{run_id}/Business_Analyze

These debug surfaces are explicitly documented in the BA guide.

### Also collect upstream and downstream references

- GET /maf/debug/state/{run_id}/System_Analyze
- GET /maf/debug/state/{run_id}/UIUX_Design
- GET /maf/debug/state/{run_id}/LeadDev_Plan

You mainly need BA for Sprint 5, but those surrounding nodes let you see whether BA is harming or helping the next stages.

### Record in SPRINT5_BAD_BASELINE.md

Capture:

- story count
- unique personas used
- unique journeys used
- counts by persona
- counts by journey
- 10 sample story titles
- 5 sample AC sets
- obvious weaknesses:
  - generic stories
  - weak AC
  - missing journeys
  - persona drift
  - repetitive objectives
  - shallow or CRUD-like stories

---

## 11. Step 3 - Define the Sprint 5 scorecard

Create SPRINT5_SCORECARD.md.

Score at least these:

- story contract validity
- persona governance
- journey coverage
- journey balance
- persona balance
- title quality
- story sentence quality
- objective quality
- flow realism
- AC measurability
- domain specificity
- RAG grounding usefulness
- determinism
- UIUX readiness
- LeadDev readiness
- finance regression safety
- ecommerce regression safety

Use a simple 1-5 scale, just like your earlier scorecards.

---

## 12. Step 4 - Inspect current BA logic before changing it

Read the current native BA logic in apps/api/maf/agents/business_analyst.py and the AF wrapper in apps/api/af/agents/business_analyst.py.

The Business Analyst guide already tells you important current behavior:

- native BA spreads stories across journeys
- persona governance checks are applied
- story output passes through canonicalization
- AF wrapper uses schema-constrained generation
- AF instructions enforce coverage contract: exact target count, canonical journey IDs, journey distribution, persona alignment
- AF target count is computed as min(max(2 x journeys, 12), 30) and used as strict schema-generation target
- AF wrapper post-process canonicalizes journeys, applies per-journey cap, and emits coverage diagnostics before runner merge
- AF wrapper can now trigger deterministic fallback to native planner when coverage/governance contracts remain violated
- runner applies a BA normalization guard after AF output in active mode

### What to inspect closely

- how target story count is decided
- how stories are distributed across journeys
- how personas are selected
- whether titles are too generic
- whether objectives are too generic
- whether ACs are measurable or vague
- whether RAG hits influence content or only appear as weak decoration
- whether journey coverage is technically present but semantically shallow

Do not edit until you understand the exact baseline failure mode.

---

## 13. Step 5 - Define your target hospital story quality

Write a target spec inside SPRINT5_PLAN.md.

### Persona expectations

At minimum, hospital benchmark output should use canonical roles such as:

- Patient
- Doctor
- Nurse
- Receptionist
- Lab Technician
- Pharmacist
- Billing Officer
- Hospital Admin

That role governance expectation is already consistent with your DDA and BA architecture.

### Journey expectations

BA should reflect the refined context_pack.core_journeys from Sprint 4, not invent new ones. The BA guide explicitly says context_pack.core_journeys drives coverage spread.

For hospital, you want strong coverage around areas like:

- appointments / outpatient flow
- audit and compliance
- clinical recording
- lab management
- patient monitoring
- patient onboarding or admission/discharge equivalents
- prescription management
- record management
- reporting / analytics
- billing / transaction processing

### Story quality expectations

Each story should be:

- persona-specific
- journey-specific
- operationally real
- testable
- relevant to hospital workflows
- rich enough for UIUX to infer screens and for LeadDev to infer APIs

---

## 14. Step 6 - Tighten coverage logic first

This is the highest-value BA fix.

The BA guide says story spread across journeys is a critical coverage contract and that context_pack.core_journeys drives story coverage.

### What to implement

Build deterministic coverage planning before story drafting.

For example:

1. read core_journeys
2. read allowed personas
3. build a stable coverage matrix:
   - journey -> primary persona(s)
   - journey -> likely story types
4. allocate story budget per journey
5. generate stories only from that deterministic plan

### Why this matters

Without explicit coverage planning, BA often produces:

- over-repetition in easy journeys
- under-coverage of admin/compliance/billing flows
- too many stories for one persona
- shallow story diversity

### Recommended hospital planning rule

Use a stable minimum of:

- at least 1-2 stories per core journey
- at least 1 story for each major canonical persona when relevant
- then use remaining budget for depth, not randomness

---

## 15. Step 7 - Improve persona governance and persona-to-journey mapping

Do not let BA randomly mix personas into journeys that make little sense.

### What to implement

Create a deterministic mapping layer such as:

- appointment_management -> Patient, Receptionist, Doctor
- audit_and_compliance -> Hospital Admin, Doctor
- clinical_recording -> Doctor, Nurse
- lab_management -> Doctor, Lab Technician
- patient_monitoring -> Nurse
- patient_onboarding -> Receptionist, Nurse
- prescription_management -> Doctor, Pharmacist
- record_management -> Doctor, Patient, Hospital Admin
- reporting_analytics -> Hospital Admin
- transaction_processing -> Billing Officer, Patient

This should be deterministic, domain-aware, and governed by canonical roles only.

### What to avoid

- generic actor substitution
- User as fallback
- forcing every persona into every journey
- random role assignment just to improve coverage counts

The BA guide already warns about persona normalization and role governance.

---

## 16. Step 8 - Improve story titles and story sentences

Status: complete in current implementation.

This is where BA often looks obviously generic.

### Bad examples

- Manage records
- Update system
- Submit data
- View details

### Better examples

- Patient Appointment Scheduling
- Receptionist Patient Check-in
- Doctor Clinical Note Entry
- Lab Technician Lab Result Reporting
- Billing Officer Invoice Generation

Those kinds of outputs are already visible in your stronger BA runs and should become the norm.

### What to implement

Make titles deterministic and structured:

Persona Business Action Business Object

Examples:

- Patient Appointment Cancellation
- Doctor Diagnosis Recording
- Pharmacist Prescription Verification
- Hospital Admin Audit Log Review

### Story sentence rule

Prefer:

- As a <Persona>, I want to <action>, so that <business value>.

But make the action and business value specific to the domain and journey.

---

## 17. Step 9 - Improve objective generation

Status: complete in current implementation.

A common BA weakness is weak objectives.

### What to implement

Objectives should explain the business value in concrete terms.

Examples:

- Enable patients to book appointments easily through the portal.
- Provide administrators with tools to monitor system activities for security and compliance purposes.
- Ensure safe and accurate dispensing of medications by verifying prescriptions.
- Automate invoice generation for patient services, ensuring accuracy and completeness.

### Avoid

- Improve efficiency
- Help users
- Support operations

Unless qualified with real operational context.

---

## 18. Step 10 - Improve flow realism

Status: complete in current implementation.

Flows should reflect a realistic operational sequence, not filler.

### Good pattern

3-5 concise steps showing the real business interaction.

Example:

- Search for available doctors and time slots.
- Select a preferred date and time.
- Confirm the appointment and receive confirmation.

### For hospital, flows should reflect

- check-in
- review
- submit
- verify
- assign
- record
- approve
- generate
- notify

depending on the journey.

### Avoid

- vague step names
- duplicate verbs across many stories
- technical implementation steps that belong in LeadDev, not BA

---

## 19. Step 11 - Make acceptance criteria measurable

Status: complete in current implementation.

This is one of the most important Sprint 5 quality upgrades.

Your backlog explicitly wants real, measurable requirements, and BA quality must support later validation.

### AC rules

Each story should have AC that are:

- testable
- bounded
- operationally relevant
- not too many
- not vague

### Good AC examples

- System validates that the patient has an active appointment before check-in.
- Only users with the Hospital Admin role can view the full audit log history.
- Prescription is checked against allergy profile before dispensing.
- Invoice generation is blocked until all relevant services are completed.
- Critical lab results trigger an alert and audit log entry.

### Avoid

- system should work
- data should be secure
- user can use the feature easily

Those belong to quality/NFR or are too vague.

---

## 20. Step 12 - Improve RAG usage inside BA

The BA guide says BA consumes rag_hits and rag_manifest_hash, but Sprint 5 should ensure RAG actually improves story specificity.

### What to implement

Use RAG to:

- reinforce journey-specific realism
- improve AC wording
- add business-rule detail
- improve domain language

### What not to do

- blindly copy retrieved phrasing
- overfit to one noisy story
- let generic low-signal hits dominate story shape

### Practical rule

Let RAG refine, not dictate.

Use it most strongly for:

- acceptance criteria
- role constraints
- compliance nuances
- specific workflow details

---

## 21. Step 13 - Preserve native/AF parity

Your system is dual-path:

- native deterministic BA
- AF wrapper BA

The agent docs explain this clearly.

### What to do

After fixing the native BA path, inspect the AF wrapper to ensure:

- same output contract
- same persona/journey governance
- same story count bounds
- same canonical journey IDs
- same schema safety

### Important

Do not let AF become better looking but less governed.

If AF active mode is enabled, runner-level normalization must still enforce:

- canonical personas
- canonical journeys
- stable output shape

---

## 22. Step 14 - Verify runner merge and normalization logic

Inspect the Business_Analyze step in apps/api/maf/runner.py.

The BA guide says runner behavior is:

1. native BA stories generated
2. AF node executed
3. shadow compare emitted in shadow mode
4. active mode can replace stories
5. BA normalization guard applied

### What to confirm

- active AF stories are normalized before state merge
- story count remains within expected bounds
- persona drift is corrected or rejected
- journeys outside allowed canonical list are corrected or rejected
- debug traces clearly show what happened

---

## 23. Step 15 - Add Sprint 5 tests

### test_business_analyst_hospital_story_contract.py

Verify every story matches the canonical v1 shape from rules.

### test_business_analyst_hospital_persona_governance.py

Verify only canonical hospital roles appear.

### test_business_analyst_hospital_journey_coverage.py

Verify every core_journey from context_pack gets at least one story.

### test_business_analyst_story_quality.py

Check that titles, objectives, and story text are not generic placeholders.

### test_business_analyst_acceptance_criteria_quality.py

Verify ACs are non-empty, bounded, and include measurable or verifiable language.

### test_business_analyst_determinism.py

Run same benchmark twice and compare canonicalized story outputs.

### test_business_analyst_finance_regression.py

Verify finance does not inherit hospital roles/journeys/story phrasing.

### test_business_analyst_ecommerce_regression.py

Verify ecommerce does not inherit hospital story structure incorrectly.

### test_business_analyst_downstream_uiux_readiness.py

Verify stories contain enough action/object information for screen derivation.

### test_business_analyst_downstream_leaddev_readiness.py

Verify stories contain enough business action/entity detail for endpoint inference.

---

## 24. Step 16 - Run a hospital BA sweep

Before full signoff, run multiple hospital-style briefs or the frozen benchmark and collect BA summaries.

For each run, capture:

- story count
- personas used
- journeys used
- counts by journey
- counts by persona
- 10 sample titles
- 5 sample objectives
- 5 sample AC sets

Save to:

- docs/debug/SPRINT5_BA_SWEEP.generated.json

This helps you see whether the BA logic is consistently good, not just lucky on one run.

---

## 25. Step 17 - Run full end-to-end hospital benchmark

Run the whole pipeline and evaluate whether improved BA output helps downstream.

### Verify specifically

- UIUX screens become more realistic
- LeadDev APIs and models become less generic
- Validator catches fewer shallow BA issues
- Gap agent has less work to do fixing obvious story weakness

This matters because BA sits right in the middle of your downstream chain.

---

## 26. Step 18 - Run finance and ecommerce smoke checks

Do not close Sprint 5 on hospital alone.

Run:

- one finance benchmark/smoke run
- one ecommerce benchmark/smoke run

### Verify

- no hospital personas in those domains
- no hospital journeys bleeding through
- titles/objectives stay domain-appropriate
- story distribution logic generalizes cleanly

Record in:

- docs/debug/SPRINT5_CROSS_DOMAIN_REGRESSION.md

---

## 27. Step 19 - Score the sprint

Fill out SPRINT5_SCORECARD.md with before/after scores.

Minimum scoring categories:

- contract validity
- journey coverage
- persona coverage
- story specificity
- objective quality
- flow realism
- AC measurability
- determinism
- UIUX readiness
- LeadDev readiness
- finance regression safety
- ecommerce regression safety

---

## 28. Step 20 - Record final result

Update:

- docs/debug/SPRINT5_FIXED_RESULT.md

Include:

- run_id
- benchmark used
- files changed
- baseline vs after summary
- journey coverage before vs after
- persona coverage before vs after
- title/objective/AC improvement summary
- downstream UIUX and LeadDev effect
- regression results

---

## 29. Recommended commit order

### Commit 1

Sprint 5 docs and scorecard shells

### Commit 2

Baseline evidence capture and bad-baseline notes

### Commit 3

Native BA coverage planning improvements

### Commit 4

Persona-to-journey mapping refinements

### Commit 5

Title/story/objective/flow generation refinements

### Commit 6

Acceptance criteria quality improvements

### Commit 7

RAG usage refinement

### Commit 8

AF parity adjustments if needed

### Commit 9

Sprint 5 tests

### Commit 10

Hospital sweep + full benchmark rerun evidence

### Commit 11

Finance/ecommerce regression evidence

### Commit 12

Final result docs and sign-off

---

## 30. What not to do in Sprint 5

Do not:

- redesign DDA again
- redesign RAG architecture again
- redesign UIUX and LeadDev at the same time
- loosen schema constraints for convenience
- judge BA by number of stories alone
- accept generic stories just because structure passes validation

---

## 31. Final Sprint 5 summary

Sprint 5 is the story-quality sprint.
Its job is to ensure Business_Analyze turns a strong context_pack into a strong canonical StorySet with:

- good coverage
- good governance
- strong acceptance criteria
- strong downstream usability
- deterministic behavior

The most important implementation order is:

baseline -> coverage planning -> persona governance -> story/objective/flow quality -> AC quality -> RAG refinement -> tests -> full benchmark -> cross-domain regression
