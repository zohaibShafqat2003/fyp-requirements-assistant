# Sprint 4 — Complete Step-by-Step Implementation Guide
System Analyst Agent Refactor, ContextPack Quality, and Downstream Grounding

## Sprint Execution Status (Updated 2026-04-21)

- Steps 1-5: complete (baseline/evidence/scorecard)
- Steps 6-8: complete (main_goals, key_personas, core_journeys refactor + tests)
- Steps 9-12: complete (risks/assumptions refactor, semantic RAG grounding, AF/native parity + tests)
- Steps 13: complete (runner merge hardening, context-pack safety repair, debug summary coverage + tests)
- Steps 14-15: complete (unit-test expansion + trace/debug quality checks)
- Step 16: complete (hospital System_Analyze sweep artifact generated)
- Step 17: complete (benchmark-level and full-path validation runs)
- Step 18: complete (finance/ecommerce end-to-end smoke checks + regression report)
- Step 19: complete (scorecard deep-delta update finalized)
- Step 20: complete (fixed-result signoff finalized)
- Current implementation status: Sprint 4 complete

This guide is built for your current AIMARES codebase, not a greenfield rewrite. By this point, Sprint 0 baseline freeze, Sprint 1 node debug instrumentation, Sprint 2 DDA hardening, and Sprint 3 RAG quality work are already the foundation. Sprint 4 should now focus on making System_Analyze produce a strong, grounded, deterministic context_pack that materially improves Business Analyst output downstream.

## 1. Sprint 4 framing
📌 What Sprint 4 really is

Sprint 4 is:

System Analyst Agent quality refactor
ContextPack grounding and specificity hardening
Downstream enablement for BA, UIUX, LeadDev, and Validator
Deterministic, schema-safe, evidence-backed context generation

It is not:

a DDA redesign
a RAG redesign
a BA redesign
a validator threshold redesign
a composer redesign

That sprint ordering matters. Your backlog explicitly says refactors should remain upstream to downstream: DDA -> RAG -> SystemAnalyst -> BusinessAnalyst -> UIUX -> LeadDev -> Validator -> GapApply -> Composer.

## 2. Why Sprint 4 comes now
🔍 Why this sprint is the correct next move

The backlog says the immediate next move after DDA and RAG is to debug RAG and SystemAnalyst together. Sprint 3 already framed downstream SA improvement as a success criterion, including less generic context_pack and better role/journey grounding for later nodes.

Your current System Analyst is the node that converts:

brief
domain_pack
agent_kit
rag_hits

into the pipeline's foundational context_pack, which downstream nodes rely on for personas, journeys, risks, assumptions, and grounding metadata. The System Analyst guide explicitly says that without a valid context_pack, downstream quality, coverage, and architecture planning degrade.

## 3. Sprint 4 purpose
🎯 Main goal

Make System_Analyze produce a domain-correct, role-correct, journey-correct, RAG-grounded, deterministic context_pack for the Hospital benchmark first, while preserving compatibility for finance and ecommerce.

Sprint 4 must deliver:

better main_goals
correct key_personas
correct core_journeys
stronger risks
stronger assumptions
traceable RAG grounding
schema-safe output
stable repeated output
measurable downstream BA improvement

The Sprint 3 guide already uses "downstream SA improvement" as a scoring axis, and the System Analyst guide defines the exact output shape and role of the node.

## 4. What Sprint 4 covers and does not cover
✅ In scope
System_Analyze node behavior
context_pack quality
persona selection quality
journey extraction and canonicalization
goal specificity
risk and assumption quality
RAG hit propagation into context
schema validation hardening
state/debug inspection for System_Analyze
hospital benchmark validation
finance/ecommerce regression safety
❌ Out of scope
changing DDA catalogs again unless baseline proves it is required
redesigning RAG retrieval stack
redesigning BA prompt/schema
redesigning UIUX or LeadDev structures
tightening validator thresholds
redesigning Compose

This follows the same controlled-scope style used in prior sprint guides.

## 5. Sprint 4 benchmark policy
📌 Official benchmark

Keep using the existing frozen benchmark:

apps/api/tests/benchmarks/hospital_management_benchmark_edition.json

Sprint 0 already established that as the official before/after yardstick with a frozen env and golden run.

📌 Supporting regression domains

As with prior sprints, use:

Hospital as primary repair target
Finance as regression-protected
Ecommerce as regression-protected

That pattern is already established in Sprint 2 and Sprint 3.

## 6. Sprint 4 engineering ground rules
🔒 Keep these unchanged

