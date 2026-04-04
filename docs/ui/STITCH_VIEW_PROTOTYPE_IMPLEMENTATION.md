# Interactive Prototype Assembly Plan

## 1. Purpose
Create a real interactive prototype in View Prototype by combining three inputs:
1. Original Blueprint (authoritative intent and navigation semantics)
2. Generated HTML Screens from UI UX (visual and structural artifacts)
3. Independent Prototype Assembly Agent (transforms and composes artifacts into a runnable app)

This solution must produce true in-app navigation and route transitions, not visual overlays.

## 2. Core Principle
Blueprint governs behavior, HTML supplies visuals, agent performs transformation.

Priority order for decisions:
1. Blueprint rules and flows
2. UI contracts and screen metadata
3. HTML inferred links and controls

If HTML inference conflicts with blueprint, blueprint wins.

## 3. Mandatory Constraints
1. Existing agentic pipeline remains unchanged.
2. New prototype agent is independent and isolated.
3. Prototype agent runs only when user clicks Generate Prototype in View Prototype.
4. No automatic runs triggered by UI UX generation events.
5. v0 path remains separate and operational.
6. Gemini inference is enabled by default for prototype assembly and remains validator-gated.

## 4. System Topology

## 4.1 Existing System (Unchanged)
1. UI UX generates screen artifacts (HTML or related outputs).
2. Artifacts are stored with run and screen metadata.

## 4.2 New Independent Prototype Agent
1. Reads stored artifacts and blueprint metadata.
2. Converts HTML screens into normalized modules.
3. Synthesizes route graph from blueprint.
4. Builds and publishes preview bundle.

## 4.3 View Prototype Runtime
1. User clicks Generate Prototype.
2. UI calls prototype assembly API.
3. UI polls status and loads final preview runtime.
4. User navigates inside the assembled app.

## 5. Data Model

## 5.1 Blueprint Intent Model (Authoritative)
```json
{
  "run_id": "string",
  "entry_flow": "string",
  "ia_navigation": [],
  "journeys": [],
  "screen_order": [],
  "screen_roles": {
    "screen_id": "entry|list|detail|form|confirm|error"
  },
  "allowed_transitions": [["screen_a", "screen_b"]],
  "route_hints": {
    "screen_id": "/path"
  }
}
```

## 5.2 UI UX Artifact Record
```json
{
  "run_id": "string",
  "screen_id": "string",
  "screen_name": "string",
  "html_url": "string|null",
  "html_inline": "string|null",
  "checksum": "sha256",
  "generated_at": "iso-datetime",
  "contract": {
    "api_calls": [],
    "permissions_required": [],
    "audit_events_emitted": []
  },
  "screen_meta": {
    "journey": "string|null",
    "derived_from_story_ids": []
  }
}
```

## 5.3 Prototype Build Artifact
```json
{
  "build_id": "uuid",
  "run_id": "string",
  "version": "int",
  "route_manifest": {
    "entry_route": "/",
    "routes": []
  },
  "module_manifest": [],
  "preview_url": "string",
  "bundle_url": "string",
  "diagnostics": {
    "warnings": [],
    "conflicts": [],
    "unresolved_links": []
  }
}
```

## 6. Independent Agent Responsibilities

## 6.1 Inputs
1. Blueprint intent model
2. UI UX generated screen artifacts
3. UI contracts and screen metadata

## 6.2 Outputs
1. Normalized screen modules
2. Route manifest
3. Assembled preview bundle
4. Diagnostics report

## 6.3 Hard Guarantees
1. Enforce blueprint transition constraints.
2. Enforce deterministic route assignment.
3. Never emit routes outside allowed flow graph without explicit warning.

## 7. Assembly Pipeline

## Stage 0: Blueprint Graph Extraction
1. Build canonical graph from blueprint IA and journeys.
2. Define entry route and legal transitions.
3. Produce route policy object.

## Stage 1: Artifact Ingestion
1. Load latest generated HTML artifacts by run id.
2. Validate checksums and required metadata.
3. Index by stable screen_id.

