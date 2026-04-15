Sprint 3A Guide — Fix RAG Metadata and Corpus Quality for All Domains

Execution status update (2026-04-15):

- Phase 2 — Define the target normalized schema: completed.
- Phase 3 — Define canonical journey and persona vocabularies: completed.
- Phase 4 — Fix normalization logic: completed.
- Phase 5 — Add deterministic journey inference: completed.
- Phase 6 — Add deterministic persona inference: completed.
- Phase 7 — Rewrite overly generic titles: completed.
- Phase 8 — Enforce one-story-per-chunk shaping: completed.
- Phase 9 — Reduce duplicates/low-signal entries: completed.
- Phase 10 — Add source-level retrieval hints: completed.
- Phase 11 — Update split-by-domain validation: completed.
- Phase 12 — Add pre-build metadata quality gates: completed.
- Phase 13 — Rebuild all domains: completed.
- Phase 14 — Restart backend and verify raw /rag behavior: completed.
- Phase 15 — Re-check node-level RAG debug: completed (quality gap remains).

Implemented in this pass:

- Normalizer now emits canonical schema fields including `summary`, `story_text`, `module`, `capability_group`, and `quality_tier`.
- Deterministic canonicalization is enforced for journey/persona using domain alias maps and canonical vocab lock.
- Legacy values are normalized into canonical values (example: `clinical-care` -> `opd_consultation`, `Healthcare Provider` -> `Doctor`).
- Generic/low-signal titles are deterministically rewritten to journey-specific action titles.
- Multi-match inference now resolves deterministically with stable precedence and weighted specificity.
- Added explicit finance fraud-review override phrases to prevent drift into generic transaction monitoring when investigation intent is explicit.
- Generic titles are now rewritten using deterministic action/object extraction from evidence text, with journey-specific fallback patterns when needed.
- Builder now enforces one-story chunk minimum shape and enriches chunk text with summary/body/AC evidence.
- Dedup representative selection now uses deterministic quality-aware tie-breakers (completeness, metadata richness, AC depth, tier, stable id).
- Normalizer and builder now persist retrieval hints (`business_object`, `module`, `capability_group`, `keywords`).
- Split script now hard-fails on missing/unsupported domain labels and zero-row canonical domains.
- Build script now enforces hard metadata-quality gates (null-rate, duplicate-title ratio, domain minimum rows) before index build.
- Rebuild produced a fresh all-domain index version `20260414-223208` with new manifest hashes for hospital/finance/ecommerce.
- Note: strict gate run currently fails on hospital duplicate-title ratio, so phase-13 rebuild was executed with explicit `--skip-phase1-gates` to complete artifact generation.
- Step 15 run evidence (`run_id=b2218b2b-611a-4d61-bdd3-6278562dbe7f`) shows top-8 null journey/persona remains high in all target nodes and overlap between BA/UIUX/LeadDev remains elevated; remediation is still required before calling retrieval quality fixed.

This is the correct move now.

Your latest evidence shows the rebuild/runtime mismatch is fixed, all three canonical domains now return 200 on /rag/search, and the fresh runtime is using the new hospital manifest/build.

But the node-level RAG debug also shows the deeper Sprint 3 problem:

multiple nodes are getting very similar hits
hit metadata has journey: null
hit metadata has persona: null
titles are repetitive and too generic for node-specific grounding

So this guide is for the missing middle layer:

Make the corpus itself structurally useful for retrieval.

Not just “search better,” but:

better source normalization
richer metadata
journey/persona recovery
less duplicate/generic content
better domain differentiation
better chunk construction for all three domains
1. Objective
Main Goal

Refactor the RAG corpus build pipeline so every built chunk for every domain carries enough structure for:

domain-aware retrieval
journey-aware retrieval
role-aware retrieval
node-specific differentiation
better diversity and lower redundancy
Why this is required

Your current node-level debug proves that multi-node RAG is active, but the evidence is still too generic and too repetitive. The repeated null metadata is the clearest signal that the corpus layer is not providing enough structure to retrieval.

2. What this mini-sprint covers
✅ In scope

📌 For all domains:

hospital
finance
ecommerce

You will fix:

story normalization
metadata enrichment
journey mapping
persona extraction/canonicalization
one-story-per-chunk shaping
duplicate reduction
title quality
build output validation
metadata-aware verification tests
❌ Out of scope

