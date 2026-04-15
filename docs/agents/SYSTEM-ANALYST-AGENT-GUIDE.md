# System Analyst Agent Guide

Last updated: 2026-04-14
Status: Source-of-truth guide for current implementation

## 1) What this agent does

The System Analyst agent produces the pipeline Context Pack. This is the foundational artifact used by downstream nodes to keep requirements generation domain-aware, role-aware, and deterministic.

Primary output: context_pack with fields like:
- domain
- main_goals
- key_personas
- core_journeys
- risks
- assumptions
- rag_hit_ids / rag_hit_titles
- rag_manifest_hash
- version

Without a valid context_pack, downstream quality, story coverage, and architecture planning degrade.

## 2) Where it lives (MAF and AF)

Core deterministic MAF implementation:
- apps/api/maf/agents/system_analyst.py

Schema contract used by both MAF and AF:
- apps/api/maf/agents/_schema_guard.py

AF wrapper implementation:
- apps/api/af/agents/system_analyst.py

AF dispatcher entry for System_Analyze node:
- apps/api/af/runner.py

MAF orchestration and System_Analyze node step:
- apps/api/maf/runner.py
- apps/api/maf/workflow.py

Prompt files and policy (versioned assets):
- apps/api/prompts/v1/system_analyst.md
- apps/api/prompts/v1/policy.json

Important note:
- Current AF wrapper builds instructions inline and enforces schema via run_with_schema.
- apps/api/prompts/v1/system_analyst.md is still useful as a documented prompt spec, but runtime behavior is governed by wrapper code in apps/api/af/agents/system_analyst.py.

## 3) Pipeline position

Canonical node order:
NodeA -> NodeB -> DDA_Prepare -> RAG_Search -> System_Analyze -> Business_Analyze -> UIUX_Design -> LeadDev_Plan -> Validate -> Gap_Apply -> Compose

System Analyst node id:
- System_Analyze

Defined in:
- apps/api/maf/workflow.py

## 4) Input sources

System Analyst reads:
- brief (V2 rich brief is normalized to backward-compatible brief at /maf/hello)
- domain_pack (from DDA_Prepare)
- agent_kit (roles/personas)
- rag_hits and rag_manifest_hash (from RAG_Search / provider)

Request normalization happens in:
- apps/api/routers/maf.py

V2 preferred payload to /maf/hello:
- { "rich_brief": { "schema_version": "v2", ... } }

Then router derives legacy-compatible brief fields (title, scope, constraints, domain_hint, roles, capabilities) before calling run_with_maf.

## 5) Output contract

Output model is ContextPackMaf in:
- apps/api/maf/agents/_schema_guard.py

Required/primary fields:
- domain: str
- main_goals: list[str]
- key_personas: list[str]
- core_journeys: list[snake_case journey id]
- risks: list[str]
- assumptions: list[str]
- rag_hit_ids: list[str]
- rag_hit_titles: list[str]
- rag_manifest_hash: str | None
- version: int

Key validation rule:
- core_journeys entries must match snake_case pattern.
- Non-canonical strings fail schema validation in AF schema path.

## 6) MAF (native deterministic path)

Implementation entry:
- run_system_analyst_agent in apps/api/maf/agents/system_analyst.py

Core builder:
- build_context_pack in apps/api/maf/agents/system_analyst.py

How MAF builds context_pack:
1. Starts from domain_pack primary journey hint.
2. Expands journeys from agent_kit roles using domain-specific journey mapping.
3. Adds cross-cutting journeys inferred from constraints (audit/privacy/offline/multi-region/i18n/auth/scalability/integration).
4. Adds scope-based journeys (transaction/search/reporting/records/notifications).
5. Deduplicates and enforces minimum journey count (>= 6) with deterministic fallback journeys.
6. Canonicalizes journey names to snake_case via synonym map.
7. Adds deterministic assumptions/risks/goals and RAG references.

Trace emitted by native path:
- agent_started (agent=system_analyst)
- agent_completed (agent=system_analyst)

## 7) AF path (shadow/active wrapper)

Wrapper entry:
- run_system_analyst_agent_af in apps/api/af/agents/system_analyst.py

AF modes are controlled by:
- apps/api/af/config.py
- AF_AGENTS_MODE = native | shadow | active

Behavior:
- native: MAF native output is used, AF not used.
- shadow: MAF output is used; AF output computed for comparison only.
- active: AF output replaces native output (with guardrails/reconciliation in MAF runner).

Tool allowlist for System_Analyze:
- tool_rag_search only
- Defined in apps/api/af/tools/policies.py (ROLE_ALLOWLISTS)

AF schema enforcement:
- Uses ContextPackMaf as output_model in run_with_schema.
- Retries parse failures (max_retries=2 in current wrapper call).
- Emits:
  - af.schema_invalid (per failed parse attempt)
  - af.retry_exhausted (when retries fail)

Mock mode behavior:
- AF wrapper can generate deterministic output using build_context_pack.

## 8) MAF + AF merge and safety guards

System_Analyze step logic in:
- apps/api/maf/runner.py

What happens at runtime:
1. Native context pack is always generated first.
2. AF node execution is invoked via af.runner.run_node.
3. If shadow mode and AF succeeded:
   - af.shadow_compare trace is emitted comparing hashes.
