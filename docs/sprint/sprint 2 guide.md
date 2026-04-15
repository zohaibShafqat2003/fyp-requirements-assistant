## Sprint 2  Complete Step-by-Step Implementation Guide

### DDA Refactor, Domain-Role Correctness, Debug Validation, and Cross-Domain Safety

This version matches the actual Sprint 2 scope from your `sprint.md`.

Sprint 2 is still **primarily about DDA**, not full RAG or BA redesign. But it must also **prove that DDA is doing its job correctly**, and that improvements for the hospital benchmark do **not break the other supported domains**. That matches the backlog exactly: Sprint 2 is about making DDA detect the pitch reliably, return correct business actors, separate domain/journey/roles/ontology cleanly, and provide deterministic traceable reasoning. 

So Sprint 2 should be treated as:

**Hospital-first DDA refactor + debug validation + regression protection for finance and ecommerce.**

Not hospital only forever, and not full end-to-end redesign of all agents. 

---

# 1. Sprint 2 Purpose

## Main Goal

Make `DDA_Prepare` correctly detect the users pitch and return the correct business actors, journeys, and rationale for the **Hospital Management System Benchmark Edition**, while also proving that DDA still behaves correctly for the other supported domains.

That means Sprint 2 must deliver:

* correct domain selection
* sensible journey selection
* correct allowed business roles
* ontology used as enrichment, not silent replacement
* confidence and rationale
* deterministic trace of why the decision was made
* no regression for finance and ecommerce domain detection behavior

This is the exact spirit of Sprint 2 from the backlog. 

---

# 2. What Sprint 2 covers and does not cover

## In scope

* DDA detection logic
* domain catalog improvements
* hospital journey coverage
* hospital role correctness
* hospital ontology cleanup
* role precedence and governance
* DDA debug validation
* hospital benchmark testing
* cross-domain regression checks for:

  * finance
  * ecommerce

## Out of scope

* major RAG redesign
* System Analyst schema redesign
* Business Analyst depth redesign
* UIUX redesign
* LeadDev redesign
* validator hardening redesign
* composer/artifact redesign

Those are later sprints in the backlog. 

---

# 3. Sprint 2 benchmark policy

## Official main benchmark

Keep using the existing frozen Sprint 0 hospital benchmark as the primary benchmark anchor.

Use:

* `apps/api/tests/benchmarks/hospital_management_benchmark_edition.json`

Sprint 0 and Sprint 1 are already complete, with the hospital benchmark, frozen env, golden run, replay/resume checks, and node-debug tooling in place.

## Sprint 2 additional fixtures

Create a dedicated Sprint 2 folder:

```text
apps/api/tests/sprint2/
apps/api/tests/sprint2/hospital_briefs/
apps/api/tests/sprint2/cross_domain_briefs/
```

You will use:

* the **hospital benchmark** for full DDA-focused validation
* short hospital briefs for targeted DDA edge cases
* short finance and ecommerce briefs for cross-domain safety/regression checks

---

# 4. Sprint 2 supported domains policy

Sprint 2 is hospital-first, but DDA must still work correctly for the other supported domains.

So define the Sprint 2 supported-domain expectation as:

* **Hospital**  primary repair target
* **Finance**  regression-protected
* **Ecommerce**  regression-protected

This is important because the backlog says Sprint 2 is about DDA correctness, not a hospital-only fork of the system. The platform still supports multiple domains overall. 

---

# 5. Expected hospital roles in Sprint 2

Use this as the target hospital role set:

* Patient
* Doctor
* Nurse
* Receptionist / Front Desk
* Lab Technician
* Pharmacist
* Billing / Finance Officer
* Hospital Admin

These are explicitly listed in the Sprint 2 backlog. 

---

# 6. Sprint 2 ground rules

Keep the frozen engineering constraints from Sprint 0 and Sprint 1:

* deterministic behavior
* temperature 0.00.2
* JSON-only outputs
* fixed workflow order
* reproduce before fix
* one change at a time
* compare against a fixed benchmark

These are explicit debug rules in the backlog. 

Use the frozen env file:

* `apps/api/.env.benchmark` 

---

# 7. Sprint 2 success criteria

Sprint 2 is complete only if all of these are true:

## Functional

* hospital benchmark is detected as hospital
* hospital benchmark gets sensible hospital journeys
* hospital benchmark gets correct hospital actor vocabulary
* hospital ontology does not silently replace brief roles
* confidence and rationale are present
* selection reason is deterministic and traceable