Use the same deterministic rules already frozen in prior sprints:

deterministic behavior
low temperature
JSON-only outputs
fixed workflow order
reproduce before fix
compare against the same benchmark
snapshot-style testing for core artifacts

These are explicit project-level engineering rules and sprint-level constraints.

Also keep using the frozen benchmark environment from Sprint 0 / Sprint 1.

## 7. Current System Analyst contract you must preserve
📦 Output contract

Your System Analyst output must remain a valid ContextPackMaf with fields such as:

domain
main_goals
key_personas
core_journeys
risks
assumptions
rag_hit_ids
rag_hit_titles
rag_manifest_hash
version

The guide also states that core_journeys must be canonical snake_case values and that this contract is shared across MAF and AF paths.

⚠️ Important constraint

Do not casually redesign the schema in Sprint 4.
Sprint 3 explicitly warned against deeply redesigning SA schema during retrieval work, and your current contract is already wired into downstream nodes.

## 8. Primary files Sprint 4 should focus on
🛠️ Core implementation files

Primary System Analyst implementation files:

apps/api/maf/agents/system_analyst.py
apps/api/af/agents/system_analyst.py
apps/api/maf/agents/_schema_guard.py

Primary orchestration and integration files:

apps/api/maf/runner.py
apps/api/af/runner.py
apps/api/maf/workflow.py

Primary context input providers:

apps/api/maf/providers/rag_provider.py
apps/api/maf/providers/rag_query.py
apps/api/maf/tools/dda.py

Primary tests/debug surfaces:

apps/api/tests/benchmark/
apps/api/tests/debug/
apps/api/routers/maf.py
docs/debug/

These mappings are consistent with the System Analyst guide and the overall agents documentation.

## 9. Sprint 4 deliverables

Create or update the following:

docs/debug/SPRINT4_PLAN.md
docs/debug/SPRINT4_BAD_BASELINE.md
docs/debug/SPRINT4_SCORECARD.md
docs/debug/SPRINT4_FIXED_RESULT.md
docs/debug/SPRINT4_SYSTEM_ANALYST_SWEEP.generated.json
docs/debug/SPRINT4_CROSS_DOMAIN_REGRESSION.md

Create a dedicated test package, for example:

apps/api/tests/sprint4/

Recommended test files:

test_system_analyst_hospital_context_pack_quality.py
test_system_analyst_hospital_personas_are_canonical.py
test_system_analyst_hospital_journeys_are_canonical.py
test_system_analyst_rag_binding_present.py
test_system_analyst_determinism.py
test_system_analyst_finance_regression.py
test_system_analyst_ecommerce_regression.py
test_system_analyst_downstream_ba_improvement.py

This structure follows the prior sprint pattern of plan -> baseline -> tests -> rerun -> score -> fixed result.

## 10. Step 1 — Create the Sprint 4 plan shell

Create:

docs/debug/SPRINT4_PLAN.md

Record:

active benchmark file
env file
golden run id used for comparison
current branch / commit
whether you are using the latest Sprint 3 fixed retrieval state
System Analyst files in scope
test files planned
acceptance criteria

This mirrors the documentation discipline already used in Sprint 2 and Sprint 3.

## 11. Step 2 — Capture the current System Analyst baseline

Before editing any code, run the current hospital benchmark again using the frozen env, or use the latest valid run if it reflects the exact code under test.

Capture:

System_Analyze state snapshot
System_Analyze diff snapshot
System_Analyze RAG debug snapshot
Business_Analyze state snapshot for downstream comparison
trace events relevant to System_Analyze

Use the debug endpoints added in Sprint 1:

GET /maf/debug/state/{run_id}/System_Analyze
GET /maf/debug/diff/{run_id}/System_Analyze
GET /maf/debug/rag/{run_id}/System_Analyze
GET /maf/debug/state/{run_id}/Business_Analyze

Sprint 1 already established these node-level inspection APIs and UI tabs.

Record in SPRINT4_BAD_BASELINE.md

Document whether the current System Analyst:

produces generic main_goals
misses key hospital personas
produces weak or over-generic journeys
fails to reflect benchmark constraints
fails to surface meaningful risks
produces shallow assumptions
omits or weakly binds RAG hit references
weakens downstream BA story specificity
## 12. Step 3 — Define the Sprint 4 baseline review rubric

Create:

docs/debug/SPRINT4_SCORECARD.md

Score at least these dimensions:

domain correctness
persona correctness
journey correctness
journey canonicalization
goal specificity
risk quality
assumption quality
RAG grounding presence
RAG relevance usage
determinism
trace clarity
downstream BA improvement
finance regression safety
ecommerce regression safety

