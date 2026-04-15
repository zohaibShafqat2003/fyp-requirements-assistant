Sprint 3B Complete Fix Guide — Metadata Propagation + Duplicate Collapse

This is the right next sprint.

Your latest runtime evidence proves two things at once:

📌 Query enrichment is working — node queries now include workflows and roles.
📌 Retrieval is still weak — returned hits still have journey: null, persona: null, and heavy repetition such as many variants of “Schedule outpatient consultation” across multiple nodes.

Your Sprint 3A docs also show the broader corpus problem:

Phase 1 already found journey collapse and duplicate-title pressure, especially in hospital and finance.
Glossary-first implementation is already done in code for all three domains and wired into normalization, query building, and chunk building.
Yet runtime still returns null metadata, which means the next problem is now metadata propagation and corpus redundancy, not glossary existence or query enrichment.

So Sprint 3B should be treated as:

RAG metadata propagation verification + duplicate collapse sprint
1. Sprint 3B objective
Main goal

Fix the RAG pipeline so that:

normalized journey and persona survive into built metadata
runtime /rag/search and /maf/debug/rag/... return non-null metadata
repeated near-identical stories are collapsed or rewritten before build
node-level retrieval becomes more diverse and more purpose-specific
2. What Sprint 3B covers
In scope

📌 Fix:

raw row → normalized row propagation
normalized row → meta.parquet propagation
meta.parquet → runtime search output mapping
duplicate clustering policy
title/template collapse
targeted source cleanup rules for hospital/finance/ecommerce
Out of scope

📌 Do not yet focus on:

prompt redesign
validator redesign
full ranking/MMR tuning
agent output redesign
UI refactors
3. Docs to create

Create these files:

docs/debug/SPRINT3B_PLAN.md
docs/debug/SPRINT3B_METADATA_TRACE.md
docs/debug/SPRINT3B_DUPLICATE_POLICY.md
docs/debug/SPRINT3B_RUNTIME_VERIFICATION.md
docs/debug/SPRINT3B_FIXED_RESULT.md
What each should contain
SPRINT3B_PLAN.md
scope
run ids used for verification
files to touch
tests to add
rebuild/restart commands
acceptance criteria
SPRINT3B_METADATA_TRACE.md

For each chosen story id, record:

raw row
normalized row
built metadata row
runtime hit row
SPRINT3B_DUPLICATE_POLICY.md

Define:

exact duplicate key
near-duplicate key
keep/drop rules
title rewrite rules
tie-break policy
SPRINT3B_RUNTIME_VERIFICATION.md

Store before/after node debug outputs.

4. Choose 3 tracer IDs

Use 3 highly repeated ids from your runtime evidence.

Recommended:

US-C2-2564
US-C2-2535
US-C2-3270

These appear repeatedly in your current hospital retrieval and represent:

repeated consultation flow
record/document flow
RBAC/compliance flow
5. Phase A — Trace metadata end to end

This is the highest-priority task.

You need to identify exactly where journey and persona are being lost.

Step A1 — Inspect raw source row

For each tracer id, open the source row in:

apps/api/rag/data/hospital/stories.jsonl

Record:

id
title
persona
journey
story
acceptance_criteria
source
quality_tier
Questions to answer
Is persona already present?
Is journey already present?
Are they generic or useful?
Is the title too broad?

Your Phase 1 audit already showed raw files have persona and journey present in all rows, but hospital journeys are collapsed and titles are highly repetitive.

Step A2 — Inspect normalized row

Now find the same ids in the normalized output:

apps/api/rag/data/normalized/

Check whether normalization produced:

canonical journey
canonical persona
keywords
doc_kind
rewritten or preserved title
any derived field markers

Your implementation log says normalization now uses glossary-based keyword extraction and deterministic journey/persona inference, and adds keywords and doc_kind to normalized output.

