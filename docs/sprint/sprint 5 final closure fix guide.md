# Sprint 5 Final Closure Fix Guide

Date: 2026-04-26  
Scope: Functional closure for BA stability across hospital prompt variants (benchmark, surgery/inpatient-heavy, emergency/governance-heavy).

## Objective

Close Sprint 5 by ensuring AF BA output is:
- free of NFR leakage in `stories[]`,
- free of malformed/generic fallback story text,
- role/persona consistent across all fields,
- journey-correct for hospital operational flows,
- complete for required standalone critical flows,
- stable across reruns.

This is a stabilization patch on top of the existing AF/MAF architecture, not a redesign.

## Current Priorities (Execution Order)

1. Domain alias resolution in BA domain config.
2. Hard NFR routing gate before final story persistence.
3. Malformed story rejection/repair gate.
4. Canonical surgery/inpatient journey support in SA catalog and BA journey binding.
5. Upstream role-goal grounding improvements in DDA agent kit.
6. Config-driven persona rules (`preferred/allowed/forbidden`) by flow.
7. Domain-aware fallback story shaping (no generic shells).
8. Flow rewrite mapping expansion for hospital variants.
9. Flow alias normalization + must-be-standalone flow set.
10. Standalone coverage enforcement and post-repair coverage recompute.
11. Full-field persona contradiction repair (title/story/objective/AC/value).
12. Secondary dedup by `(persona, normalized_primary_flow)`.
13. RAG corpus/query expansion for missing hospital flows.

## Workstreams

### A) Domain Config Foundation

Problem:
- `context_pack.domain` may be `hospital`, while config keys may resolve to another canonical name.

Required fixes:
- Add deterministic domain alias mapping in `apps/api/af/agents/ba_domain_config.py`.
- Log `requested` and `resolved` domain for debug traceability.
- Ensure hospital pack loads for `hospital`, `hospital management`, `clinic`, `medical`, `health`.

Outcome:
- Hospital flow rewrites, persona rules, journey overrides, and standalone mandates load consistently.

### B) NFR Separation and Malformed Story Closure

Problem:
- NFR-like stories (uptime, scalability, response time, redundancy, backup/recovery) still contaminate `stories[]`.
- Malformed text survives in some prompt variants.

Required fixes:
- Add `_should_route_to_nfr(story)` using merged `title/story/objective/ac`.
- Route NFR-dominant items to `derived_nfrs` before final persist.
- Keep late NFR pass as safety net and dedupe derived NFRs by stable key.
- Add malformed/generic ban patterns and a final route-or-drop gate:
  - `i want to data ...`
  - `i want to api ...`
  - `i want to manage operations`
  - `operations stay reliable`
  - `i want to manage schedule`
  - `i want to manage receive`

Outcome:
- No NFR-only story survives in final `stories[]`.
- Broken sentence shells do not survive persistence.

### C) Persona and Governance Integrity

Problem:
- Flow ownership drift and cross-field role contradictions.

Required fixes:
- Use config-driven flow persona policy:
  - `preferred`,
  - `allowed`,
  - `forbidden`.
- Enforce policy during generation and repair.
- After persona reassignment, rebuild all role-bearing fields:
  - `title`, `story`, `objective`, `ac`, `business_value`, role tags.
- Preserve governance blocks (example: pharmacist prescription write restrictions).

Outcome:
- No title/objective/AC role conflicts after final polish.

### D) Journey Binding and Surgery/Inpatient Support

Problem:
- Semantically wrong journey placement for variant hospital flows.

Required fixes:
- Add/support canonical `surgery_and_inpatient_care` journey in SA journey derivation.
- Add BA flow-to-journey overrides for surgery/front-desk/admin variants.
- Ensure admin/privacy flows bind to governance journey, not analytics drift.

Outcome:
- Journey semantics remain correct under benchmark and variant prompts.

### E) Coverage and Standalone Enforcement

Problem:
- Critical and must-be-standalone flows can remain merged references.

Required fixes:
- Add hospital `MUST_BE_STANDALONE_FLOWS` in domain config.
- Enforce standalone injection/rebuild when coverage type is not `standalone_story`.
- Recompute coverage after repair and after final cleanup.
- Do not count malformed or NFR-routed items toward standalone coverage.

Outcome:
- Required standalone flows are guaranteed before close.

### F) Dedup and Stability

Problem:
- Near-duplicate stories may survive if journey differs but persona+flow is equivalent.

Required fixes:
- Keep primary dedup.
- Add secondary dedup on `(persona, normalized_primary_flow)` and keep higher-quality winner.

Outcome:
- Less churn and cleaner story set across reruns.

### G) Retrieval Quality Expansion

Problem:
- RAG grounding remains sparse for several hospital operational flows.

Required fixes:
- Add corpus coverage for missing flows (triage, bed allocation, pre-op/post-op, discharge billing, dispensing, consent, etc.).
- Make retrieval query capability-aware (include capability labels + selected flows + operational terms).

Outcome:
- Better grounding and fewer fallback shells for variant prompts.

## File Ownership

- `apps/api/af/agents/business_analyst.py`
  - NFR routing gate, malformed gate, persona contradiction orchestration, coverage enforcement orchestration, secondary dedup, final persist guards.
- `apps/api/af/agents/ba_domain_config.py`
  - aliases, persona rules, flow rewrites, journey overrides, must-be-standalone list.
- `apps/api/maf/agents/system_analyst.py`
  - surgery/inpatient canonical journey support.
- `apps/api/dda/detector.py` and role-goal builder path
  - role function grounding and concrete role-goal ownership.
- RAG ingest/search layer
  - missing hospital examples and capability-aware retrieval query construction.

## Acceptance Gates Before Sprint 5 Closure

### Original hospital benchmark
- No NFR-only item in `stories[]`.
- No malformed `I want to api/data...` text.
- `walk-in patient handling` standalone.
- `reschedule appointment` standalone.
- No persona contradiction across fields.
- AF remains selected (`ba_source = af_llm`).

### Surgery/inpatient-heavy prompt
- `pre-op checklist completion` standalone.
- `post-op monitoring handoff` standalone.
- Surgery flows mapped to surgery/inpatient canonical journey.
- No generic fallback shells.

### Emergency/governance-heavy prompt
- `triage prioritization` standalone.
- `admission approval` standalone.
- Consent/admin flows stay in governance journey.
- No invalid frontline ownership for Hospital Admin unless explicitly policy-allowed.

## Final Closure Criteria

Sprint 5 is closable only when all pass:
- No NFR leakage in stories.
- No malformed/generic fallback artifacts.
- Persona-role consistency across all story fields.
- Governance constraints enforced.
- Must-be-standalone required flows are standalone.
- Dedup/stability checks pass across reruns.
- AF remains normalized and selected without contract regressions.