## Stage 2: HTML Normalization
1. Parse HTML into AST/DOM.
2. Strip unsafe scripts and external side effects.
3. Convert into component template with deterministic wrapper.
4. Preserve key semantic blocks (header, nav, content, actions).

## Stage 3: Action and Link Extraction
1. Detect clickable controls (anchors, buttons, CTA labels).
2. Infer candidate targets.
3. Attach confidence scores and source evidence.

## Stage 4: Blueprint-Constrained Routing
1. Assign route by priority:
   - explicit blueprint route_hint
   - screen role mapping
   - IA mapping
   - slug fallback
2. Resolve link targets only if transition exists in blueprint graph.
3. Reject or rewrite invalid transitions.

## Stage 5: Gemini Synthesis Pass (Enabled by Default)
1. Gemini proposes improved mappings, component cleanup, and route link rewrites.
2. Every Gemini proposal must pass deterministic validator.
3. Validator repairs or rejects non-compliant output.
4. If Gemini is disabled or unavailable, workflow continues with deterministic-only routing.

## Stage 6: Bundle and Publish
1. Build runtime shell plus routes.
2. Register normalized modules.
3. Publish preview URL and downloadable bundle.
4. Persist diagnostics and quality metrics.

## 8. API Design

## 8.1 Trigger Assembly
`POST /api/prototype/assemble`

Request:
```json
{
  "run_id": "string",
  "mode": "full|incremental",
  "strict": true,
  "trigger": "view_prototype_generate_click"
}
```

Response:
```json
{
  "job_id": "uuid",
  "status": "queued"
}
```

Policy:
1. Request accepted only when trigger equals `view_prototype_generate_click`.
2. Any background/implicit trigger is rejected.

## 8.2 Job Status
`GET /api/prototype/assemble-status?job_id=...`

## 8.3 Preview Loader
`GET /api/prototype/preview?run_id=...&version=latest`

## 8.4 Bundle Download
`GET /api/prototype/bundle?run_id=...&version=...`

## 8.5 Diagnostics
`GET /api/prototype/diagnostics?run_id=...&version=...`

## 9. View Prototype UX Contract
1. Show Generate Prototype as primary CTA.
2. On click, call assemble endpoint with explicit trigger value.
3. Show assembly stages and status timeline.
4. On success, render preview runtime.
5. Show diagnostics drawer for conflicts and unresolved links.
6. Provide Rebuild Prototype as explicit secondary action.

## 10. Deterministic Validation Layer
Validation checks:
1. Route uniqueness
2. Entry route existence
3. Transition legality versus blueprint graph
4. Required screen role coverage
5. No orphan screen modules
6. No unresolved critical navigation actions

Auto-repair policy:
1. Path conflict: suffix path and record warning.
2. Illegal transition: remove link and mark unresolved.
3. Missing entry: pick highest confidence entry role screen.

## 11. Incremental Strategy
1. Track artifact checksum changes per screen_id.
2. Mark dirty modules and impacted route edges.
3. Rebuild only affected parts.
4. Keep stable route ids for unchanged screens.
5. Trigger rebuild only when user clicks Rebuild Prototype.

## 12. Security and Isolation
1. Prototype agent runs in separate worker context.
2. Preview rendered in sandboxed iframe.
3. CSP disallows privileged token access.
4. Agent has read-only access to source artifacts.
5. Output stored in dedicated prototype namespace.

## 13. Observability
Per job metrics:
1. stage durations
2. normalization success rate
3. route conflict count
4. unresolved link count
5. validator repair count
6. preview publish latency

Structured logs key fields:
1. run_id
2. job_id
3. screen_id
4. stage
5. severity

## 14. Testing Strategy

## 14.1 Unit
1. Blueprint route policy enforcement
2. HTML normalization transforms
3. link inference scoring
4. validator and repair behavior

## 14.2 Integration
1. UI UX generated artifacts to assembly success
2. blueprint conflict handling and deterministic repairs
3. explicit trigger guard rejects non-user triggers

## 14.3 E2E
1. Generate screens in UI UX
2. open View Prototype
3. click Generate Prototype
4. navigate inside assembled app across multiple routes
5. verify diagnostics when links cannot be resolved