Decision rule
If normalized row still has weak/null journey/persona → normalization is broken or not inferencing correctly.
If normalized row looks good → move to builder tracing.
Step A3 — Inspect built metadata row

Open the latest build metadata for hospital:

apps/api/rag/build/hospital/<glossary_version>/<index_version>/meta.parquet

For each tracer id, inspect whether meta.parquet contains:

id
domain
journey
persona
title
source
keywords

Your builder change log says it now writes keywords and prepends metadata-rich text, but runtime results still show null journey and persona. That means this step is critical.

Decision rule
If meta.parquet has null journey/persona → builder is dropping them.
If meta.parquet has good values → runtime mapping/search serialization is dropping them.
Step A4 — Inspect runtime hit mapping

Now compare the same ids in:

GET /rag/search
GET /maf/debug/rag/{run_id}/{node}

Current runtime clearly shows null metadata for all major nodes.

Decision matrix

📌 Use this table:

Stage	journey/persona null?	Meaning
Raw	Yes	source data weak
Normalized	Yes	normalization broken
Built metadata	Yes	builder broken
Runtime only	Yes	search result mapping broken

This step will tell you the exact failure layer.

6. Phase B — Fix metadata propagation

Once you identify the failing layer, patch it directly.

Case 1 — Normalization is failing
File

apps/api/rag/scripts/normalize_stories.py

Fixes
Ensure raw journey is mapped from collapsed values to canonical journey families.
Ensure raw persona aliases map to canonical roles.
Ensure derived journey and persona are always written in the final normalized row.
Ensure they are not only logged in derived_fields, but also emitted as top-level fields used by builder.
Hospital-specific mapping

Your Phase 1 audit says hospital currently collapses to clinical-care, so map those rows into canonical hospital journeys using title/story/AC cues.

Examples:

appointment, outpatient, opd, consultation → opd_consultation
emergency, admit, urgent, triage → emergency_intake
lab, sample, result, diagnostic → diagnostics_lab
invoice, claim, insurance, billing → billing_insurance
Case 2 — Builder is failing
File

apps/api/rag/builder.py

Fixes

Ensure the builder:

reads normalized journey
reads normalized persona
writes them into ChunkInput
writes them into meta.parquet
does not silently overwrite them with nulls/defaults

Your change log says builder already enriches chunk text and writes keywords, but journey/persona need to be checked the same way.

Add assertions

Before writing build rows, add checks like:

if journey missing → warn/fail with row id
if persona missing → warn/fail with row id
Case 3 — Runtime mapping is failing
Files
apps/api/rag/index.py
possibly apps/api/routers/rag.py
Fixes

Inspect the code path that converts build metadata into runtime hit objects.

Ensure it reads the same columns from meta.parquet and exposes them in response fields:

journey
persona

If runtime output objects are built from a limited subset of metadata fields, extend that mapping.

7. Phase C — Fix duplication and repetitive templates

This is the second hard blocker.

Your Phase 1 audit already found:

hospital duplicate-title rows: 370
finance duplicate-title rows: 266
hospital generic-title heuristic: 26.14%

And your runtime still shows the same story family dominating most nodes.

Step C1 — Define exact duplicate key

Use a stable exact duplicate key such as:

normalized_domain + normalized_persona + normalized_journey + normalized_title + normalized_story_hash

Rows with identical keys should collapse to one.

Keep policy

Prefer, in order:

richer acceptance criteria
gold over silver
more specific title
stable lower lexical id tie-break
Step C2 — Define near-duplicate key

Use a softer grouping such as:

normalized_persona + normalized_journey + business_objective + title_similarity_cluster

For example, all variants of:

“Schedule outpatient consultation”
“Schedule appointment for opd consultation”

should cluster together.

Step C3 — Rewrite generic titles deterministically
Problem

Your runtime still shows many repeated titles like:

Schedule outpatient consultation
Record patient record for opd consultation
Fix

Add deterministic title sharpening rules in normalization.

Examples:

❌ Schedule outpatient consultation
✅ Book OPD appointment for patient