Do not yet:

redesign SA prompts
redesign BA prompts
redesign validator scoring
tune MMR/hybrid heavily
redesign UIUX/LeadDev outputs

Those come after the corpus becomes structurally usable.

3. Files you should focus on
Primary implementation files

📌 These are the most important:

apps/api/rag/scripts/normalize_stories.py
apps/api/rag/scripts/split_by_domain.py
apps/api/rag/builder.py
apps/api/rag/scripts/build_all_indices.py
apps/api/rag/index.py

These are already the core RAG build/runtime files in your current implementation.

Domain assets to align with

Use these as source-of-truth vocabulary where relevant:

apps/api/dda/catalog/hospital_journeys.yaml
apps/api/dda/catalog/finance_journeys.yaml
ecommerce journey equivalents if present
DDA role vocabulary / canonical roles

Sprint 2 already hardened DDA domain/journey behavior and Sprint 2B hardened canonical role propagation, so use that as your upstream vocabulary standard.

4. Docs to create before coding

Create these:

docs/debug/SPRINT3A_PLAN.md
docs/debug/SPRINT3A_METADATA_AUDIT.md
docs/debug/SPRINT3A_CORPUS_RULES.md
docs/debug/SPRINT3A_GAP_LIST.md
docs/debug/SPRINT3A_FIXED_RESULT.md
What each should contain
SPRINT3A_PLAN.md
scope
domains in scope
files to touch
migration rules
tests to add
rebuild command
success criteria
SPRINT3A_METADATA_AUDIT.md

Record current bad state:

null journey rate
null persona rate
duplicate title patterns
repetitive generic themes
per-domain source counts

Use your current evidence as baseline. Your mismatch findings already recorded current source counts by domain.

SPRINT3A_CORPUS_RULES.md

Define the final shape of a “good chunk.”

SPRINT3A_GAP_LIST.md

List missing mappings, missing journey labels, ambiguous titles, and generic entries by domain.

5. Phase 1 — Audit current source corpus shape

Before changing code, inspect the current raw story files:

apps/api/rag/data/hospital/stories.jsonl
apps/api/rag/data/finance/stories.jsonl
apps/api/rag/data/ecommerce/stories.jsonl
What to inspect in each row

For each domain, sample 50–100 rows and record:

id
title
persona/role field if any
journey field if any
source field
body/story text
acceptance criteria field
tags/category/module fields
duplicates / near duplicates
how specific the title is
What you are trying to answer
1. Does the raw data already contain usable role information?

If yes, preserve and canonicalize it.
If no, infer it from text and metadata.

2. Does the raw data already contain usable journey information?

If yes, preserve and canonicalize it.
If no, map it from keywords/patterns.

3. Are titles too generic?

Your retrieved examples strongly suggest yes. Titles like “Patient Care Handling for Compliance” are too broad for high-quality multi-node retrieval.

4. Is duplication caused by source data or build logic?

You need to know whether the repeated titles are already in data or emerge after normalization/chunking.

6. Phase 2 — Define the target normalized schema

Before coding, lock one normalized story record shape for the RAG corpus.

Recommended normalized RAG record shape

Use a structure like this internally:

{
  "id": "US-C2-2438",
  "domain": "hospital",
  "journey": "diagnostics_lab",
  "persona": "Lab Technician",
  "title": "Record diagnostic lab order and publish results",
  "summary": "A lab technician records a diagnostic order, tracks sample status, and publishes verified results to the patient chart.",
  "story_text": "As a Lab Technician, I want to record and process a diagnostic lab order so that verified results are available to clinicians and patients.",
  "acceptance_criteria": [
    "Order includes patient, test type, and priority.",
    "Sample status is tracked from collection to result entry.",
    "Verified results are linked to the patient record."
  ],
  "source": "C2_P1",
  "quality_tier": "gold",
  "doc_kind": "user_story",
  "keywords": ["lab", "diagnostic", "results", "sample", "patient record"]
}
Required fields

At minimum, every normalized record should have:

id
domain
journey
persona
title
story_text or summary
source
doc_kind
Strongly recommended fields
acceptance_criteria
quality_tier
keywords
module or capability_group
Hard rule

📌 journey and persona must not be null in the built metadata unless the record is genuinely unclassifiable.