## Cross-domain safety

* finance-style briefs are **not** misclassified as hospital
* ecommerce-style briefs are **not** misclassified as hospital
* no broad alias or negative-keyword change causes cross-domain drift

## Debuggability

* DDA state/diff evidence exists
* trace includes rationale and evidence terms
* repeated runs produce the same DDA outcome

That is the correct Sprint 2 acceptance shape according to the backlog. 

---

# 8. Files Sprint 2 should focus on

## Primary implementation files

* `apps/api/dda/detector.py`
* `apps/api/dda/factory.py`
* `apps/api/dda/models.py`
* `apps/api/dda/catalog/domain_catalog.yaml`
* `apps/api/dda/catalog/hospital_journeys.yaml`
* `apps/api/dda/ontology/hospital-v1.yaml`
* `apps/api/maf/tools/dda.py`
* `apps/api/maf/runner.py`

## Verification/debug files

* `docs/debug/SPRINT0_GOLDEN_RUN.md`
* `docs/debug/SPRINT1_NODE_REVIEW.generated.json`
* `apps/api/tests/debug/*`

Sprint 1 already added the node debug APIs, state diffs, and review evidence needed to inspect DDA before changing logic.

---

# 9. Docs to create for Sprint 2

Create these files:

```text
docs/debug/SPRINT2_PLAN.md
docs/debug/SPRINT2_SCORECARD.md
docs/debug/SPRINT2_BAD_BASELINE.md
docs/debug/SPRINT2_FIXED_RESULT.md
docs/debug/SPRINT2_CROSS_DOMAIN_REGRESSION.md
```

## What each file should contain

### `SPRINT2_PLAN.md`

* scope
* benchmark
* files to touch
* test list
* change log

### `SPRINT2_SCORECARD.md`

Use 05 scoring for:

* domain correctness
* journey correctness
* role correctness
* rationale quality
* determinism
* trace clarity
* hospital benchmark fitness
* finance regression safety
* ecommerce regression safety

### `SPRINT2_BAD_BASELINE.md`

Pre-fix problems observed on the current hospital benchmark.

### `SPRINT2_FIXED_RESULT.md`

Post-fix results and comparison.

### `SPRINT2_CROSS_DOMAIN_REGRESSION.md`

Results for finance and ecommerce regression checks.

---

# 10. Step 1  Reconcile and confirm baseline evidence

Before implementing Sprint 2, confirm which run and docs are the active baseline.

Sprint 0 and Sprint 1 completion docs say the hospital benchmark is the active reference and that Sprint 0 and Sprint 1 are complete.

Use the hospital golden run:

* `run_id = 416219ea-385e-4f27-9963-62aa7caf2af4` 

## What to do

In `SPRINT2_PLAN.md`, record:

* active benchmark file
* env file
* golden run id
* whether you are comparing against the generated node review or creating a new one

---

# 11. Step 2  Capture the current hospital DDA baseline

Run the current hospital benchmark through `/maf/hello` again using the frozen env, or reuse the golden run if it still reflects current code.

Collect:

* `DDA_Prepare` state snapshot
* `DDA_Prepare` diff snapshot
* `System_Analyze` snapshot for compatibility
* trace events for DDA

Use debug endpoints:

* `GET /maf/debug/state/{run_id}/DDA_Prepare`
* `GET /maf/debug/diff/{run_id}/DDA_Prepare`
* `GET /maf/debug/state/{run_id}/System_Analyze`

These were added and verified in Sprint 1.

## Write into `SPRINT2_BAD_BASELINE.md`

Record whether the current system:

* gets the hospital domain right
* misses critical hospital journeys
* gives wrong actors
* falls back to generic ontology roles
* gives weak rationale

---

# 12. Step 3  Create 10 hospital-style DDA briefs

Create these under:

```text
apps/api/tests/sprint2/hospital_briefs/
```

Use at least:

* `hospital_opd.json`
* `hospital_emergency.json`
* `hospital_inpatient.json`
* `hospital_lab.json`
* `hospital_pharmacy.json`
* `hospital_billing_insurance.json`
* `hospital_discharge_followup.json`
* `hospital_ward_transfer.json`
* `hospital_compliance.json`
* `hospital_admin_erp.json`

These are directly aligned with the backlogs Sprint 2 debug tasks. 

---

# 13. Step 4  Create finance and ecommerce regression briefs

Create short non-hospital fixtures under:

```text
apps/api/tests/sprint2/cross_domain_briefs/
```

Recommended:

* `finance_loan_platform.json`
* `finance_account_management.json`
* `ecommerce_checkout.json`
* `ecommerce_order_fulfillment.json`

## Why

Sprint 2 changes hospital-domain detection rules. You must prove those changes do not cause hospital over-detection.

This is the other three domains as well part in the correct Sprint 2 sense: not equal-scope implementation, but **regression validation** for the supported domains.

---

# 14. Step 5  Verify current DDA behavior before editing code

Do **not** patch the catalog first.

Run the 10 hospital briefs and 4 cross-domain briefs through the current DDA path.

## For each brief capture

* domain id
* journey
* actor set
* confidence
* rationale
* evidence terms

## Save summary into

`SPRINT2_BAD_BASELINE.md` and `SPRINT2_CROSS_DOMAIN_REGRESSION.md`

## What you are checking

### Hospital

* correct domain?
* sensible journeys?
* correct roles?

### Finance / ecommerce

* not misclassified as hospital?
* rationale/evidence sensible?

This is the reproduce-before-fix rule from the backlog. 

---

# 15. Step 6  Refine `domain_catalog.yaml`

Only now edit:

* `apps/api/dda/catalog/domain_catalog.yaml`

## Hospital changes

Strengthen positive hospital vocabulary:

* opd
* triage
* consultation
* admission
* discharge
* ward
* icu
* diagnostic
* lab order
* pharmacy
* prescription
* insurance claim
* billing
* nursing station
* consent
* ehr
* emr

## Improve negative keyword handling

Add stronger non-hospital penalties so DDA avoids confusion with:

* school/education terms
* ecommerce terms
* finance terms

Example negatives:

* cart
* checkout
* shipment
* registrar
* semester
* transcript
* cgpa
* course registration
* investor
* loan
* statement

This is explicitly required by the Sprint 2 backlog. 

## Important

Do not make `domain_hint` primary truth.
Keep it override-only.

---

# 16. Step 7  Refine `hospital_journeys.yaml`

Edit:

* `apps/api/dda/catalog/hospital_journeys.yaml`

Ensure these groups exist and are detectable:

* opd_consultation
* emergency_intake
* inpatient_admission_discharge
* diagnostics_lab
* pharmacy_dispense
* billing_insurance
* bed_ward_transfer
* followup_referral
* approvals_compliance
* grievance_support

Keep them deterministic:

* id
* label
* verbs/synonyms
* optional role hints

This supports the Sprint 2 requirement for sensible journeys.

---

# 17. Step 8  Refine `hospital-v1.yaml`

Edit:

* `apps/api/dda/ontology/hospital-v1.yaml`

Ensure it includes:

* Patient
* Doctor
* Nurse
* Receptionist
* Lab Technician
* Pharmacist
* Billing Officer
* Hospital Admin

## Important rule

Ontology is enrichment only.
It must not silently replace brief roles.

This is consistent with your recent DDA fixes and Sprint 2 scope.

---

# 18. Step 9  Update `dda/detector.py`

Patch only where baseline testing proved weakness.

## What to refine

* hospital alias mapping
* keyword scoring
* negative penalties
* journey matching
* rationale/evidence quality
* strict validation for unknown hints

## Keep

* rules-first
* non-LLM
* deterministic

That is required by current DDA design and Sprint constraints.

---

# 19. Step 10  Update `dda/factory.py`

Patch only where baseline proved weakness.

## Check/refine

* hospital actor builder path
* deterministic agent IDs
* role precedence
* generic agent materialization for valid unknown hospital roles

## Preserve precedence

1. canonical roles from role state
2. requested roles from brief
3. ontology fallback only if necessary

That is already the intended DDA behavior. 

---

# 20. Step 11  Verify tool/runner governance after DDA

Inspect or patch only if needed:

* `apps/api/maf/tools/dda.py`
* `apps/api/maf/runner.py`

Ensure after `DDA_Prepare`:

* `state.domain_pack` correct
* `state.agent_kit` correct
* `state.rich_roles` correct
* requested/canonical roles preserved

Add or verify parity warnings between:

* expected allowed roles
* DDA-produced agent roles

This protects downstream correctness.

---

# 21. Step 12  Add Sprint 2 DDA tests

Create these tests:

* `test_dda_hospital_domain_detection.py`
* `test_dda_hospital_role_governance.py`
* `test_dda_hospital_journey_detection.py`
* `test_dda_hospital_hint_override.py`
* `test_dda_hospital_determinism.py`

Each should verify:

* correct `domain_id`
* expected journey
* expected actor presence
* rationale includes evidence
* deterministic repeated result

This is directly from Sprint 2s deliverable/acceptance pattern. 

---

# 22. Step 13  Add cross-domain regression tests

Create these tests:

* `test_dda_finance_not_misclassified_as_hospital.py`
* `test_dda_ecommerce_not_misclassified_as_hospital.py`
* `test_dda_cross_domain_negative_keyword_protection.py`

## Verify

* finance remains finance-like
* ecommerce remains ecommerce-like
* hospital catalog hardening does not swallow other domains
* rationale/evidence reflect the correct domain

This is the right way to include other domains as well in Sprint 2 without turning Sprint 2 into a full multi-domain redesign.

---

# 23. Step 14  Add trace and rationale checks

Create one test for DDA trace quality.

Verify trace contains:

* selected domain
* confidence
* rationale
* evidence terms
* whether override was applied
* requested roles
* canonical roles

This matches Sprint 2s requirement for deterministic trace of selection reason. 

---

# 24. Step 15  Run one full hospital benchmark through the pipeline

Once DDA tests pass, run the full hospital benchmark through the full workflow:

`NodeA -> NodeB -> DDA_Prepare -> RAG_Search -> System_Analyze -> Business_Analyze -> UIUX_Design -> LeadDev_Plan -> Validate -> Gap_Apply -> Compose`

Sprint 2 is not redesigning downstream nodes, but it must verify that DDA changes do not break them. 

## Verify

* `System_Analyze` receives correct `domain_pack`
* `agent_kit` is preserved
* `context_pack.key_personas` contains hospital roles
* no obvious downstream actor drift happens immediately

---

# 25. Step 16  Run cross-domain smoke benchmarks end to end

Do not stop at unit-level DDA tests.

Run at least:

* one finance smoke brief end to end
* one ecommerce smoke brief end to end

You are not judging full story quality here. You are checking that Sprint 2 hospital DDA work did not break:

* domain detection
* obvious role selection
* pipeline compatibility

Record results in:

* `SPRINT2_CROSS_DOMAIN_REGRESSION.md`

---

# 26. Step 17  Score Sprint 2

Fill in `SPRINT2_SCORECARD.md` using:

* hospital domain correctness
* hospital journey correctness
* hospital role correctness
* rationale quality
* determinism
* trace clarity
* finance regression safety
* ecommerce regression safety
* downstream compatibility

This gives Sprint 2 a measurable closeout.

---

# 27. Step 18  Record final result

Update:

* `docs/debug/SPRINT2_FIXED_RESULT.md`

Record:

* run_id
* benchmark file
* main fixes applied
* DDA output summary
* actor set
* primary journeys
* confidence/rationale summary
* hospital results
* finance/ecommerce regression result
* comparison vs bad baseline

---

# 28. Recommended commit order

## Commit 1

* Sprint 2 docs
* hospital and cross-domain brief fixtures

## Commit 2

* baseline evidence capture notes

## Commit 3

* `domain_catalog.yaml` refinements

## Commit 4

* `hospital_journeys.yaml` refinements

## Commit 5

* `hospital-v1.yaml` refinements

## Commit 6

* `dda/detector.py` fixes

## Commit 7

* `dda/factory.py` fixes

## Commit 8

* tool/runner parity checks if needed

## Commit 9

* hospital DDA tests

## Commit 10

* finance/ecommerce regression tests

## Commit 11

* full benchmark reruns
* fixed result
* sign-off docs

---

# 29. What not to do in Sprint 2

Do not:

* redesign RAG retrieval
* redesign SA schema
* redesign BA decomposition
* redesign UI
* redesign validator
* redesign composer

Those are explicitly later sprints. 

---

# 30. Final Sprint 2 implementation summary

Sprint 2 should now be described as:

**DDA refactor and domain-role correctness, with hospital-first debugging and cross-domain regression validation.**

So the correct implementation path is:

**reuse frozen hospital benchmark  capture current DDA baseline  run hospital and cross-domain DDA debug cases  refine hospital catalog/journeys/ontology only where evidence proves weakness  patch detector/factory  add hospital DDA tests  add finance/ecommerce regression tests  run full hospital benchmark  run finance/ecommerce smoke validations  sign off with evidence.**
