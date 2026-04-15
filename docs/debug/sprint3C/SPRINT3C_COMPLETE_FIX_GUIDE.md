# Sprint 3C Guide — Fix Over-Normalization, Journey Collapse, and Dominant Story Families

You’ve now cleared the earlier blockers.

## ✅ Already fixed

* RAG build/runtime mismatch is fixed.
* MAF debug path now preserves metadata like `journey`, `persona`, `tags`, `snippet`, and `story_detail`. 
* Core `/rag/search` and build metadata are healthy.

## ❗ Current problem

Your newest run shows a different failure:

* many top hits collapse into `journey = opd_consultation`
* many distinct source stories get rewritten into the same title family like `Schedule outpatient consultation`
* retrieval is still dominated by a narrow repeated cluster
* many returned rows are still `silver` and semantically repetitive 

That means the next sprint is:

# **Sprint 3C = de-collapse normalization and duplicate-family control**

---

# 1. Sprint 3C objective

## 🎯 Goal

Make normalized stories preserve their original intent while still being retrieval-friendly.

By the end of Sprint 3C:

* titles stay specific and do not collapse into one template
* journeys are mapped more accurately, not defaulted too aggressively to `opd_consultation`
* repeated semantic families are capped
* hospital retrieval becomes more diverse across nodes
* Business/UIUX/LeadDev/Validate stop pulling mostly the same consultation variants

---

# 2. What Sprint 3C covers

## ✅ In scope

📌 Fix:

* title rewrite guardrails
* journey inference precision
* duplicate-family cap
* quality-tier and ranking-pressure control for repetitive silver rows
* preserve original title/source meaning
* verify hospital first, then apply same logic to finance/ecommerce

## ❌ Out of scope

📌 Do not focus on:

* prompt redesign
* MMR/hybrid tuning first
* agent schema redesign
* UI changes
* unrelated validator rules

---

# 3. Files to work on

## 🔧 Primary files

* `apps/api/rag/scripts/normalize_stories.py` 
* `apps/api/rag/scripts/dedupe_exact.py` 
* `apps/api/rag/scripts/dedupe_near.py` 
* `apps/api/rag/scripts/split_by_domain.py` 
* `apps/api/rag/builder.py` 
* optionally `apps/api/rag/index.py` later, only if ranking still needs family suppression 

## 📝 Docs to create/update

* `docs/debug/SPRINT3C_PLAN.md`
* `docs/debug/SPRINT3C_BAD_BASELINE.md`
* `docs/debug/SPRINT3C_TITLE_COLLAPSE_AUDIT.md`
* `docs/debug/SPRINT3C_JOURNEY_COLLAPSE_AUDIT.md`
* `docs/debug/SPRINT3C_DUPLICATE_FAMILY_REPORT.md`
* `docs/debug/SPRINT3C_FIXED_RESULT.md`

---

# 4. Baseline you should record first

## 📊 Use current failure evidence

Your latest run proves the collapse problem:

* `US-C2-2564`, `US-C2-2932`, `US-C2-2964`, `US-C2-3150`, `US-C2-2544`, `US-C2-2516`, `US-C2-2847`, `US-C2-2586` all cluster heavily around `Schedule outpatient consultation` and `opd_consultation`. 

Also compare that against your actual source row example:

* source title: `Medical Record Viewing to Reduce Errors`
* normalized/runtime cluster title: `Schedule outpatient consultation`

That mismatch should be explicitly documented in `SPRINT3C_BAD_BASELINE.md`.

---

# 5. Phase A — Audit where over-collapse is happening

## Step A1 — Sample 30 hospital rows that now normalize to `opd_consultation`

From normalized output, extract 30 rows where:

* `domain = hospital`
* `journey = opd_consultation`

Group them by title.

## Step A2 — For each repeated family, compare raw vs normalized

For at least 10 examples, record:

* raw title
* normalized title
* raw journey
* normalized journey
* raw body/story
* normalized story

## Step A3 — Identify collapse patterns

You are looking for patterns like:

* record access stories turned into scheduling stories
* safety/compliance/general care stories all mapped into OPD
* RBAC/records stories dragged into consultation journey
* different personas mapped to same operational cluster

Put these in `SPRINT3C_TITLE_COLLAPSE_AUDIT.md` and `SPRINT3C_JOURNEY_COLLAPSE_AUDIT.md`.

---

# 6. Phase B — Fix title rewrite logic

This is one of the main sources of distortion.

## Current risk

Your title rewrite in `normalize_stories.py` is too willing to replace the source title with a journey-based template. 

## ✅ New rule

Only rewrite a title if **all** of these are true:

📌 The original title is clearly generic
📌 The body/process/AC strongly support a more specific rewrite
📌 The rewrite preserves the original business meaning