This keeps the sprint measurable, just as earlier sprint scorecards did.

## 13. Step 4 — Inspect current native System Analyst logic before editing

Read the current SystemAnalyst implementation in apps/api/maf/agents/system_analyst.py.

The current documented behavior already does the following:

starts from domain_pack primary journey hint
expands journeys from agent_kit roles using domain-specific mapping
adds cross-cutting journeys inferred from constraints
canonicalizes journeys through synonym mapping
assembles ContextPackMaf
carries forward rag_hit_ids, rag_hit_titles, and rag_manifest_hash
What to check closely
are main_goals too template-like?
are key_personas merely copied instead of prioritized?
are core_journeys too generic, too padded, or too weakly tied to hospital flows?
are risks generic placeholders?
are assumptions just technical defaults rather than contextual assumptions?
are RAG hits only attached, or actually reflected in the semantic content?

Do not change anything yet. First understand the failure mode.

## 14. Step 5 — Define the Sprint 4 target quality for hospital

Create a short target spec inside SPRINT4_PLAN.md.

For the Hospital Management benchmark, the resulting context_pack should typically reflect:

✅ Expected persona quality

Hospital-style key_personas should be drawn from canonical roles and remain domain-correct, such as:

Patient
Doctor
Nurse
Receptionist / Front Desk
Lab Technician
Pharmacist
Billing / Finance Officer
Hospital Admin

Those role expectations are consistent with Sprint 2 hospital governance targets.

✅ Expected journey quality

Hospital-style core_journeys should materially cover flows present in the benchmark and earlier sprint hospital fixtures, such as:

appointment / OPD-related flow
emergency intake
inpatient admission/discharge
diagnostics / lab
pharmacy
billing / insurance
compliance / administrative support

The benchmark and earlier sprint docs explicitly stress these areas.

✅ Expected grounding quality

The context_pack should reflect:

actual benchmark scope
hospital-specific constraints
strong traceable RAG support
domain-specific risks and assumptions
## 15. Step 6 — Improve main_goals generation

This is one of the most important parts of Sprint 4.

Current risk

The documented assembly pattern shows main_goals may currently be too close to:

truncated scope text
generic delivery statements

That is useful for schema completion, but not strong enough for downstream BA quality.

What to implement

Refactor goal building so that main_goals are generated from a stable combination of:

brief objective / scope
domain signals from domain_pack
allowed roles from agent_kit / role state
top RAG evidence themes
explicit benchmark constraints
Goal rules

Each goal should be:

action-oriented
domain-specific
non-redundant
useful for downstream story generation
stable across repeated runs
Example target quality

Prefer goals like:

enable appointment scheduling and outpatient consultation flow
support inpatient admission, bed allocation, and discharge workflow
support diagnostics ordering and lab result visibility
support medication dispensing and prescription tracking
support billing, insurance, and audit-ready transaction handling

over vague goals like:

manage hospital operations
improve workflow
support users
## 16. Step 7 — Improve persona extraction and prioritization

The System Analyst guide says key_personas is part of the core output and downstream nodes depend on it. It also notes that System Analyst reads domain_pack and agent_kit, which already carry role information.

What to implement

Ensure key_personas are built from deterministic precedence:

canonical roles resolved by DDA / role governance
requested roles from brief if canonicalized and valid
ontology fallback only if needed

That role precedence pattern is already used in DDA governance and should remain aligned.

Persona quality rules
use only canonical business roles
do not invent generic personas like "User" if better roles exist
keep sort stable
cap list reasonably
preserve domain specificity
Cross-check

Verify downstream compatibility with BA because BA consumes context_pack and cycles through roles/journeys when generating stories. If personas are weak here, BA stories become weak later.

## 17. Step 8 — Improve core_journeys generation and canonicalization

This is another critical area.

The current documentation says the native System Analyst path:

expands journeys from domain/journey inputs
adds cross-cutting journeys from constraints
canonicalizes via synonym mapping
guarantees a minimum set of journeys if needed
What to refine

Do not remove canonicalization. Improve selection quality before canonicalization.

Journey generation should combine
DDA-selected primary journey
hospital role-to-journey hints
benchmark scope phrases
top RAG hit themes
explicit constraint-derived journeys only when they are truly relevant
What to avoid

Avoid over-padding with generic fallback journeys too early.
Too much padding causes BA to generate broad/generic stories later.

