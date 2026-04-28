# Sprint 5R - BA Domain-Pack Refactor

## Sprint Execution Status (Updated 2026-04-28)

- Extract AF BA domain-shaped mappings into `apps/api/af/agents/ba_domain_config.py`: complete
- Refactor AF BA to consume domain config for persona maps, flow rewrites, trace defaults, API hints, flow priorities, and flow-journey overrides: complete
- Keep MAF BA deterministic baseline and output contract unchanged: complete
- Domain plumbing cleanup (`dda/detector.py`, `normalize_guard.py`) for generic fallback and domain-keyed alias handling: complete
- Add Sprint 5R regression tests under `apps/api/tests/sprint5r/`: complete
- Sprint 5 final hotfix (journey rebinding, critical standalone enforcement, pharmacist governance rewrite, title/AC hard fixes): complete
- Sprint 5 final generalization patch (NFR late separation, role-flow persona policies, admin/surgery journey binding, surgery/inpatient standalone coverage): complete
- Sprint 5 coverage-driven story targeting (soft-cap max_stories, standalone-first repair, quality-first trim): complete
- BA runner hard-gate refactor (schema/governance/coverage/malformed/critical-flow/NFR hard gates; AC diversity soft penalty only): complete
- BA governance/coverage fix set (flow-first persona correction, bed-allocation receptionist policy, surgery core-journey deterministic inclusion, guaranteed must-standalone flow injection, AC fallback append behavior): complete
- BA inpatient/generalization hardening patch (SA inpatient synonym remap, tighter journey-persona ownership, DDA brief-role source diagnostics, AF final irreversible NFR cleanup, AF surgery-specific rewrite pass, native benchmark-slot gating): complete
- BA AF hard-gate stabilization patch (hard-gate-focused fallback logging, AF malformed drop traceability, post-trim critical/must-standalone recheck, explicit AF final hard-pass diagnostics, bed-allocation journey override alignment): complete
- BA AF terminal cleanup/coherence stabilization patch (single terminal cleanup orchestrator, deterministic mixed-flow coherence repair, additive flow-coherence diagnostics, and admin/record-access journey override normalization): complete
- BA AF terminal completeness v2 patch (single-pass/idempotent terminal ordering, scoped post-cleanup journey+flow recovery, representative-flow journey injection, force-keep + repair-key semantics, and additive missing/injection diagnostics): complete
- BA malformed precision patch (structural-sound override before drop, malformed candidate debug traces, hybrid malformed hard-gate policy, and portal-view flow reinjection guard): complete
- Sprint 5 pre-Sprint-6 stabilization patch (AF close-score tolerance retention, Gap_Apply NFR quarantine safety net, and NFR-category gap tagging for deterministic quarantine): complete
- Sprint 5 final stabilization patch: NFR routing integrity (shared NFR quarantine utility, resume/gap/compose quarantine passes, LeadDev derived_nfrs consumption, and composer functional-vs-NFR separation): complete
- Sprint 5R routing stabilization follow-up (functional-first NFR quarantine with route reasons, BA separation alignment, and nfr_category non-functional shaping): complete
- Sprint 5 closure hotfix (run_with_maf NameError on `core_journeys` in Gap_Apply/Compose/Resume quarantine calls): complete
- Sprint 5 status: parked as complete

## Goal

Keep AF Business Analyst LLM-driven while moving inline domain knowledge out of AF BA runtime logic into a domain-pack module that is explicit, maintainable, and multi-domain ready.

## Constraints

- Sprint 5F.7 behavior must remain stable for hospital benchmark runs.
- AF vs native selection architecture remains unchanged.
- MAF BA remains deterministic fallback/governance anchor.
- `hr` remains out of scope for this sprint.

## Verification Plan

- `.venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5r`
- `.venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5f`
- `.venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5e`
- `.venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5d`
- `.venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5c`
- `.venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5`

## Verification Results (Updated 2026-04-27)