## 15. Phase-wise Implementation Plan

## 15.1 Separation Matrix (Must Hold in Every Phase)
Main requirements workflow remains fully isolated from prototype assembly workflow.

Isolation requirements:
1. Separate workflow files and runner entrypoints.
2. Separate API namespace for prototype assembly endpoints.
3. Separate RunState branch for prototype artifacts and diagnostics.
4. Separate checkpoints and thread audit streams.
5. Separate failure domain: prototype failures must not fail core workflow jobs.
6. Separate trigger domain: only explicit View Prototype click can start assembly.

## 15.2 Phase P0 - Contract Freeze and Guardrails
Goal:
1. Lock non-negotiable boundaries before any implementation.

Scope:
1. Freeze request and response schema for `/api/prototype/assemble` and status endpoints.
2. Freeze trigger contract value: `view_prototype_generate_click`.
3. Freeze independence constraints in API/router tests.
4. Freeze v0 coexistence rules (no routing or behavior overlap).

Deliverables:
1. Contract doc updates in this file.
2. Negative test matrix for invalid triggers and auto-trigger attempts.
3. Integration checklist for preserving v0 paths.

Exit criteria:
1. Trigger policy approved.
2. Separation matrix approved.
3. v0 non-regression checks defined.

## 15.3 Phase P1 - Independent Backend Skeleton (Deterministic Only)
Goal:
1. Stand up independent prototype assembly path in backend without AF/Gemini dependency.

Scope:
1. Add [apps/api/routers/prototype_assembly.py](apps/api/routers/prototype_assembly.py).
2. Add [apps/api/maf/workflow_prototype.py](apps/api/maf/workflow_prototype.py).
3. Add [apps/api/maf/runner_prototype.py](apps/api/maf/runner_prototype.py).
4. Extend [apps/api/maf/state/contracts.py](apps/api/maf/state/contracts.py) with `PrototypeAssemblyState` contracts.
5. Add deterministic services:
  - [apps/api/services/prototype/html_normalizer.py](apps/api/services/prototype/html_normalizer.py)
  - [apps/api/services/prototype/route_policy.py](apps/api/services/prototype/route_policy.py)
  - [apps/api/services/prototype/validator.py](apps/api/services/prototype/validator.py)
  - [apps/api/services/prototype/bundle_builder.py](apps/api/services/prototype/bundle_builder.py)
6. Add config flags in [apps/api/config.py](apps/api/config.py).

Deliverables:
1. `POST /api/prototype/assemble` with strict trigger check.
2. `GET /api/prototype/assemble-status` with stage updates.
3. Deterministic route synthesis and validation pipeline.
4. Prototype-only checkpoints.

Exit criteria:
1. Assemble job can run end-to-end deterministically.
2. Invalid trigger returns 422.
3. No dependencies on existing core workflow nodes.

## 15.4 Phase P2 - View Prototype UI Wiring (Explicit User Trigger)
Goal:
1. Wire the UI so assembly is started only by explicit user action in View Prototype.

Scope:
1. Update [apps/UI/src/components/blueprint/StitchPrototypePanel.tsx](apps/UI/src/components/blueprint/StitchPrototypePanel.tsx).
2. Add [apps/UI/src/lib/prototypeAssemblyClient.ts](apps/UI/src/lib/prototypeAssemblyClient.ts).
3. Add [apps/UI/src/types/prototypeAssembly.ts](apps/UI/src/types/prototypeAssembly.ts).
4. Update [apps/UI/src/app/run/[id]/BlueprintClient.tsx](apps/UI/src/app/run/[id]/BlueprintClient.tsx).

Deliverables:
1. Generate Prototype button calls assemble API with explicit trigger.
2. Status timeline and stage progress in View Prototype.
3. Preview loader and diagnostics drawer.
4. No implicit assemble calls from UI UX generation flow.

Exit criteria:
1. E2E confirms no auto-trigger behavior.
2. E2E confirms assembled preview loads on success.
3. v0 prototype module remains unchanged and accessible.