Journey rules
output must be canonical snake_case
dedupe deterministically
prioritize benchmark-relevant hospital flows first
add cross-cutting technical journeys only where supported by brief/constraints
## 18. Step 9 — Improve risks generation

The current docs indicate native System Analyst already includes default risk generation. Sprint 4 should make those risks more meaningful.

What to implement

Derive risks from:

domain sensitivity
operational criticality
explicit constraints
RAG-supported workflow complexity
For hospital, likely risks include
exposure of sensitive patient or clinical information
wrong role access to prescriptions or records
downtime affecting emergency or inpatient operations
inconsistent billing / insurance processing
missing audit trace for regulated workflows
Rules
no vague filler
no duplicated risks
stable wording
short and actionable
## 19. Step 10 — Improve assumptions generation

assumptions should not just echo implementation constraints. They should explain what the pipeline is assuming about environment, actors, and operations.

What to implement

Generate assumptions from:

deployment / access model implied by brief
expected operational workflow continuity
availability of trained staff or valid records
expected integration or process dependencies
any deterministic constraints needed by downstream agents
Hospital examples
authorized staff access the system using role-based permissions
patient, billing, and clinical records are available in structured form
lab, pharmacy, and billing workflows are part of the same operational environment
audit and traceability requirements apply to sensitive actions
Rules
keep them concise
ensure they are plausible
avoid repeating risks
avoid purely technical filler unless it matters downstream
## 20. Step 11 — Preserve and strengthen RAG grounding

The System Analyst contract explicitly includes:

rag_hit_ids
rag_hit_titles
rag_manifest_hash

and the RAG subsystem is designed to preserve replay determinism and pinned-manifest continuity.

What to implement

Do not just pass through RAG metadata. Ensure RAG evidence influences:

main_goals
core_journeys
risks
assumptions
Important rule

RAG should ground context, not merely decorate it.

Verify

For the hospital benchmark, inspect whether the selected top-k evidence materially supports:

appointment scheduling
OPD triage
inpatient flow
lab flow
pharmacy flow
billing / insurance

Sprint 3 already defined those as retrieval coverage targets.

## 21. Step 12 — Keep schema and native/AF parity aligned

Your System Analyst exists in two paths:

native deterministic MAF implementation
AF wrapper with schema enforcement and retries

That dual-path architecture is explicitly documented.

What to do

After refining the native path, inspect apps/api/af/agents/system_analyst.py and make sure the AF path preserves:

same output contract
same canonical journey expectations
same RAG metadata requirements
same role vocabulary expectations
Important

Sprint 4 should not let AF become "creative" while native stays deterministic.
Keep parity rules clear and use shadow/active mode comparisons if needed.

## 22. Step 13 — Verify runner merge behavior for System_Analyze

Check the System_Analyze block in apps/api/maf/runner.py.

Ensure:

context_pack is always written correctly into state
debug payload includes enough output summary
diff capture shows meaningful changed fields
AF shadow/active behavior does not silently drop important fields
downstream Business_Analyze receives the improved context_pack

Sprint 1 already made state/diff/rag debug inspection available, so use it rather than guessing.

## 23. Step 14 — Add Sprint 4 unit tests

Create the Sprint 4 test package and add focused tests.

Recommended test set
test_system_analyst_hospital_context_pack_quality.py

Verify hospital benchmark context_pack includes:

correct domain
non-empty main_goals
non-empty key_personas
non-empty core_journeys
non-empty risks
non-empty assumptions
version == 1
test_system_analyst_hospital_personas_are_canonical.py

Verify personas are canonical hospital roles, not generic drift labels.

test_system_analyst_hospital_journeys_are_canonical.py

Verify journeys are:

snake_case
deduped
relevant to hospital benchmark
test_system_analyst_rag_binding_present.py

Verify:

rag_hit_ids present
rag_hit_titles present
rag_manifest_hash present when expected
test_system_analyst_determinism.py

Run same input multiple times and verify identical context_pack.

test_system_analyst_finance_regression.py

Verify a finance brief does not inherit hospital personas/journeys.

test_system_analyst_ecommerce_regression.py

Verify an ecommerce brief does not inherit hospital personas/journeys.

test_system_analyst_downstream_ba_improvement.py

Compare baseline vs improved run and verify BA output shows better domain specificity, role specificity, or journey coverage.

## 24. Step 15 — Add trace and debug quality checks

Add at least one test or validation script for System_Analyze trace/debug quality.

Verify that debug evidence lets you answer:

what input System_Analyze received
what RAG grounding it used
what context_pack it produced
which fields changed in state
whether output quality improved downstream

Sprint 1's entire purpose was to make these answers available. Use that investment fully.