4. If active mode and AF succeeded:
   - AF output is used, then normalized/guarded by MAF runner.

Active-mode post-guards include:
- Canonicalize core_journeys.
- Normalize key_personas using normalize_guard.
- Enforce canonical domain from DDA (AF cannot drift domain).
- Ensure canonical roles from state.rich_roles are present in key_personas.

This prevents AF output drift from violating governance or downstream assumptions.

## 9) RAG interaction for System Analyst

Provider logic:
- apps/api/maf/providers/rag_provider.py
- apps/api/maf/providers/rag_query.py

For System_Analyze, query hint is tuned for:
- requirements, domain, glossary, workflows

Retrieval policy is node-specific and can be overridden:
- k
- min_score
- preferences

Relevant settings:
- MAF_RAG_MODE (disabled | per_step | per_phase)
- MAF_RAG_K
- MAF_RAG_MIN_SCORE
- MAF_RAG_QUERY_CAP
- MAF_RAG_ALLOWED_DOMAINS
- MAF_RAG_ENFORCE_ROLLOUT

Unsupported domain behavior (current):
- For unsupported-domain RAG errors, provider fails open with warning and empty hits for that step.
- Warning is appended to run_warnings.
- rag_search trace is emitted with skipped reason.

## 10) State effects and persistence

State model:
- apps/api/maf/state/contracts.py

System Analyst updates:
- state.context_pack

Checkpointing:
- Each node completion (including System_Analyze) is checkpointed by MAF runner.
- Debug APIs can read node snapshots by run_id/node_id.

Useful debug endpoints:
- GET /maf/debug/state/{run_id}/{node_id}
- GET /maf/debug/diff/{run_id}/{node_id}
- GET /maf/debug/rag/{run_id}/{node_id}

## 11) How downstream nodes use context_pack

Business Analyst:
- Uses context_pack.core_journeys as primary journey source for story spread.

UIUX and LeadDev:
- Use context_pack and personas for role-aware outputs.

Validate:
- Consumes context_pack.core_journeys and key_personas for quality cross-checks.

Compose:
- Exports context_pack into artifacts (context_pack.json, bundle content).

## 12) Determinism characteristics

Determinism is preserved by:
- Stable list dedupe/sort behavior.
- Canonical journey normalization.
- Schema-guarded AF output validation.
- Pinned versions and pinned RAG manifest hash tracking.
- Fixed workflow order and checkpointing.

## 13) Configuration and feature flags

MAF/global settings in:
- apps/api/config.py

AF settings in:
- apps/api/af/config.py

Most relevant flags:
- USE_MAF
- MAF_STRICT_JSON
- MAF_RAG_MODE
- MAF_RAG_K
- MAF_RAG_MIN_SCORE
- MAF_RAG_QUERY_CAP
- MAF_RAG_ALLOWED_DOMAINS
- MAF_RAG_ENFORCE_ROLLOUT
- AF_AGENTS_MODE
- AF_TOOLS_ENABLED
- AF_MAX_PARSE_RETRIES
- AF_FAIL_ON_SCHEMA_ERROR
- REPLAY_MODE

## 14) Testing coverage (where to look)

Representative tests touching System Analyst path:
- apps/api/tests/phase10/test_phaseC_system_agent_shadow_parity.py
- apps/api/tests/phase10/test_phaseD_system_shadow_compare.py
- apps/api/tests/phase10/test_phaseD_system_schema_retry_exhausted.py
- apps/api/tests/phase10/test_af_agents_use_run_with_schema.py
- apps/api/tests/test_maf_phase8_rag_provider.py
- apps/api/tests/debug/test_maf_debug_read_apis.py
- apps/api/tests/benchmark/test_benchmark_checkpoint_sequence.py

## 15) Troubleshooting playbook

Symptom: System_Analyze fails in AF mode due to schema.
- Check af.schema_invalid and af.retry_exhausted traces.
- Verify core_journeys are canonical snake_case.
- Confirm AF model response is pure JSON.

Symptom: Domain unexpectedly changes after System_Analyze.
- Active mode guard should force canonical DDA domain.
- Inspect warnings in MAF runner logs for af_context_pack_domain_drift.

Symptom: Persona coverage incomplete.
- MAF active-mode guard appends missing canonical roles to key_personas.
- Check state.rich_roles and context_pack.key_personas.

Symptom: Weak journey coverage.
- Verify role extraction from agent_kit.
- Verify constraints include useful cross-cutting signals.
- Check minimum journey fallback was applied.

Symptom: RAG-related issue at System_Analyze.
- Inspect /maf/debug/rag/{run_id}/System_Analyze
- Check rollout domain settings and run_warnings.

## 16) Practical run path summary

At /maf/hello:
1. Router accepts rich_brief or brief.
2. Router normalizes to brief for compatibility.
3. MAF run starts.
4. DDA prepares domain_pack and role state.
5. RAG provider injects hits for System_Analyze policy.
6. System Analyst builds context_pack (native), AF optionally shadows/overrides.
7. Runner persists checkpoint and trace events.
8. Downstream agents consume context_pack.

This makes System Analyst the pivot between intake understanding and all downstream artifact quality.