## 15.5 Phase P3 - AF/Gemini Link Inference Hardening (Still Isolated)
Goal:
1. Improve link inference quality through AF node while preserving deterministic safety.

Scope:
1. Add [apps/api/af/agents/prototype_link_infer_agent.py](apps/api/af/agents/prototype_link_infer_agent.py).
2. Add [apps/api/af/tools/prototype_tools.py](apps/api/af/tools/prototype_tools.py).
3. Add [apps/api/maf/agents/prototype_infer_links_bridge.py](apps/api/maf/agents/prototype_infer_links_bridge.py).
4. Enforce post-AF deterministic validation and repair.

Deliverables:
1. AF node enabled by default (`PROTOTYPE_AF_ENABLED=1`).
2. Typed AF bridge schema with strict validation.
3. Diagnostics entries for dropped/rewritten inferred links.

Exit criteria:
1. With AF on: improved inferred links with validator compliance.
2. With AF off: same deterministic baseline behavior as P1.
3. No impact on core workflow throughput or completion states.

## 15.6 Phase P4 - Idempotency, Incremental Rebuild, and Resume
Goal:
1. Make prototype assembly efficient and resilient for repeated runs.

Scope:
1. Add idempotency key policy (`run_id + trigger + artifact_checksums_hash`).
2. Add dirty-module incremental rebuild logic.
3. Add node-level resume from latest successful checkpoint.
4. Add Rebuild Prototype explicit UI action.

Deliverables:
1. Repeated same-input requests reuse existing build when valid.
2. Incremental mode rebuilds only impacted modules/routes.
3. Resume behavior documented and test-covered.

Exit criteria:
1. Incremental latency lower than full build baseline.
2. Resume recovery verified for interrupted jobs.
3. Diagnostics clearly indicate reused vs rebuilt outputs.

## 15.7 Phase P5 - Hardening, Security, and Rollout
Goal:
1. Production hardening with strict isolation, observability, and rollback safety.

Scope:
1. Security checks: HTML sanitization, CSP, sandbox enforcement.
2. Observability: stage metrics, warnings, repairs, publish latency.
3. Rollout controls via `PROTOTYPE_AGENT_ENABLED` and AF flags.
4. Non-functional testing and load profile validation.

Deliverables:
1. Hardened preview runtime policies.
2. Dashboard-ready metrics and structured logs.
3. Rollback playbook and feature-flag release plan.

Exit criteria:
1. Security review passed.
2. SLO and reliability targets met.
3. Full acceptance gates passed with v0 unchanged.

## 15.8 Phase Gate Checklist
Each phase is blocked from promotion unless all checks pass:
1. Separation checks: workflow, router, state, checkpoint, failure domain.
2. Trigger checks: explicit click only, no implicit run paths.
3. Blueprint authority checks: route graph and transitions compliant.
4. v0 coexistence checks: no regression in v0 behavior.
5. Observability checks: trace completeness and diagnostics integrity.

## 15.9 In-Depth Execution Blueprint
This section defines how each phase should be executed in practice, including sequencing, work packages, hard checks, and rollback controls.

Execution conventions:
1. Every phase has explicit entry criteria, implementation workstreams, verification suite, and rollback path.
2. Promotion rule: a phase cannot start until prior phase exit criteria and gate checklist are both satisfied.
3. If any critical defect appears in a promoted phase, rollout must pause and revert to last known passing phase.

### P0 Detailed Plan - Contract Freeze and Guardrails
Entry criteria:
1. Existing v0 prototype route is stable and reachable.
2. Existing UI UX generation path is stable and testable.

Workstreams:
1. Contract hardening:
  - Define canonical request and response schemas for assemble and status endpoints.
  - Define canonical error schema (`422`, `409`, `503`) and field-level validation messages.
2. Trigger policy hardening:
  - Define exact accepted trigger string and reject-all policy for all alternatives.
  - Add policy note that backend is source of truth even if UI attempts invalid trigger values.
3. Separation policy hardening:
  - Add architectural test checklist proving no imports from core workflow modules into prototype workflow path.
  - Add naming conventions for prototype-only nodes, state keys, and router namespace.