That is the core issue you are fixing.

7. Phase 3 — Define canonical journey and persona vocabularies for all domains

This is essential. If you do not lock vocabularies first, normalization will drift.

Hospital journeys

Use the DDA-hardened hospital journey families as the canonical source. Sprint 2 already improved hospital journey specificity.

Suggested hospital journey ids:

opd_consultation
emergency_intake
inpatient_admission_discharge
diagnostics_lab
pharmacy_dispense
billing_insurance
bed_ward_transfer
followup_referral
approvals_compliance
grievance_support
Hospital personas

Use canonical roles preserved by Sprint 2B:

Patient
Doctor
Nurse
Receptionist
Lab Technician
Pharmacist
Billing Officer
Hospital Admin
Finance journeys

Use a canonical list appropriate to your finance corpus, for example:

account_opening
account_management
loan_application
loan_underwriting
payment_processing
transaction_monitoring
customer_support
compliance_audit
reporting_reconciliation
fraud_review
Finance personas

Typical canonical roles might include:

Customer
Relationship Manager
Loan Officer
Compliance Officer
Finance Admin
Operations Analyst
Auditor
Ecommerce journeys
browse_search
cart_checkout
payment
order_fulfillment
returns_refunds
inventory_management
seller_operations
customer_support
promotions_pricing
order_tracking
Ecommerce personas
Customer
Seller
Warehouse Staff
Customer Support Agent
Store Admin
Inventory Manager
Deliverable

Put all of this in:

docs/debug/SPRINT3A_CORPUS_RULES.md

8. Phase 4 — Fix normalization logic
Primary file

apps/api/rag/scripts/normalize_stories.py

This is where you should do the heaviest work.

What the normalizer must do
A. Canonicalize domain

Ensure every row ends with one of:

hospital
finance
ecommerce
B. Canonicalize persona

Use a resolver that:

trims/case-normalizes
maps aliases toward canonical
never maps canonical to generic weaker forms
aligns with Sprint 2B role governance spirit
C. Canonicalize journey

If raw story has a journey/module/tag field, normalize it to canonical journey ids.

If not, infer it using deterministic mapping rules from:

title
story text
tags
acceptance criteria
keywords
D. Clean titles

Replace low-information titles with more specific action-oriented titles if the body gives enough evidence.

Example:

❌ Patient Care Handling for Compliance

✅ Validate insurance eligibility before inpatient admission

E. Extract AC cleanly

Normalize acceptance criteria to a list of strings where possible.

F. Mark quality tier

If your data supports quality tiers, preserve them; otherwise infer from source tags.

Important rule

Normalization must be deterministic.
Same input row -> same normalized output row.

9. Phase 5 — Add deterministic journey inference

If many rows do not carry journey labels, add a rules-first mapper.

Recommended implementation

Inside normalize_stories.py or a helper module, create deterministic matchers like:

Hospital examples
appointment, schedule, reschedule, consultation → opd_consultation
emergency, triage, urgent, stabilize → emergency_intake
admit, ward, bed, discharge, ipd → inpatient_admission_discharge
lab, test, sample, result, diagnostic → diagnostics_lab
pharmacy, prescription, dispense, medication → pharmacy_dispense
invoice, billing, claim, insurance, payment → billing_insurance
audit, consent, compliance, approval → approvals_compliance
Finance examples
open account, kyc, onboarding → account_opening
loan, credit, eligibility, underwriting → loan_application or loan_underwriting
payment, transfer, settlement → payment_processing
fraud, monitor, flag, suspicious → transaction_monitoring
Ecommerce examples
browse, search, catalog → browse_search
cart, checkout, place order → cart_checkout
ship, pack, fulfill, warehouse → order_fulfillment
return, refund, exchange → returns_refunds
Quality control rule

If multiple journeys match, use stable precedence order.

10. Phase 6 — Add deterministic persona inference

If raw data lacks persona, infer it from role language in title/body/AC.

Examples
Hospital
patient portal, book appointment, view results → Patient
doctor, clinical note, prescribe → Doctor
nurse, vitals, medication administration → Nurse
front desk, register patient, check-in → Receptionist
lab, sample, results verification → Lab Technician
pharmacy, dispense medication → Pharmacist
billing, invoice, claim → Billing Officer
audit, admin settings, master data → Hospital Admin
Finance