❌ Record patient record for opd consultation
✅ Record patient visit details during OPD consultation

❌ Role-Based Access Control (RBAC) for Records
✅ Restrict patient record access by staff role

Rule

Only rewrite when:

title is generic
body/AC gives enough evidence
transformation is deterministic
Step C4 — Cap dominant story families

If a single semantic family produces many rows, cap retained rows per family.

Example:

keep max 2–3 strongest versions of “Schedule outpatient consultation”
drop or rewrite the rest into distinct subflows only if text supports it:
reschedule appointment
cancel appointment
assign doctor
collect advance payment
confirm walk-in registration

This aligns with your richer workflow terms already appearing in BA/UIUX queries.

8. Phase D — Add build-time quality gates
Files
apps/api/rag/scripts/build_all_indices.py
possibly normalization/build validation helpers

Add build gates that fail or warn when corpus quality is still weak.

Recommended gates
Metadata completeness
journey null rate <= 5%
persona null rate <= 5%

These already exist as your intended rules.

Duplicate pressure
duplicate title ratio <= 10%
top family dominance ratio <= a safe threshold, for example 5%
Domain minimums

Keep your current target minimums.

Title quality

Warn if one generic template dominates a large share of rows.

9. Phase E — Rebuild and verify

After patching metadata propagation and duplicate collapse:

Step E1 — Re-run normalization

Confirm:

normalized rows include canonical journey/persona
titles are more specific
duplicate family count is lower
Step E2 — Rebuild all domains

Use your existing rebuild command from the Sprint 3A plan.

Step E3 — Restart backend

Make sure runtime picks up the new build.

Step E4 — Re-run node-level debug

Check the same endpoints again for a fresh run.

Expected improvements:

Before
"journey": null,
"persona": null
After
"journey": "opd_consultation",
"persona": "Receptionist"

You also want much less domination by one title family.

10. Tests to add

Create:

apps/api/tests/sprint3b/
Metadata propagation tests
test_normalized_rows_preserve_journey_and_persona.py
test_builder_writes_journey_and_persona_to_meta.py
test_runtime_search_returns_journey_and_persona.py
Duplicate control tests
test_exact_duplicate_collapse_keeps_best_row.py
test_near_duplicate_family_is_capped.py
test_generic_title_rewrite_is_deterministic.py
Runtime outcome tests
test_hospital_node_rag_results_have_non_null_metadata.py
test_hospital_node_rag_results_not_overrun_by_single_title_family.py
11. Acceptance criteria

Sprint 3B is complete only if all of these are true:

Metadata
runtime /rag/search returns non-null journey and persona for most top hits
node-level debug does the same
Diversity
top-k results are not dominated by one repeated title family
SA, BA, UIUX, LeadDev, and Validate show more differentiated evidence sets
Corpus quality
duplicate pressure reduced
generic title repetition reduced
journey/persona mappings preserved end to end
Runtime
fresh build manifest is active
retrieval still works across all three domains
12. Recommended implementation order
Phase 1 — Trace
Create Sprint 3B docs
Trace 3 ids across raw → normalized → built → runtime
Identify exact metadata loss layer
Phase 2 — Propagation fix
Patch normalization or builder or runtime mapping
Add assertions for journey/persona propagation
Phase 3 — Duplicate fix
Add exact duplicate policy
Add near-duplicate family policy
Add title sharpening rules
Cap dominant story families
Phase 4 — Verification
Re-run normalization
Rebuild all domains
Restart backend
Re-run node-level debug
Add tests
Record fixed result
13. Final recommendation

Do not continue deeper into probe scoring until this is fixed.

Your current output already proves:

query enrichment works
manifest freshness works
runtime retrieval works

But retrieval quality is still being crippled by:

missing metadata in runtime hits
dominant repetitive story families

So the next sprint should be exactly this:

Sprint 3B = fix metadata propagation + collapse dominant duplicates