4. Non-regression guardrails:
  - Freeze test checklist for v0 route behavior and existing workflow completion behavior.

Verification suite:
1. Contract schema validation tests for valid and invalid payloads.
2. Trigger rejection tests for missing, null, malformed, and non-approved trigger values.
3. Documentation signoff review for matrix and gate checklist.

Rollback path:
1. If contract disagreements remain, do not begin P1 coding.
2. Keep only documentation and tests; no runtime code merge.

### P1 Detailed Plan - Independent Backend Skeleton (Deterministic)
Entry criteria:
1. P0 contract and trigger policy approved.
2. Prototype namespace and module ownership agreed.

Workstreams:
1. Router and orchestration shell:
  - Implement `POST /api/prototype/assemble` and `GET /api/prototype/assemble-status`.
  - Enforce trigger equality check before job creation.
2. MAF workflow bootstrap:
  - Add prototype workflow graph with deterministic nodes only.
  - Add runner entrypoint isolated from core workflow runner.
3. RunState contracts:
  - Add strict Pydantic contracts for artifacts, modules, routes, diagnostics, and build result.
  - Add schema guards (`extra=forbid`) to prevent undeclared fields.
4. Deterministic services:
  - HTML normalization service with sanitization and stable output shape.
  - Route policy builder from blueprint with deterministic ordering.
  - Validator and repair service with diagnostic reasons.
  - Bundle builder outputting preview metadata and manifests.
5. Persistence and checkpoints:
  - Persist stage transitions and checkpoints under prototype namespace only.
  - Add job lifecycle statuses (`queued`, `running`, `failed`, `completed`).

Verification suite:
1. Unit tests for normalizer, route policy, validator, and bundle builder.
2. Integration tests for end-to-end deterministic assembly.
3. Negative tests for invalid trigger returning `422`.
4. Isolation tests ensuring prototype failure does not fail main workflow completion.

Performance baseline:
1. Record full-build median and p95 latency for a representative run.
2. Record stage-wise timing for future P4 comparison.

Rollback path:
1. Feature-flag disable via `PROTOTYPE_AGENT_ENABLED=0`.
2. Router may remain deployed but returns `503` while preserving system stability.

### P2 Detailed Plan - View Prototype UI Wiring (Explicit Trigger)
Entry criteria:
1. P1 backend assemble and status endpoints stable.
2. API contracts versioned and consumed by UI types.

Workstreams:
1. API client and typing:
  - Implement dedicated prototype assembly client with typed request/response models.
  - Add strict handling for `422`, `409`, and `503` with user-facing messages.
2. Triggered action UX:
  - Wire Generate Prototype CTA to explicit assemble call with approved trigger value.
  - Disable button while active run is in progress for same run_id.
3. Status timeline UI:
  - Render stage progress and current state from status endpoint polling.
  - Show failure stage and diagnostic summary in error state.
4. Preview and diagnostics:
  - Load preview only on completed state.
  - Add diagnostics drawer for route conflicts and unresolved links.
5. Coexistence guarantees:
  - Keep v0 module routing untouched.
  - Ensure no implicit calls from UI UX generation screens.

Verification suite:
1. Component tests for CTA state transitions and polling behavior.
2. E2E tests for explicit trigger-only flow.
3. E2E negative test proving generation flow does not trigger assembly.
4. v0 path regression tests.

Rollback path:
1. Hide Generate Prototype CTA behind feature flag.
2. Keep read-only placeholder panel if backend disabled.

### P3 Detailed Plan - AF/Gemini Inference Hardening
Entry criteria:
1. P2 deterministic path is stable in staging.
2. Baseline diagnostics quality metrics established.

Workstreams:
1. AF agent and bridge:
  - Implement prototype link inference AF agent with bounded prompt context.
  - Implement bridge converting AF output to strict typed schema.
2. Safety gates:
  - Validate every inferred link against blueprint transition policy.
  - Drop invalid links and append machine-readable diagnostics.
3. Confidence policy:
  - Apply minimum confidence threshold using config.
  - In strict mode, reject low-confidence unresolved critical links.