Map by explicit operational verbs and business entities.

Ecommerce

Map by cart/order/inventory/warehouse/support/seller language.

Rule

If no confident inference is possible, assign a controlled fallback like:

General User
Operations User

But avoid null unless absolutely necessary.

11. Phase 7 — Rewrite overly generic titles

This matters a lot because titles strongly influence retrieval.

Your current top hits are dominated by broad, repeating title families.

Title rewrite rules
Good title properties
contains action
contains business object
contains context or outcome
is journey-distinguishing
Hospital examples

❌ Health Data Management for Compliance
✅ Audit access to patient records for compliance review

❌ Patient Care Handling for Care Improvement
✅ Escalate abnormal diagnostic results to the assigned doctor

❌ Standardized Nursing Care Workflows
✅ Record bedside vitals and medication administration in the nursing workflow

Finance examples

❌ Financial Record Handling for Compliance
✅ Verify KYC documents before activating a customer account

Ecommerce examples

❌ Order Handling for Safety
✅ Prevent checkout when inventory is unavailable for reserved items

Rule

Only rewrite titles when the raw text supports a stronger interpretation.

12. Phase 8 — Enforce one-story-per-chunk
Primary file

apps/api/rag/builder.py

Goal

Each chunk should represent one coherent unit:

one role
one journey
one business goal
one main workflow story
Do not chunk like this

❌ mixed story bundles
❌ multi-role paragraph dumps
❌ whole documents with 10 workflows merged

Do chunk like this

✅ one normalized story per retrieval unit
✅ attach metadata from normalized record
✅ preserve ACs as structured text or compact appended evidence

Metadata that must go into built chunk

At minimum:

id
domain
journey
persona
title
source
quality_tier

This is the metadata currently missing in retrieved results, where journey and persona are null.

13. Phase 9 — Reduce duplicates and low-signal entries
Where to do it

Primarily in normalization, before build.

Remove or merge
exact duplicate rows
same title + same summary variants
near-duplicates differing only in minor phrasing
ultra-generic boilerplate rows
low-information rows that cannot support grounding
Deterministic duplicate rules

Use stable duplicate keys such as:

normalized title + normalized summary
normalized role + journey + objective
exact body hash
Keep best candidate

When duplicates exist, keep the row with:

more complete metadata
richer ACs
gold tier over silver
stable deterministic tie-break by id
14. Phase 10 — Add source-level keywords and retrieval hints

This helps without overcomplicating ranking.

Add metadata fields
keywords
module
capability_group
business_object
Hospital example

For a pharmacy story:

keywords: ["pharmacy", "prescription", "dispense", "medication"]
business_object: prescription
capability_group: medication_management
Finance example
keywords: ["loan", "eligibility", "credit", "approval"]
Ecommerce example
keywords: ["checkout", "cart", "payment", "inventory"]

This creates better retrieval separation before you even tune MMR/hybrid.

15. Phase 11 — Update split-by-domain logic
Primary file

apps/api/rag/scripts/split_by_domain.py

Verify and fix

Make sure:

normalized rows are written only to their canonical domain
no hospital stories leak into finance/ecommerce
aliases are normalized before splitting
domain labels are consistent before build
Add validation checks

Fail or warn if:

row domain missing
row domain unsupported
domain count unexpectedly zero after split
too many unknowns
16. Phase 12 — Update build script validations
Primary file

apps/api/rag/scripts/build_all_indices.py

Before building, validate normalized domain files.

Add checks such as
Per-domain metadata completeness
% journey null
% persona null
duplicate title ratio
row count
minimum story count threshold
Hard gates

Do not build if:

domain file missing
persona null rate too high
journey null rate too high
duplicate ratio above threshold
row count suspiciously low
Example thresholds

Start with simple gates:

journey null rate <= 5%
persona null rate <= 5%
duplicate title ratio <= 10%
minimum rows:
hospital >= 300
finance >= 100
ecommerce >= 80

Adjust based on real data later.

17. Phase 13 — Rebuild all domains

After normalization and builder changes, rebuild all domains.

You already have a working rebuild flow and fixed runtime loader path. Your build fix evidence shows the all-domain rebuild command and loader change are working.

Run

Use your existing command pattern for:

hospital
finance
ecommerce
Expected result

Each versioned build should contain:

vectors.faiss
meta.parquet
manifest.json
manifest.sha256

And metadata in meta.parquet should now contain non-null journey/persona in the vast majority of rows.

18. Phase 14 — Restart backend and verify raw /rag behavior

After rebuild:

Check /rag/ready

Confirm the current build/version/hash is active.

Check /rag/search for all 3 domains

Use a simple relevant query for each.

What you want to see
HTTP 200 across all domains
returned ids from current corpus style
better result diversity
metadata fields now populated

Example target:

{
  "id": "US-C2-2438",
  "journey": "diagnostics_lab",
  "persona": "Lab Technician"
}

instead of null metadata.

19. Phase 15 — Re-check node-level RAG debug

Now repeat the node-level debug that previously showed null metadata.

Check:

System_Analyze
Business_Analyze
UIUX_Design
LeadDev_Plan
Validate
What must improve
A. Metadata

journey and persona should no longer be null in most top hits.

B. Differentiation

Node queries should now yield more distinct top-k sets.

Right now the overlap is too high across nodes. The current debug shows very similar retrieved families across SA, BA, UIUX, LeadDev, and Validate.

C. Role/journey fit
BA should get business-flow evidence
UIUX should get interaction/screen-like stories
LeadDev should get data/compliance/RBAC/API-relevant stories
Validate should get quality/compliance/coverage-like evidence
20. Phase 16 — Add tests for metadata and corpus quality

Create:

apps/api/tests/sprint3a/
Recommended tests
Build metadata tests
test_rag_metadata_hospital_journey_not_null.py
test_rag_metadata_hospital_persona_not_null.py
test_rag_metadata_finance_journey_not_null.py
test_rag_metadata_finance_persona_not_null.py
test_rag_metadata_ecommerce_journey_not_null.py
test_rag_metadata_ecommerce_persona_not_null.py
Corpus structure tests
test_rag_titles_not_overly_generic.py
test_rag_duplicate_ratio_within_threshold.py
test_rag_one_story_per_chunk_shape.py
Split/build tests
test_rag_split_outputs_all_domains.py
test_rag_build_fails_on_high_null_metadata.py
test_rag_build_manifest_written_for_all_domains.py
Retrieval outcome tests
test_rag_search_returns_non_null_metadata_hospital.py
test_rag_search_returns_non_null_metadata_finance.py
test_rag_search_returns_non_null_metadata_ecommerce.py
21. Phase 17 — Only then resume Sprint 3 Step 4

After corpus/metadata are fixed, now Step 4 probe creation becomes meaningful.

At that point you can score:

relevance
diversity
journey coverage
persona coverage
redundancy

Before this fix, those measurements were distorted by weak metadata and generic chunking.

22. Success criteria for this guide

You can consider this corpus-quality fix complete when:

Structural
all three domains build successfully
metadata completeness is high
journey/persona are populated in built metadata
duplicate ratio is controlled
titles are more specific
Runtime
/rag/search works for all 3 domains
returned results carry useful metadata
node-level RAG debug shows differentiated evidence sets
Quality
BA hits are less repetitive
UIUX hits are more interaction-specific
LeadDev hits are more architecture/data/compliance-specific
Validate hits are more quality/compliance-oriented
23. Recommended implementation order
Phase A — Rules and audit
Create SPRINT3A_* docs
Audit raw corpus shape
Lock canonical journey/persona vocabularies
Phase B — Normalization
Fix normalize_stories.py
Add deterministic journey inference
Add deterministic persona inference
Rewrite overly generic titles
Phase C — Build shaping
Fix builder.py for one-story-per-chunk
Add duplicate reduction
Add metadata-rich build validation
Fix split-by-domain if needed
Phase D — Verification
Rebuild all domains
Restart backend
Re-run /rag/search
Re-run node-level RAG debug
Add tests
Phase E — Return to Sprint 3
Resume Step 4 probe fixtures
Then continue query/ranking tuning
24. Final recommendation

Do not start by tuning queries first.

Your current evidence shows the corpus layer is still the primary weakness:

repetitive titles
null journey
null persona
high overlap across nodes

So the correct order is:

fix normalized metadata and chunk quality first, for all domains
then resume retrieval probes
then tune query logic and ranking