## ❌ Do not rewrite titles like

* `Medical Record Viewing to Reduce Errors`
* `Role-Based Access Control (RBAC) for Records`
* `Critical-Value Lab Reporting`

These are already specific enough.

## ✅ Rewrite only titles like

* `Patient Care Handling for Safety`
* `Medical Information Processing for Compliance`
* `System Updates for Compliance`

## Code change

In `normalize_stories.py`, tighten `_is_generic_title()` and `_rewrite_title()`:

### Make `_is_generic_title()` stricter

A title should be considered generic only if it is both:

* template-like
* low-specificity

Add checks like:

* contains broad nouns only (`handling`, `management`, `processing`, `workflow`)
* lacks concrete business object
* lacks specific action
* lacks a domain-specific entity

### Add rewrite guardrail

Before rewriting, compare original title against business-object evidence from:

* body
* process_flow
* acceptance_criteria
* tags
* business_object

If original title already names a concrete object like:

* record
* lab result
* invoice
* insurance claim
* prescription
* appointment
  then preserve it.

## Best practice

Preserve both fields:

* `original_title`
* `title`

So even if you rewrite, you do not lose source meaning.

Add `original_title` to normalized rows.

---

# 7. Phase C — Fix journey inference precision

This is the second major problem.

## Current risk

Your `_infer_journey()` fallback and rules are pushing too much into `opd_consultation`. 

## ✅ New journey strategy

Use a higher-precision priority order.

### Hospital journey precedence

Order hospital rules from most specific to least specific:

1. `approvals_compliance`
2. `diagnostics_lab`
3. `pharmacy_dispense`
4. `billing_insurance`
5. `bed_ward_transfer`
6. `followup_referral`
7. `emergency_intake`
8. `inpatient_admission_discharge`
9. `grievance_support`
10. `opd_consultation`

Why: OPD is currently over-catching too many stories.

## Add strong keyword guards

Examples:

### Route to `approvals_compliance` if text contains:

* RBAC
* access control
* audit
* consent
* compliance
* authorization
* privacy
* record access
* access log

### Route to `diagnostics_lab` if text contains:

* result
* lab
* specimen
* sample
* critical value
* report
* diagnostic

### Route to `billing_insurance` if text contains:

* billing
* claim
* payment
* invoice
* insurance
* settlement
* preauth

### Route to `opd_consultation` only if text strongly contains:

* appointment
* outpatient
* opd
* consultation
* walk-in
* reschedule

## Very important rule

Do **not** let generic words like `patient`, `care`, or `record` force OPD.

Those should be low-confidence signals.

## Fallback

Only use `opd_consultation` as hospital fallback when nothing else specific matches and the text explicitly looks outpatient/consultation-related.

Otherwise use a neutral fallback like:

* `approvals_compliance` for records/audit/access-heavy items
* or a new controlled fallback such as `general_clinical_operations` if your design allows it

If you do not want a new journey, then keep a deterministic fallback but choose it based on strongest secondary evidence, not always OPD.

---

# 8. Phase D — Fix duplicate-family collapse

Your duplicate policy is good on paper, but current code does not fully enforce family caps.

## Current exact dedupe

`dedupe_exact.py` groups by:

* domain
* journey
* content_signature 

That is fine for exact duplicates.

## Current near dedupe

`dedupe_near.py` groups by:

* domain
* journey 

That is too broad and still does not cap dominant title families.

## ✅ What to add

Implement a **family cap** after near dedupe.

### Family key

Use a deterministic family key like:

* domain
* journey
* normalized_business_object
* normalized_title_stem

For example, all variants of:

* schedule outpatient consultation
* schedule appointment for opd consultation
* book opd appointment
  should land in one family.

### Cap rule

Keep max 2 or 3 rows per family, unless they are clearly distinct subflows.

## Distinct subflow examples

Keep separately only if evidence shows:

* new appointment
* reschedule
* cancel
* walk-in
* assign doctor
* collect payment
* confirm booking
* record visit

If not, collapse them.

---

# 9. Phase E — Rework title family scoring in dedupe

## In `dedupe_near.py`

After you compute similarity, also compute title-family dominance.

If a family exceeds threshold:

* keep only strongest representatives
* quarantine the rest to a new file like:

  * `duplicates.family_cap.jsonl`

## Representative selection

Keep rows with:

1. richer ACs
2. richer process_flow
3. more specific title
4. gold over silver
5. higher completeness
6. stable lexical id tie-break

This matches your policy and current scoring direction.

---

# 10. Phase F — Improve quality tier handling

In your current output, many dominant repeated stories are still silver. 

## ✅ What to do

Add a penalty for repeated title families in `split_by_domain.py` or before build.

### Rule

If a row belongs to a high-frequency family:

* demote to silver if not already
* optionally add `ranking_penalty`
* or exclude weaker family members from final corpus

## Better than current

Your current `_tier()` uses title frequency thresholds by domain. That is a start, but it is still title-only. 

Upgrade it to use:

* family frequency
* semantic duplicate group count
* whether title was rewritten
* whether journey was inferred via fallback
* whether persona was alias-mapped

Rows heavily transformed and still repetitive should not dominate ranking.

---

# 11. Phase G — Preserve richer source representation in chunk text

Your improved chunk representation helped, but now you need to preserve source specificity too.

## In `builder.py`

Make sure chunk text starts with:

* original title
* normalized title
* persona
* journey
* business objective
* process flow
* ACs
* tags
* keywords

## Example format

```text
ORIGINAL TITLE:
Medical Record Viewing to Reduce Errors

NORMALIZED TITLE:
View patient records with logged access controls

ROLE:
Nurse

JOURNEY:
approvals_compliance

OBJECTIVE:
Reduce errors through accurate record access.

STORY:
As a nurse, I want to view medical records accurately so that clinical errors are reduced.

PROCESS FLOW:
1) Nurse requests records. 2) System authorizes access. 3) Records are displayed.

ACCEPTANCE CRITERIA:
Records are accurate. | Access is logged. | Unauthorized access is blocked.

TAGS:
records | errors | nurse
```

That reduces the chance that normalization erases source meaning.

---

# 12. Phase H — Rebuild and verify

After code changes:

## Step H1

Run normalization again.

## Step H2

Run exact dedupe.

## Step H3

Run near dedupe.

## Step H4

Run family-cap pass.

## Step H5

Split by domain.

## Step H6

Rebuild indexes.

## Step H7

Restart backend.

---

# 13. Phase I — Verification checklist

Run a fresh hospital benchmark and inspect:

* `System_Analyze`
* `Business_Analyze`
* `UIUX_Design`
* `LeadDev_Plan`
* `Validate`

## What must improve

### Metadata

Still non-null:

* `journey`
* `persona`

### Diversity

You should no longer see:

* 7–9 variants of `Schedule outpatient consultation` in one top-10

### Journey spread

Hospital hits should now include more than OPD when appropriate:

* approvals_compliance
* diagnostics_lab
* billing_insurance
* pharmacy_dispense
* emergency_intake

### Node differentiation

* System: broader requirements and coverage
* Business: richer user-story-like flows
* UIUX: appointment/records/forms/interaction flows
* LeadDev: RBAC, audit, access, entities, services
* Validate: compliance, evidence, traceability, gaps

---

# 14. Tests to add

Create:

```text
apps/api/tests/sprint3c/
```

## Add these tests

### Title rewrite tests

* `test_generic_titles_are_rewritten_only_when_safe.py`
* `test_specific_titles_are_preserved.py`

### Journey mapping tests

* `test_record_access_maps_to_approvals_compliance.py`
* `test_lab_result_maps_to_diagnostics_lab.py`
* `test_billing_claim_maps_to_billing_insurance.py`
* `test_consultation_only_rows_map_to_opd_consultation.py`

### Duplicate family tests

* `test_dominant_schedule_outpatient_family_is_capped.py`
* `test_distinct_subflows_survive_family_cap.py`

### Runtime outcome tests

* `test_hospital_node_rag_not_dominated_by_single_title_family.py`
* `test_hospital_node_rag_shows_multiple_journey_families.py`

---

# 15. Acceptance criteria

Sprint 3C is complete only if:

## ✅ Retrieval quality

* no single title family dominates top hits across all nodes
* OPD no longer swallows unrelated stories
* distinct source stories remain distinct after normalization

## ✅ Metadata quality

* journey/persona remain visible in MAF debug
* original and normalized titles are both traceable where rewritten

## ✅ Corpus quality

* dominant family collapse implemented
* repeated silver variants no longer flood hospital retrieval
* source specificity preserved better

---

# 16. Recommended implementation order

## Phase 1

📌 Add `original_title` preservation in normalization

## Phase 2

📌 Tighten `_is_generic_title()` and `_rewrite_title()`

## Phase 3

📌 Reorder and tighten `_infer_journey()` rules

## Phase 4

📌 Add family-cap dedupe after near dedupe

## Phase 5

📌 Improve tiering penalties for repeated families

## Phase 6

📌 Rebuild and rerun hospital benchmark

## Phase 7

📌 Only after hospital improves, apply same logic to finance/ecommerce as needed

---

# 17. Final recommendation

Right now, the system is no longer failing because of plumbing.

It is failing because your **normalization is too aggressive** and your **duplicate-family suppression is still too weak**.

So the next fix is not “more data” and not “more query tuning.”

It is:

## **preserve source specificity + cap dominant normalized families**