4. Observability:
  - Log AF request metadata, node latency, accepted/rejected link counts.
  - Store AF decision evidence in prototype thread logs.

Verification suite:
1. Contract tests for AF bridge schema validation.
2. Replay tests comparing AF-on vs AF-off output and validator behavior.
3. Drift tests for determinism in route policy despite AF variability.

Quality target:
1. Increase resolvable navigation actions without increasing illegal transition rate.

Rollback path:
1. Turn off AF node via `PROTOTYPE_AF_ENABLED=0`.
2. Continue deterministic pipeline without service interruption.

### P4 Detailed Plan - Idempotency, Incremental Rebuild, Resume
Entry criteria:
1. P3 behavior stable in staging with diagnostics.
2. Checkpoint persistence validated for all prototype nodes.

Workstreams:
1. Idempotency:
  - Compute and persist key from run_id, trigger, and artifact hash set.
  - Return prior build for identical completed input.
2. Incremental graph rebuild:
  - Detect dirty screens by checksum delta.
  - Recompute only impacted modules and dependent route edges.
3. Resume support:
  - Resume from latest successful node after interruption.
  - Mark resumed jobs with lineage metadata.
4. UI rebuild action:
  - Add explicit Rebuild Prototype CTA.
  - Show whether output was reused, resumed, or rebuilt.

Verification suite:
1. Integration tests for idempotent replay semantics.
2. Fault injection tests for interruption and resume behavior.
3. Incremental correctness tests to confirm unchanged modules are stable.

Performance target:
1. Incremental median latency lower than full build baseline by agreed threshold.

Rollback path:
1. Force mode to `full` at runtime if incremental path regresses correctness.
2. Keep resume disabled behind config until stable.

### P5 Detailed Plan - Hardening, Security, Rollout
Entry criteria:
1. P4 complete with stable idempotent and incremental behavior.
2. Observability dashboards available for prototype workflow.

Workstreams:
1. Security hardening:
  - Validate sanitizer coverage for scripts, event handlers, and dangerous URLs.
  - Enforce iframe sandbox and CSP for preview runtime.
2. Reliability hardening:
  - Add rate limits and concurrency ceilings for assembly jobs.
  - Add timeout and retry policy per node with bounded retries.
3. Operability:
  - Publish runbook for triage, rollback, and feature-flag operations.
  - Add alert rules on failure rate, latency p95, and unresolved critical links.
4. Controlled rollout:
  - Roll out by environment and then by tenant/project cohort.
  - Require passing acceptance gates at each rollout step.

Verification suite:
1. Security tests for XSS payloads in source HTML.
2. Load tests for concurrent prototype assembly.
3. Chaos tests for downstream dependency failures.
4. Final E2E certification including v0 regression matrix.

Release criteria:
1. SLO thresholds met for latency and success rate.
2. Security review signed off.
3. Rollback drill executed successfully.

Rollback path:
1. Immediate disable with `PROTOTYPE_AGENT_ENABLED=0`.
2. Preserve existing v0 and main workflow behavior as safe fallback.

### Cross-Phase Dependency Map
1. P0 -> P1: no coding before trigger and schema freeze.
2. P1 -> P2: no UI trigger wiring before deterministic backend is stable.
3. P2 -> P3: no AF enablement before explicit-trigger UI is proven.
4. P3 -> P4: no incremental optimization before AF validation safety is proven.
5. P4 -> P5: no production rollout before resume/idempotency correctness is proven.

### Cross-Phase Risk Register
1. Risk: Blueprint and artifacts diverge in naming.
  Mitigation: canonical `screen_id` mapping table with strict validation in P1.
2. Risk: AF inference introduces illegal transitions.
  Mitigation: mandatory deterministic post-validation gate in P3.
3. Risk: Incremental cache returns stale output.
  Mitigation: checksum-based invalidation and lineage diagnostics in P4.
4. Risk: Preview runtime security exposure.
  Mitigation: sanitizer + sandbox + CSP hardening with security tests in P5.

### Cross-Phase Definition of Readiness
A phase is ready to start only when:
1. Prior phase exit criteria are met.
2. Prior phase gate checklist is fully green.
3. Required test suites are automated and passing.
4. Rollback mechanism for new changes is documented and tested.
5. Owner signoff recorded for backend, frontend, and platform concerns.

