# Sprint 5C Plan

## Objective
Close remaining Business_Analyze quality issues after Sprint 5B without redesigning architecture:
- separate NFR-only items from `stories[]`
- enforce journey allowlist + story linting
- reduce repetitive acceptance criteria patterns
- diversify per-story RAG evidence linkage
- guarantee missing hospital-critical flow coverage
- keep MAF and AF BA behavior aligned

## Scope
- In scope: `apps/api/maf/agents/business_analyst.py`, `apps/api/maf/runner.py`, `apps/api/maf/state/contracts.py`, `apps/api/af/agents/business_analyst.py`, Sprint 5C tests/docs.
- Out of scope: DDA redesign, System Analyst redesign, core RAG engine redesign, UIUX/LeadDev redesign.

## Step Plan
1. Capture known BA baseline issues in Sprint 5C docs.
2. Add deterministic NFR separation before final BA story emission.
3. Route separated NFRs into `derived_nfrs`.
4. Enforce BA journey allowlist + invalid-journey remap/reroute.
5. Refactor AC generation into layered journey/persona/common fragments.
6. Add AC dedupe + generic-pattern limiter.
7. Improve per-story RAG selection and diversification.
8. Align AF BA instructions/quality governance with MAF cleanup rules.
9. Enforce required hospital coverage slots (triage, bed allocation, insurance claim, dispensing).
10. Add final BA linter before state write.
11. Add Sprint 5C regression tests.
12. Re-run Sprint 5 + Sprint 5C tests and publish closeout evidence.

## Implemented Files
- `apps/api/maf/agents/business_analyst.py`
- `apps/api/maf/runner.py`
- `apps/api/maf/state/contracts.py`
- `apps/api/af/agents/business_analyst.py`
- `apps/api/tests/sprint5c/test_ba_no_nfr_stories.py`
- `apps/api/tests/sprint5c/test_ba_nfrs_separated.py`
- `apps/api/tests/sprint5c/test_ba_ac_diversity.py`
- `apps/api/tests/sprint5c/test_ba_rag_diversity.py`
- `apps/api/tests/sprint5c/test_ba_missing_hospital_flows.py`
- `apps/api/tests/sprint5c/test_ba_story_contract_regression.py`
- `apps/api/tests/sprint5c/test_ba_maf_af_parity.py`

## Validation Command
`.\.venv\Scripts\python.exe -m pytest apps/api/tests/sprint5 apps/api/tests/sprint5c -q`

