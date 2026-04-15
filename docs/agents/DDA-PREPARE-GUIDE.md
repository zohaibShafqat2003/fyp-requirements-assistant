# DDA Prepare Guide

Last updated: 2026-04-14
Status: Source-of-truth guide for current implementation

## 1) What this component does

DDA_Prepare is the deterministic domain bootstrapping node. It transforms the normalized brief into two foundational outputs:
- domain_pack (detected domain, confidence, rationale, journey hints)
- agent_kit (role-specific agent definitions and governance policies)

It also resolves role governance state used by downstream nodes:
- rich_roles
- requested_roles
- canonical_roles
- role_source

## 2) Where it lives (MAF and AF)

Core deterministic MAF tool:
- apps/api/maf/tools/dda.py

AF wrapper tool:
- apps/api/af/tools/dda_tools.py

Domain detection and AgentKit builder:
- apps/api/dda/detector.py
- apps/api/dda/factory.py
- apps/api/dda/models.py

MAF orchestration wrappers and step execution:
- apps/api/maf/runner.py
- apps/api/maf/workflow.py

## 3) Pipeline position

Canonical order includes:
NodeA -> NodeB -> DDA_Prepare -> RAG_Search -> ... -> Compose

DDA_Prepare node id:
- DDA_Prepare

## 4) Input contract

Runtime tool signature:
- brief: dict
- role_state: dict | None

Expected brief keys are normalized upstream at /maf/hello and include:
- title
- scope
- constraints
- domain_hint
- roles

role_state carries canonical role governance (if available):
- canonical_roles
- source

## 5) Output contract

DDA tool returns:
- domain_pack: dict
- agent_kit: dict
- rich_roles: list[str]
- requested_roles: list[str]
- canonical_roles: list[str]
- role_source: str
- counts.agents: int

Runner writes these into state:
- state.domain_pack
- state.agent_kit
- state.rich_roles

## 6) Core logic details

In apps/api/maf/tools/dda.py:
1. Parse brief into BriefInput.
2. Select roles using precedence:
   - canonical_roles from role_state if present
   - otherwise requested roles from brief
   - otherwise ontology/domain fallback from DDA factory
3. Call prepare_agentkit(brief_obj, brief_roles=selected_roles).
4. Return serialized domain_pack and agent_kit.

In apps/api/dda/detector.py:
- Domain scoring is rules-first and keyword-based.
- domain_hint is alias-resolved and validated against known domains.
- Unknown domain_hint raises ValueError (fail closed).
- Journey detection scores journey verbs and picks strongest match.

In apps/api/dda/factory.py:
- Domain id is derived from ontology_ref/domain label.
- Domain-specific policies are attached (hospital/school/ecommerce presets + generic fallback).
- Agent IDs are deterministic (dda:<domain>:<role>:v1).
- Unknown roles can be materialized as generic role agents.

## 7) Traces and observability

Before tool execution, DDA emits:
- type: canonical_roles.resolved
- includes requested_roles, canonical_roles, source

Tool execution is wrapped with traced summaries:
- tool name: tool_dda_prepare
- input summary: brief keys
- output summary: agent count, domain_pack keys

The step thread log includes:
- tool_started (dda_prepare)
- tool_completed (with domain_pack keys)

## 8) AF path

If AF tools are enabled in runner:
- runner dispatches to apps/api/af/tools/dda_tools.py

AF wrapper behavior:
- enforces tool allowlist with assert_tool_allowed
- emits same canonical_roles.resolved trace shape
- calls the same core MAF implementation (_dda_prepare_impl_with_role_state)
- wraps call with af_tool_trace envelope

Result: AF and MAF paths keep one implementation of domain/kit logic, reducing divergence risk.

## 9) Runner integration and safety checks

In the DDA_Prepare step, runner:
1. Executes tool_dda_prepare.
2. Stores domain_pack/agent_kit/rich_roles to state.
3. Computes agent_kit role list and compares against canonical allowed_roles.
4. Emits warning log if DDA roles differ from canonical role governance.

This protects downstream persona governance and consistency.

## 10) Determinism guarantees

Determinism comes from:
- rules-first domain detection
- canonical role precedence order
- deterministic agent-id generation
- stable serialization and traced summaries
- single shared implementation used by AF wrapper

## 11) Common failure modes

1. Invalid domain_hint
- Symptom: ValueError during detect_domain.
- Cause: hint not in known domains or aliases.
- Fix: provide canonical hint or supported alias.

2. Role mismatch warnings
- Symptom: runner warning about DDA roles vs canonical allowed roles.
- Cause: ontology-generated role set differs from canonical governance set.
- Fix: ensure canonical_roles are passed in role_state and ontology aligns with governance.

3. Empty/fallback role set
- Symptom: generic/fallback agents in agent_kit.
- Cause: no requested/canonical roles and sparse ontology mapping.
- Fix: provide explicit rich roles from intake/governance.

## 12) Useful files for debugging

- apps/api/maf/tools/dda.py
- apps/api/af/tools/dda_tools.py
- apps/api/dda/detector.py
- apps/api/dda/factory.py
- apps/api/maf/runner.py
- docs/debug/SPRINT1_NODE_REVIEW.generated.json