## 16. Acceptance Gates
1. Gate A: Assemble only starts on Generate Prototype click.
2. Gate B: Prototype app route graph matches blueprint constraints.
3. Gate C: In-app click navigation works without overlay hotspots.
4. Gate D: Route conflicts are repaired and surfaced in diagnostics.
5. Gate E: Incremental rebuild only touches dirty modules.
6. Gate F: v0 flow remains unchanged.

## 17. Definition of Done
1. View Prototype creates a routed runtime from blueprint + generated HTML.
2. Original blueprint is the authority for navigation behavior.
3. New independent agent performs transformation and assembly.
4. User navigates by clicking inside the assembled app.
5. Runs are explicit, user-triggered, and observable.
6. Existing core pipeline and v0 path remain unaffected.

## 18. Microsoft Agent Framework Implementation (Concrete)

## 18.1 Design Goal in This Codebase
Implement Prototype Assembly as a separate MAF workflow that reuses existing MAF state, tracing, checkpoints, and AF integration patterns, while remaining independent from the main requirements pipeline workflow.

Independence model:
1. Separate workflow definition and runner entrypoint.
2. Separate API router namespace.
3. Separate state branch under RunState for prototype assembly artifacts.
4. Separate checkpoints and thread audit stream keyed by node ids in this workflow.

## 18.2 Proposed MAF Workflow Graph
Workflow file:
1. [apps/api/maf/workflow_prototype.py](apps/api/maf/workflow_prototype.py)

Runner file:
1. [apps/api/maf/runner_prototype.py](apps/api/maf/runner_prototype.py)

Node sequence:
1. `Prototype_CollectArtifacts`
2. `Prototype_ExtractBlueprintPolicy`
3. `Prototype_NormalizeHtml`
4. `Prototype_InferLinks_Gemini` (AF-backed optional node)
5. `Prototype_SynthesizeRoutes`
6. `Prototype_ValidateAndRepair`
7. `Prototype_BuildBundle`
8. `Prototype_PublishPreview`
9. `Prototype_Complete`

Conditional edges:
1. If AF disabled, skip `Prototype_InferLinks_Gemini` and continue deterministically.
2. If strict mode and validator fails unrecoverably, route to `Prototype_Fail` terminal node.
3. If non-strict mode and validator fails partially, continue with degraded build + diagnostics.

## 18.3 RunState Contracts (MAF)
Add to [apps/api/maf/state/contracts.py](apps/api/maf/state/contracts.py):

1. `PrototypeScreenArtifact`
2. `PrototypeModule`
3. `PrototypeRoute`
4. `PrototypeRouteManifest`
5. `PrototypeDiagnostics`
6. `PrototypeBuildResult`
7. `PrototypeAssemblyState`

RunState extension:
```python
prototype: PrototypeAssemblyState = Field(default_factory=PrototypeAssemblyState)
```

Required `PrototypeAssemblyState` fields:
1. `job_id: str`
2. `run_id: str`
3. `trigger: Literal["view_prototype_generate_click"]`
4. `mode: Literal["full", "incremental"]`
5. `stage: str`
6. `artifacts: list[PrototypeScreenArtifact]`
7. `modules: list[PrototypeModule]`
8. `route_manifest: PrototypeRouteManifest | None`
9. `diagnostics: PrototypeDiagnostics`
10. `build_result: PrototypeBuildResult | None`

## 18.4 AF/Gemini Node Integration Pattern
Use existing AF pattern (as used by other AF agents) but scoped to one node.

AF files:
1. [apps/api/af/agents/prototype_link_infer_agent.py](apps/api/af/agents/prototype_link_infer_agent.py)
2. [apps/api/af/tools/prototype_tools.py](apps/api/af/tools/prototype_tools.py)

MAF bridge:
1. [apps/api/maf/agents/prototype_infer_links_bridge.py](apps/api/maf/agents/prototype_infer_links_bridge.py)