- Passed: `PYTHONPATH=apps/api .venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5r` (21 passed)
- Passed: `PYTHONPATH=apps/api .venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5f` (71 passed)
- Passed: `PYTHONPATH=apps/api .venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5e` (12 passed)
- Passed: `PYTHONPATH=apps/api .venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5d` (9 passed)
- Passed: `PYTHONPATH=apps/api .venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5c` (13 passed)
- Passed: `PYTHONPATH=apps/api .venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5` (18 passed)
- Passed: `PYTHONPATH=apps/api .venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5d` (13 passed)
- Passed: `PYTHONPATH=apps/api .venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5e` (12 passed)
- Passed: `PYTHONPATH=apps/api .venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5f/test_ba_af_story_grammar_and_flow_coverage.py` (22 passed)
- Passed: `PYTHONPATH=apps/api .venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5f/test_ba_af_story_polish_cleanup.py` (20 passed)
- Passed: `PYTHONPATH=apps/api .venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5f/test_ba_af_story_grammar_and_flow_coverage.py` (23 passed)
- Passed: `PYTHONPATH=apps/api .venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5/test_business_analyst_af_quality_governance.py` (2 passed)
- Passed: `PYTHONPATH=apps/api .venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5r/test_ba_domain_pack_detector_and_runner.py` (6 passed)
- Passed: `PYTHONPATH=apps/api .venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5f` (74 passed)
- Passed: `PYTHONPATH=apps/api .venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5r` (22 passed)
- Passed: `PYTHONPATH=apps/api .venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5` (19 passed)
- Passed: `PYTHONPATH=apps/api .venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5d` (13 passed)
- Passed: `PYTHONPATH=apps/api .venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5e` (12 passed)
- Passed: `PYTHONPATH=apps/api .venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5r/test_ba_domain_pack_detector_and_runner.py apps/api/tests/sprint5r/test_ba_domain_pack_config.py apps/api/tests/sprint5r/test_maf_ba_benchmark_mode_slots.py apps/api/tests/test_dda_factory.py apps/api/tests/sprint5f/test_ba_af_story_grammar_and_flow_coverage.py` (63 passed)
- Passed: `PYTHONPATH=apps/api .venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5 apps/api/tests/sprint5d apps/api/tests/sprint5e apps/api/tests/sprint5f apps/api/tests/sprint5r` (148 passed)
- Passed: `PYTHONPATH=apps/api .venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5 apps/api/tests/sprint5d apps/api/tests/sprint5e apps/api/tests/sprint5f apps/api/tests/sprint5r apps/api/tests/test_dda_factory.py` (162 passed)
- Passed: `PYTHONPATH=apps/api .venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5 apps/api/tests/sprint5d apps/api/tests/sprint5e apps/api/tests/sprint5f apps/api/tests/sprint5r` (151 passed)
- Passed: `PYTHONPATH=apps/api .venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5 apps/api/tests/sprint5d apps/api/tests/sprint5e apps/api/tests/sprint5f apps/api/tests/sprint5r` (155 passed)
- Passed: `PYTHONPATH=apps/api .venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5 apps/api/tests/sprint5d apps/api/tests/sprint5e apps/api/tests/sprint5f apps/api/tests/sprint5r` (155 passed)
- Passed: `PYTHONPATH=apps/api .venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5 apps/api/tests/sprint5d apps/api/tests/sprint5e apps/api/tests/sprint5f apps/api/tests/sprint5r` (157 passed)
- Passed: `PYTHONPATH=apps/api .venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5 apps/api/tests/sprint5d apps/api/tests/sprint5e apps/api/tests/sprint5f apps/api/tests/sprint5r` (164 passed)
- Passed: `PYTHONPATH=apps/api .venv\\Scripts\\python.exe -m pytest apps/api/tests/sprint5 apps/api/tests/sprint5d apps/api/tests/sprint5e apps/api/tests/sprint5f apps/api/tests/sprint5r` (168 passed)
- Local check (2026-04-28): `python -m py_compile` over updated routing/BA/test files passed; `pytest` unavailable in current shell (`pytest` command and module missing), so runtime test execution is pending in project venv/CI.

## Sprint 5 Final Generalization Patch (Updated 2026-04-26)

- NFR-only prompt-variant outputs such as response time, scalability, uptime, redundancy, concurrent load, throughput, and system monitoring are separated into `derived_nfrs` before final AF return.
- Hospital role-flow policies now correct variant prompt ownership for consultant round notes, new patient registration, bed allocation, discharge readiness review, and dispense history.
- Admin/privacy flows including manage users, role assignment, consent tracking, and audit logging bind to `audit_and_compliance` through the domain pack.
- Surgery/inpatient flows now have concrete grammar rewrites, and pre-op checklist completion plus post-op monitoring handoff are protected as critical standalone coverage when present.
- Existing AF/MAF selection and runner response contracts remain unchanged.

## Sprint 5 Coverage-Driven Story Targeting (Updated 2026-04-26)

- Removed fixed-count BA targeting pressure (`journeys × 2` style behavior) and replaced it with coverage-driven target sizing based on required flows and critical standalone guarantees.
- `brief.max_stories` is now treated as a soft cap; coverage minimum overrides soft cap when they conflict.
- Repair-stage flow completion no longer suppresses normal/critical required stories due to slot pressure; critical and normal required flows now default to standalone repair stories.
- Final trimming is applied only for explicit soft-cap enforcement or absolute safety-cap enforcement, with quality-first ordering preserved.
- AF status now exposes target diagnostics: `story_target_mode`, `story_target_min`, `story_target_recommended`, `story_soft_cap`, `story_final_count`, `story_absolute_safety_cap`.

## Sprint 5 Final Closure Patch (Updated 2026-04-26)

- Added an AF hard NFR routing gate (`_should_route_to_nfr`) so NFR-dominant candidates are moved from `stories` to `derived_nfrs` before final persistence.
- Added final malformed/generic closure filtering with deterministic route-or-drop behavior for unresolved patterns and placeholders.
- Added full-field persona contradiction repair orchestration and carried repair metrics through polish summaries.
- Extended domain-pack policy surface with persona rules (`preferred/allowed/forbidden`) and hospital must-be-standalone flow set plus accessors.
- Enforced standalone coverage for hospital must-be-standalone flows during repair completion and exposed repair counts in AF polish summary.
- Maintained AF/MAF selection architecture and runner response contract as-is (additive debug-only changes).
- Added surgery canonical journey support (`surgery_and_inpatient_care`) in SA journey derivation with perioperative token detection and risk/assumption templates.
- Added hospital role-function goals for generic DDA roles to reduce vague fallback goals and improve downstream BA persona grounding.
- Added secondary BA dedup across journey drift using `(persona, normalized_primary_flow)` to remove duplicate story pairs that differ only by journey misbinding.