## 25. Step 16 — Run a hospital System Analyst sweep

Before full end-to-end signoff, run a focused hospital sweep.

Use:

frozen hospital benchmark
a small set of hospital-style briefs if needed
current Sprint 3 retrieval state

For each run, capture:

personas
journeys
goals
risks
assumptions
rag hit ids/titles
downstream BA story sample quality

Save to:

docs/debug/SPRINT4_SYSTEM_ANALYST_SWEEP.generated.json
## 26. Step 17 — Run the full hospital benchmark end to end

Run the full canonical path:

NodeA -> NodeB -> DDA_Prepare -> RAG_Search -> System_Analyze -> Business_Analyze -> UIUX_Design -> LeadDev_Plan -> Validate -> Gap_Apply -> Compose

This is the same canonical flow recorded in your sprint and architecture docs.

Verify specifically
System_Analyze now produces a less generic context_pack
Business_Analyze stories become more domain-specific
role-specific flows become clearer
validator sees fewer shallow/generic issues
no schema regressions occur

Sprint 3 already defined these downstream effects as the important signs of SA improvement.

## 27. Step 18 — Run finance and ecommerce end-to-end smoke checks

As in earlier sprints, do not stop at hospital-only validation.

Run at least:

one finance smoke run
one ecommerce smoke run
Verify
no hospital persona bleed
no hospital journey bleed
context_pack.domain remains correct
context_pack remains grounded and usable
BA downstream still works normally

Record in:

docs/debug/SPRINT4_CROSS_DOMAIN_REGRESSION.md

This matches the cross-domain safety pattern used in Sprint 2 and Sprint 3.

## 28. Step 19 — Score Sprint 4

Fill SPRINT4_SCORECARD.md with before/after scoring.

Recommended sections:

hospital persona quality
hospital journey quality
hospital goal specificity
risk quality
assumption quality
RAG grounding quality
determinism
trace/debug quality
downstream BA improvement
finance regression safety
ecommerce regression safety
## 29. Step 20 — Record final result

Update:

docs/debug/SPRINT4_FIXED_RESULT.md

Record:

run_id
benchmark file
env file
System Analyst files changed
summary of main fixes
before vs after context_pack
persona improvement summary
journey improvement summary
RAG grounding improvement summary
downstream BA improvement summary
finance/ecommerce regression result
## 30. Recommended commit order
Commit 1

Sprint 4 docs and scorecard shells

Commit 2

Baseline evidence capture and bad-baseline notes

Commit 3

Native system_analyst.py goal/persona/journey refinements

Commit 4

Risk and assumption refinements

Commit 5

RAG grounding propagation refinements

Commit 6

AF parity adjustments if needed

Commit 7

Sprint 4 unit tests

Commit 8

Hospital sweep + full benchmark rerun evidence

Commit 9

Finance/ecommerce regression evidence

Commit 10

Final result docs and sign-off

## 31. Sprint 4 success criteria

Sprint 4 is complete only if all of these are true:

✅ Functional
hospital benchmark produces a strong context_pack
personas are canonical and domain-correct
journeys are canonical and benchmark-relevant
goals are materially more specific
risks and assumptions are useful, not filler
RAG metadata is preserved and meaningfully reflected
✅ Determinism
repeated runs produce the same context_pack
schema remains valid
output shape remains stable
✅ Downstream effect
BA output is measurably less generic
role/journey coverage improves
no obvious downstream regression appears
✅ Cross-domain safety
finance does not become hospital-like
ecommerce does not become hospital-like
✅ Debuggability
state/diff/rag evidence clearly shows the improvement
trace/debug views make the node explainable
## 32. What not to do in Sprint 4

Do not:

redesign DDA again unless evidence proves a blocker
reopen broad RAG architecture work
redesign BA schema in the same sprint
refactor multiple downstream agents together
silently change the ContextPackMaf contract
judge Sprint 4 only by "looks better" instead of measured evidence
## 33. Final Sprint 4 summary

Sprint 4 should be treated as:

System Analyst grounding and context quality refactor with deterministic context-pack improvement, schema safety, strong RAG-linked domain understanding, and measurable downstream BA improvement.

Recommended execution path

Reuse frozen hospital benchmark -> capture System_Analyze bad baseline -> score current context_pack -> improve goals/personas/journeys/risks/assumptions in native path -> preserve RAG grounding and schema contract -> align AF parity -> add hospital and cross-domain tests -> run hospital sweep -> run full hospital benchmark -> run finance/ecommerce smoke -> score -> record fixed result.