Bridge contract:
1. Input: normalized module summaries + blueprint transition policy.
2. Output: candidate links with confidence and evidence spans.
3. Post-condition: output must pass schema guard (`extra="forbid"`) before entering RunState.

Validation gate after AF node:
1. Every inferred link must be checked against blueprint allowed transitions.
2. Disallowed links are dropped and added to diagnostics.
3. Confidence below threshold is ignored unless strict mode is off.

## 18.5 Tool Layer in MAF Style
Prototype tools under MAF:
1. [apps/api/maf/tools/prototype_registry.py](apps/api/maf/tools/prototype_registry.py)
2. [apps/api/maf/tools/prototype_html.py](apps/api/maf/tools/prototype_html.py)
3. [apps/api/maf/tools/prototype_route.py](apps/api/maf/tools/prototype_route.py)
4. [apps/api/maf/tools/prototype_bundle.py](apps/api/maf/tools/prototype_bundle.py)

Each tool should follow existing tool trace pattern:
1. emit started/completed/failed events
2. include `run_id`, `job_id`, `node_id`, `latency_ms`
3. return strict typed payloads mapped into RunState contracts

## 18.6 API Router and Trigger Enforcement
Router file:
1. [apps/api/routers/prototype_assembly.py](apps/api/routers/prototype_assembly.py)

Endpoint behavior:
1. `POST /api/prototype/assemble` creates `job_id` and starts `run_prototype_with_maf`.
2. Request must include `trigger=view_prototype_generate_click`.
3. Missing or different trigger returns `422`.
4. Endpoint must not be called by automatic events.

Thread/checkpoint behavior:
1. persist checkpoints per prototype node sequence
2. expose prototype thread logs via existing thread storage conventions

## 18.7 Checkpoint, Resume, and Idempotency
1. Use existing checkpoint infra in MAF for each prototype node.
2. Resume entrypoint should restart from latest successful prototype node.
3. Idempotency key: `run_id + trigger + artifact_checksums_hash`.
4. If same idempotency key exists and build is complete, return existing build result.

## 18.8 Policy and Settings
Add config flags in [apps/api/config.py](apps/api/config.py):
1. `PROTOTYPE_AGENT_ENABLED` (default true)
2. `PROTOTYPE_AF_ENABLED` (default true; Gemini on)
3. `PROTOTYPE_STRICT_MODE` (default true)
4. `PROTOTYPE_LINK_CONFIDENCE_MIN` (default 0.65)
5. `PROTOTYPE_MAX_MODULES` (guardrail)

Runtime behavior:
1. If `PROTOTYPE_AF_ENABLED=0`, workflow remains fully deterministic.
2. If `PROTOTYPE_AGENT_ENABLED=0`, router returns 503 for assemble endpoint.

## 18.9 Security and Guardrails
1. HTML sanitization required before any transformation.
2. Block remote script execution in preview output.
3. Preview iframe must use restrictive sandbox/CSP.
4. Do not expose secrets/tokens to assembled runtime.

## 18.10 Observability and Audit
Trace fields for prototype nodes:
1. `agent="prototype"`
2. `node_id`
3. `run_id`
4. `job_id`
5. `stage`
6. `warnings_count`
7. `repair_count`

Audit requirements:
1. Store AF messages for `Prototype_InferLinks_Gemini` in thread log.
2. Keep deterministic validator decisions with reasons in diagnostics.

## 18.11 MAF-first Implementation Phases
Phase P1:
1. Add RunState contracts + workflow skeleton + router stubs.
2. Implement deterministic nodes without AF.

Phase P2:
1. Integrate AF Gemini infer-links node via bridge.
2. Add strict validation gate and repairs.

Phase P3:
1. Add resume/idempotency + incremental rebuild path.
2. Add full trace and diagnostics UI integration.

## 18.12 Acceptance Criteria (MAF-specific)
1. Prototype workflow executes through dedicated node graph and checkpoints.
2. AF/Gemini node is optional and gated by config.
3. Deterministic validator always enforces blueprint transitions.
4. Assemble can only start on explicit UI click trigger.
5. Prototype failures do not impact main MAF workflow completion.
