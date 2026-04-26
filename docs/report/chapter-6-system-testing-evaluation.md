# Chapter 6: System Testing & Evaluation

This chapter presents the validation and verification approach used for AIMARES through a structured testing process. A comprehensive multi-layered testing approach was adopted to ensure reliability, deterministic behavior, integration safety, and end-to-end artifact quality across the full MAF workflow.

## 6.1 Test Strategy

The AIMARES platform follows a multi-level testing strategy so that each module is validated in isolation and in full workflow execution.

- Unit Testing (pytest): Used to test isolated functions and algorithmic rules.
- Component Testing: Used to verify individual subsystems such as DDA, RAG, validation, and composition.
- Integration Testing: Used to verify interactions between pipeline nodes and external integrations.
- System Testing: Used to validate complete user-facing run lifecycle from brief intake to downloadable artifacts.
- Manual Testing: Used for selected UI and debug-observability checks where exploratory verification is required.

### 6.1.1 Testing Objectives

- Validate that each pipeline stage behaves correctly and produces schema-safe outputs.
- Ensure deterministic execution under fixed settings and pinned retrieval state.
- Verify recovery features including checkpoint replay and resume.
- Confirm integration behavior for Jira export and Stitch generation.
- Validate that final bundles are complete, downloadable, and traceable.

### 6.1.2 Testing Levels Used

| Testing Level | Scope | Primary Goal |
|---|---|---|
| Component Testing | Individual modules (DDA, RAG, Validator, Composer, Integrations) | Validate local logic and contracts |
| Unit Testing | Functions/classes in isolation | Verify correctness of algorithmic behavior |
| Integrated Testing | Module-to-module workflows | Validate data flow and contract compatibility |
| System Testing | End-to-end user workflow | Validate complete run lifecycle and outputs |

### 6.1.3 Testing Approach

- White-box validation for core algorithmic modules (coverage, dedupe, scoring, retrieval logic).
- Black-box API testing for endpoint contracts and response behavior.
- Regression-oriented testing across phased suites, including phase10 tests.
- Determinism-focused tests for parity, replay, and repeated run consistency.

### 6.1.4 Test Environment

| Item | Value |
|---|---|
| Backend | FastAPI (Python 3.10) |
| Frontend | Next.js 16 + React 19 |
| Database | PostgreSQL (Supabase-compatible) |
| Storage | Supabase Storage |
| Retrieval | FAISS with sentence-transformers embeddings |
| Agent Runtime | Microsoft Agentic Framework integration |
| Test Runner | pytest |

### 6.1.5 Entry and Exit Criteria

- Entry criteria:
  - API service starts successfully.
  - Required environment variables are configured.
  - Database and storage are reachable.
- Exit criteria:
  - Critical and high-priority tests pass.
  - No blocking schema or contract failures remain.
  - Replay/resume and artifact download paths are validated.

### 6.1.6 Benchmark-Driven Testing (Sprint Practice)

- Testing was performed with a frozen benchmark brief: `apps/api/tests/benchmarks/hospital_management_benchmark_edition.json`.
- A mirrored fixture (`apps/api/tests/fixtures/hospital_management_benchmark_edition.json`) was used for controlled and repeatable test execution.
- A fixed benchmark environment profile (`apps/api/.env.benchmark`) was reused across sprints to keep runs comparable.

| Locked Benchmark Setting | Value |
|---|---|
| MODEL_PROVIDER / AF_MODEL_PROVIDER | gemini |
| GEMINI_MODEL_ID / AF_MODEL_ID | gemini-2.5-flash-lite |
| ORCHESTRATOR_SEED / AF_SEED | 42 |
| LLM_TEMPERATURE / AF_TEMPERATURE | 0.0 |
| MAF_MAX_ITERS | 2 |
| MAF_RAG_MODE / MAF_RAG_K | per_step / 8 |

- Sprint debugging used a reproduce-compare loop: execute the same benchmark, capture `run_id` evidence (checkpoints, threads, traces, artifacts), apply one controlled fix, rerun the same benchmark, and compare deltas.

---

## 6.2 Component Testing

Component testing was performed for major backend modules to ensure contract integrity before full-system execution.

The core component scope included:

- MAF orchestration and run lifecycle endpoints.
- DDA and RAG grounding layers.
- System Analyst, Business Analyst, UIUX, LeadDev, Validator, and Gap Agent nodes.
- Composer, artifact storage, and bundle integrity logic.
- Jira and Stitch integration endpoints.

| Component | Validation Focus | Evidence Source |
|---|---|---|
| DDA | Domain detection, journey/persona preparation | tests for DDA detector/factory/API |
| RAG | Index loading, pinned hash behavior, filtered retrieval | tests for RAG provider/index integration |
| System Analyst | Context pack generation and schema stability | AF shadow/parity tests |
| Business Analyst | Story generation shape and normalization | AF shadow/parity tests |
| UIUX | Screen spec and UI contract generation | AF shadow/parity tests |
| LeadDev | API/data model/task plan generation | AF shadow/parity tests |
| Validator | INVEST/ISO scoring, ambiguity, coverage, gating | validator routing/cross-check tests |
| Gap Agent | Patch action behavior and dedupe-related fixes | gap agent patch/dedupe tests |
| Composer | Manifest/checksum/artifact bundle generation | composer and manifest tests |
| Integrations | Jira dry-run/pull and Stitch async behavior | Jira phase tests and integration routes |

---

## 6.3 Unit Testing

Unit testing was used to validate deterministic and algorithmic behavior of isolated logic blocks.

### 6.3.1 Unit Test Focus Areas

- Retrieval filtering and ranking behavior.
- Coverage gap detection logic.
- Story deduplication scoring and clustering.
- Quality scoring logic (INVEST and ISO-like checks).
- Role/persona normalization and contract guards.
- Manifest/checksum consistency checks.

### 6.3.2 Representative Unit-Test Categories

| Category | Typical Assertions |
|---|---|
| Validation Rules | Correct status pass/warn/fail at threshold boundaries |
| Coverage Logic | Missing journeys/roles/NFR categories detected correctly |
| Dedupe Logic | Duplicate candidates and merge decisions are stable |
| RAG Search | Domain filters and top-k behavior return expected hits |
| Contract Guards | Invalid model output is rejected or normalized safely |

### 6.3.3 Representative Unit-Test Domains

- DDA Tests:
  Domain detection, role canonicalization, and journey/persona contract checks.
- RAG Tests:
  Filter behavior, retrieval consistency, hit metadata integrity, and manifest pinning behavior.
- Validator Tests:
  INVEST/ISO-style quality scoring, threshold routing, and coverage-gap identification.
- Checkpoint/Replay Tests:
  Checkpoint hash consistency, replay no-LLM guarantees, and resume idempotency.
- Integration Guard Tests:
  Jira role/eligibility safeguards and Stitch async status handling.

---

## 6.4 Integrated Testing

Integrated testing validated communication between modules through realistic pipeline paths.

### 6.4.1 Integration Paths Validated

| Integration Path | Validation Goal |
|---|---|
| Intake -> /maf/hello -> run initialization | Verify run and session creation behavior |
| DDA -> RAG -> System Analyst | Verify grounded context creation |
| System Analyst -> Business Analyst | Verify context-to-story contract compatibility |
| Business Analyst -> Validate -> Gap -> Validate | Verify quality loop behavior |
| Validate -> Compose -> Storage | Verify artifact persistence and metadata |
| Run checkpoints -> Replay/Resume | Verify crash recovery and deterministic replay |
| Story outputs -> Jira pull | Verify external issue creation flow and mapping |
| UI contract -> Stitch async generation | Verify async polling and result retrieval |

### 6.4.2 Integration Criteria

- No contract-breaking schema mismatch between consecutive modules.
- Required fields available for downstream nodes.
- Loop and routing decisions align with configured thresholds.
- Final artifacts remain downloadable with valid references.

---

## 6.5 System Testing

System testing evaluated complete behavior from user brief submission to final artifact delivery.

### 6.5.1 End-to-End Scenarios

- Full run creation through /maf/hello.
- Pipeline completion from setup nodes through compose.
- Artifact retrieval through download and bundle routes.
- Checkpoint inspection and agent visibility through /maf/checkpoints/{run_id}, /maf/threads/{run_id}, /maf/threads/{run_id}/{agent_name}, and /maf/debug/stream/{run_id}.
- Replay and resume behavior after interrupted runs.
- Jira export workflow (eligibility, dry-run, pull status).
- Stitch asynchronous UI generation and polling.

### 6.5.2 Non-Functional Validation in System Tests

- Determinism checks across repeated runs and parity tests.
- Reliability checks through recovery and replay behavior.
- Traceability checks through checkpoint/thread/event availability.
- Storage resilience checks for partial storage failures.

### 6.5.3 Workflow Coverage Highlights

- Run creation and node progression from `/maf/hello` to compose completion.
- Recovery behavior via `/maf/replay/{run_id}` and `/maf/resume/{run_id}`.
- Observability via debug state/diff/rag endpoints and thread inspection endpoints.
- Artifact access via metadata, bundle, and single-file download routes.
- External system flows for Jira export and Stitch asynchronous generation.

---

## 6.6 Test Cases

The following test cases are documented in practical execution style. Each case contains metadata and step-wise actions with expected outcomes.

### 6.6.1 Run Initialization and Session Creation

| Test Scenario ID | TS-001 | Test Case ID | TC-001 |
|---|---|---|---|
| Test Case Description | Verify run initialization and pipeline start via /maf/hello |  |  |
| Test Priority | High |  |  |
| Prerequisite | API running, USE_MAF enabled |  |  |
| Post-Requisite | run_id and session_id available; run enters active state |  |  |

| S. No | Action | Inputs | Expected Outcome |
|---|---|---|---|
| 1 | Submit valid brief | Rich brief JSON | Request accepted |
| 2 | Check response envelope | API response body | run_id and session_id returned |
| 3 | Verify run persistence | run_id | Run record exists in database |
| 4 | Verify execution start | run_id | Initial checkpoints/events begin appearing |

### 6.6.2 Checkpoint Listing and Order Validation

| Test Scenario ID | TS-002 | Test Case ID | TC-002 |
|---|---|---|---|
| Test Case Description | Verify checkpoint listing and order correctness |  |  |
| Test Priority | High |  |  |
| Prerequisite | Existing run with completed or partial execution |  |  |
| Post-Requisite | Ordered checkpoint history visible for audit/debug |  |  |

| S. No | Action | Inputs | Expected Outcome |
|---|---|---|---|
| 1 | Call checkpoint endpoint | run_id | API returns checkpoint list |
| 2 | Validate ordering | idx sequence | Checkpoints sorted ascending by idx |
| 3 | Validate metadata | node_id, state hash, timestamp | Required fields present |
| 4 | Validate count | result count | Count matches stored checkpoint rows |

### 6.6.3 RAG Retrieval and Domain Filtering

| Test Scenario ID | TS-003 | Test Case ID | TC-003 |
|---|---|---|---|
| Test Case Description | Verify RAG retrieval with domain-constrained filtering |  |  |
| Test Priority | High |  |  |
| Prerequisite | FAISS index built and available for selected domain |  |  |
| Post-Requisite | Relevant hits returned with manifest identity preserved |  |  |

| S. No | Action | Inputs | Expected Outcome |
|---|---|---|---|
| 1 | Trigger retrieval query | query + filters | Search executes without error |
| 2 | Validate domain filtering | domain filter | Returned hits match canonical domain |
| 3 | Validate hit structure | hit payload | IDs, title, score, hash metadata available |
| 4 | Validate top-k | k value | Hit count limited by k |

### 6.6.4 System Analyst ContextPack Generation

| Test Scenario ID | TS-004 | Test Case ID | TC-004 |
|---|---|---|---|
| Test Case Description | Verify System Analyst context generation |  |  |
| Test Priority | High |  |  |
| Prerequisite | DDA and RAG stages completed |  |  |
| Post-Requisite | Context pack generated with goals/personas/journeys |  |  |

| S. No | Action | Inputs | Expected Outcome |
|---|---|---|---|
| 1 | Execute System Analyst node | brief + domain + rag | Node starts successfully |
| 2 | Validate output contract | context pack | Required fields populated |
| 3 | Validate persona consistency | key personas | Personas align with canonical role set |
| 4 | Validate grounding | rag references | Evidence-linked context produced |

### 6.6.5 Business Analyst Story Generation

| Test Scenario ID | TS-005 | Test Case ID | TC-005 |
|---|---|---|---|
| Test Case Description | Verify story generation by Business Analyst |  |  |
| Test Priority | High |  |  |
| Prerequisite | Valid context pack available |  |  |
| Post-Requisite | Story set generated with IDs, AC, journey, persona |  |  |

| S. No | Action | Inputs | Expected Outcome |
|---|---|---|---|
| 1 | Execute Business Analyst node | context pack | Story generation starts |
| 2 | Validate story schema | story set | Required fields present |
| 3 | Validate AC quality floor | acceptance criteria | AC list present and non-empty |
| 4 | Validate trace hints | story metadata | Trace links available for downstream use |

### 6.6.6 Validator Scoring and Routing Decision

| Test Scenario ID | TS-006 | Test Case ID | TC-006 |
|---|---|---|---|
| Test Case Description | Verify validation scoring and gate decision |  |  |
| Test Priority | High |  |  |
| Prerequisite | Story set and supporting packs available |  |  |
| Post-Requisite | Quality report and gap report generated with routing decision |  |  |

| S. No | Action | Inputs | Expected Outcome |
|---|---|---|---|
| 1 | Execute Validate node | stories + context | Quality analysis completes |
| 2 | Check scoring | INVEST and ISO values | Global summary generated |
| 3 | Check coverage findings | gap report | Missing coverage identified if present |
| 4 | Check routing state | decision | Route set to compose or gap_apply |

### 6.6.7 Gap Remediation and Re-Validation Loop

| Test Scenario ID | TS-007 | Test Case ID | TC-007 |
|---|---|---|---|
| Test Case Description | Verify gap patch application and re-validation loop |  |  |
| Test Priority | High |  |  |
| Prerequisite | Validate node routes to gap_apply |  |  |
| Post-Requisite | Stories patched and iteration counter updated |  |  |

| S. No | Action | Inputs | Expected Outcome |
|---|---|---|---|
| 1 | Execute Gap node | gap report + stories | Patch actions applied |
| 2 | Validate story updates | updated stories | Gap-related fixes visible |
| 3 | Verify loop increment | iter_no | Iteration count increments |
| 4 | Verify re-entry | routing | Control returns to Validate |

### 6.6.8 Compose and Artifact Bundle Generation

| Test Scenario ID | TS-008 | Test Case ID | TC-008 |
|---|---|---|---|
| Test Case Description | Verify compose and artifact bundle generation |  |  |
| Test Priority | High |  |  |
| Prerequisite | Validation finished with compose decision |  |  |
| Post-Requisite | Artifacts stored and bundle metadata retrievable |  |  |

| S. No | Action | Inputs | Expected Outcome |
|---|---|---|---|
| 1 | Execute Compose node | final run state | Compose succeeds |
| 2 | Verify artifact list | artifact records | Core artifacts exist |
| 3 | Verify manifest/checksums | bundle metadata | Consistency validation passes |
| 4 | Verify download endpoint | run_id | Signed links returned |

### 6.6.9 Replay from Latest Checkpoint

| Test Scenario ID | TS-009 | Test Case ID | TC-009 |
|---|---|---|---|
| Test Case Description | Verify replay from latest checkpoint without fresh model calls |  |  |
| Test Priority | Medium |  |  |
| Prerequisite | Existing run with checkpoints and artifacts |  |  |
| Post-Requisite | Replay response returns compose output metadata |  |  |

| S. No | Action | Inputs | Expected Outcome |
|---|---|---|---|
| 1 | Call replay endpoint | run_id | Replay starts from latest checkpoint |
| 2 | Verify replay mode behavior | runtime traces | No fresh AF model run expected |
| 3 | Verify compose response | counts/storage status | Replay returns valid summary |
| 4 | Verify trace indexing safety | trace rows | No duplicate idx collision |

### 6.6.10 Resume from Interrupted Execution

| Test Scenario ID | TS-010 | Test Case ID | TC-010 |
|---|---|---|---|
| Test Case Description | Verify resume after interrupted execution |  |  |
| Test Priority | High |  |  |
| Prerequisite | Interrupted run with at least one checkpoint |  |  |
| Post-Requisite | Run continues from last checkpoint and completes |  |  |

| S. No | Action | Inputs | Expected Outcome |
|---|---|---|---|
| 1 | Trigger resume endpoint | run_id | Resume accepted |
| 2 | Validate restart node | latest checkpoint node | Execution continues from next valid node |
| 3 | Validate completion | run status | Run reaches terminal success state |
| 4 | Validate output continuity | artifacts/checkpoints | No missing post-resume outputs |

### 6.6.11 Jira Export Workflow

| Test Scenario ID | TS-011 | Test Case ID | TC-011 |
|---|---|---|---|
| Test Case Description | Verify Jira export workflow (status, dry-run, pull) |  |  |
| Test Priority | High |  |  |
| Prerequisite | Export-eligible run and Jira configuration enabled |  |  |
| Post-Requisite | Jira report and mapping artifacts generated |  |  |

| S. No | Action | Inputs | Expected Outcome |
|---|---|---|---|
| 1 | Check Jira status endpoint | run_id | Eligibility and block reasons returned |
| 2 | Trigger dry-run | run_id | Create/skip plan returned |
| 3 | Trigger pull | run_id | Stories pushed and counts returned |
| 4 | Verify artifacts | report/mapping links | Jira artifacts available for traceability |

### 6.6.12 MAF Guardrails and Feature Toggle Protection

| Test Scenario ID | TS-012 | Test Case ID | TC-012 |
|---|---|---|---|
| Test Case Description | Verify MAF-disabled guard blocks MAF workflow endpoints |  |  |
| Test Priority | High |  |  |
| Prerequisite | `USE_MAF=0` in test configuration |  |  |
| Post-Requisite | Request rejected safely; no run is started |  |  |

| S. No | Action | Inputs | Expected Outcome |
|---|---|---|---|
| 1 | Call MAF hello endpoint | valid brief payload | Request received |
| 2 | Validate status code | HTTP response | 404 returned |
| 3 | Validate error detail | response payload | "MAF disabled (USE_MAF=0)" or equivalent |
| 4 | Re-enable MAF and retry | `USE_MAF=1` + same payload | run_id and session_id returned |

### 6.6.13 Replay Without Checkpoint (Error Path)

| Test Scenario ID | TS-013 | Test Case ID | TC-013 |
|---|---|---|---|
| Test Case Description | Verify replay endpoint returns not-found when no checkpoint exists |  |  |
| Test Priority | Medium |  |  |
| Prerequisite | MAF enabled; run_id with no checkpoint rows |  |  |
| Post-Requisite | No side effects; clear failure reason returned |  |  |

| S. No | Action | Inputs | Expected Outcome |
|---|---|---|---|
| 1 | Call replay endpoint | run_id | Request processed |
| 2 | Validate status code | HTTP response | 404 returned |
| 3 | Validate error message | Response detail | Message indicates no checkpoints found |
| 4 | Validate replay safety | traces/model logs | No new model calls or compose artifacts created |

### 6.6.14 Resume Without Checkpoint (Error Path)

| Test Scenario ID | TS-014 | Test Case ID | TC-014 |
|---|---|---|---|
| Test Case Description | Verify resume endpoint returns not-found for never-started run |  |  |
| Test Priority | High |  |  |
| Prerequisite | MAF enabled; unknown run_id |  |  |
| Post-Requisite | Resume rejected with explicit reason |  |  |

| S. No | Action | Inputs | Expected Outcome |
|---|---|---|---|
| 1 | Call resume endpoint | run_id | Request accepted by API |
| 2 | Validate status code | HTTP response | 404 returned |
| 3 | Validate message | Response detail | Indicates run has not started / no checkpoints |
| 4 | Validate DB state | run rows/checkpoints | No new checkpoint inserted |

### 6.6.15 Debug State Snapshot Endpoint

| Test Scenario ID | TS-015 | Test Case ID | TC-015 |
|---|---|---|---|
| Test Case Description | Verify debug state endpoint returns node snapshot |  |  |
| Test Priority | High |  |  |
| Prerequisite | Completed run, DEBUG enabled |  |  |
| Post-Requisite | Latest node state available for diagnosis |  |  |

| S. No | Action | Inputs | Expected Outcome |
|---|---|---|---|
| 1 | Call debug state endpoint | run_id + node_id | Request succeeds |
| 2 | Validate checkpoint metadata | idx, node_id, created_at | Fields populated |
| 3 | Validate state envelope | state object | Full JSON snapshot returned |
| 4 | Validate integrity field | state_sha256 | Checksum/hash field present |

### 6.6.16 Debug Diff Endpoint

| Test Scenario ID | TS-016 | Test Case ID | TC-016 |
|---|---|---|---|
| Test Case Description | Verify debug diff endpoint returns before/after delta |  |  |
| Test Priority | Medium |  |  |
| Prerequisite | Run with at least two checkpoints; DEBUG enabled |  |  |
| Post-Requisite | Changed fields available for node-level analysis |  |  |

| S. No | Action | Inputs | Expected Outcome |
|---|---|---|---|
| 1 | Call debug diff endpoint | run_id + node_id | Request succeeds |
| 2 | Validate previous/current metadata | idx and node_id values | Previous and current checkpoint refs populated |
| 3 | Validate diff body | diff payload | Changed keys listed |
| 4 | Validate edge behavior | node with no checkpoint | 404 with explicit message |

### 6.6.17 Debug RAG Evidence Endpoint

| Test Scenario ID | TS-017 | Test Case ID | TC-017 |
|---|---|---|---|
| Test Case Description | Verify debug RAG endpoint exposes retrieval evidence |  |  |
| Test Priority | High |  |  |
| Prerequisite | Run with RAG-backed nodes completed; DEBUG enabled |  |  |
| Post-Requisite | Query, hit IDs, and manifest evidence retrievable |  |  |

| S. No | Action | Inputs | Expected Outcome |
|---|---|---|---|
| 1 | Call debug RAG endpoint | run_id + node_id | Request succeeds |
| 2 | Validate query envelope | query and k | Retrieval parameters present |
| 3 | Validate hit evidence | hits_count and hit_ids | Hit list consistent with checkpoint |
| 4 | Validate manifest binding | rag_manifest_hash | Manifest hash available when pinned |

### 6.6.18 Thread Audit Endpoints

| Test Scenario ID | TS-018 | Test Case ID | TC-018 |
|---|---|---|---|
| Test Case Description | Verify thread audit endpoints for agents and ordered messages |  |  |
| Test Priority | High |  |  |
| Prerequisite | Run completed with multi-agent thread events |  |  |
| Post-Requisite | Agent list and per-agent ordered thread are available |  |  |

| S. No | Action | Inputs | Expected Outcome |
|---|---|---|---|
| 1 | Call thread list endpoint | run_id | Agent list returned |
| 2 | Select one agent and call thread endpoint | run_id + agent_name | Message array returned |
| 3 | Validate ordering | idx values | Messages ordered without gaps for persisted sequence |
| 4 | Validate payload fields | role/content/tool_name/tool_call_id | Diagnostic fields present |

### 6.6.19 Bundle Download Redirect

| Test Scenario ID | TS-019 | Test Case ID | TC-019 |
|---|---|---|---|
| Test Case Description | Verify bundle download endpoint redirects to signed URL |  |  |
| Test Priority | High |  |  |
| Prerequisite | Completed run with bundle artifact stored |  |  |
| Post-Requisite | Redirect response produced for bundle download |  |  |

| S. No | Action | Inputs | Expected Outcome |
|---|---|---|---|
| 1 | Call bundle endpoint | run_id | Request accepted |
| 2 | Validate HTTP behavior | response code | 302 redirect returned |
| 3 | Validate target | redirect location | Signed URL present |
| 4 | Validate missing-bundle path | run with no bundle artifact | 404 with clear message |

### 6.6.20 Artifact-by-Name Download Redirect

| Test Scenario ID | TS-020 | Test Case ID | TC-020 |
|---|---|---|---|
| Test Case Description | Verify single-artifact download by filename |  |  |
| Test Priority | Medium |  |  |
| Prerequisite | Run has named artifact files (e.g., manifest/checksums) |  |  |
| Post-Requisite | Requested artifact can be fetched via signed redirect |  |  |

| S. No | Action | Inputs | Expected Outcome |
|---|---|---|---|
| 1 | Call artifact endpoint with valid filename | run_id + filename | 302 redirect returned |
| 2 | Validate redirect target | location header | Signed URL generated |
| 3 | Call artifact endpoint with invalid filename | run_id + bad filename | 404 returned |
| 4 | Validate error clarity | response detail | Missing artifact message returned |

### 6.6.21 Jira RBAC Enforcement

| Test Scenario ID | TS-021 | Test Case ID | TC-021 |
|---|---|---|---|
| Test Case Description | Verify Jira pull RBAC enforcement |  |  |
| Test Priority | High |  |  |
| Prerequisite | Jira integration enabled with RBAC policy |  |  |
| Post-Requisite | Unauthorized users are blocked from pull action |  |  |

| S. No | Action | Inputs | Expected Outcome |
|---|---|---|---|
| 1 | Call Jira pull without required headers | run_id | Request rejected |
| 2 | Validate response code | HTTP response | 403 returned |
| 3 | Validate error code | response error payload | JIRA_FORBIDDEN or equivalent policy code |
| 4 | Retry with allowed role header | run_id + authorized headers | Endpoint proceeds according to run eligibility |

### 6.6.22 Jira Status Artifact Links

| Test Scenario ID | TS-022 | Test Case ID | TC-022 |
|---|---|---|---|
| Test Case Description | Verify Jira status includes signed artifact links |  |  |
| Test Priority | Medium |  |  |
| Prerequisite | Jira dry-run/pull status available for run |  |  |
| Post-Requisite | Report/mapping/preview artifact URLs available in status payload |  |  |

| S. No | Action | Inputs | Expected Outcome |
|---|---|---|---|
| 1 | Call Jira status endpoint | run_id | Status payload returned |
| 2 | Validate artifact nodes | jira_pull_report / jira_issue_mapping / jira_planning_preview | Artifact blocks present when generated |
| 3 | Validate signed URLs | artifact url fields | Signed URLs attached for downloadable artifacts |
| 4 | Validate consistency | status counts vs artifacts | Summary and artifact references are coherent |

### 6.6.23 Stitch Async Job Lifecycle

| Test Scenario ID | TS-023 | Test Case ID | TC-023 |
|---|---|---|---|
| Test Case Description | Verify Stitch async lifecycle and polling behavior |  |  |
| Test Priority | Medium |  |  |
| Prerequisite | Stitch API key configured; generate-screen endpoint enabled |  |  |
| Post-Requisite | Job reaches terminal COMPLETE/FAILED with retrievable status |  |  |

| S. No | Action | Inputs | Expected Outcome |
|---|---|---|---|
| 1 | Trigger generate-screen endpoint | screen prompt payload | job_id returned with IN_PROGRESS |
| 2 | Poll screen-status endpoint | job_id | Status transitions observed |
| 3 | Validate terminal state | COMPLETE or FAILED | Terminal state eventually reached |
| 4 | Validate output fields | screenshot_url/html_url/status_message | Correct fields provided for terminal state |

### 6.6.24 Benchmark Checkpoint Sequence

| Test Scenario ID | TS-024 | Test Case ID | TC-024 |
|---|---|---|---|
| Test Case Description | Verify benchmark checkpoint sequence follows canonical workflow |  |  |
| Test Priority | High |  |  |
| Prerequisite | Benchmark run executed using frozen hospital benchmark brief |  |  |
| Post-Requisite | Checkpoint node order matches expected pipeline order |  |  |

| S. No | Action | Inputs | Expected Outcome |
|---|---|---|---|
| 1 | Run benchmark scenario | fixed brief + fixed env | Run completes |
| 2 | Fetch checkpoints | run_id | Ordered checkpoint list returned |
| 3 | Validate sequence | node_id sequence | Matches canonical order with allowed loop behavior |
| 4 | Validate terminal node | final checkpoint | Compose appears as terminal successful node |

### 6.6.25 Benchmark Determinism Parity

| Test Scenario ID | TS-025 | Test Case ID | TC-025 |
|---|---|---|---|
| Test Case Description | Verify deterministic parity across repeated benchmark runs |  |  |
| Test Priority | High |  |  |
| Prerequisite | Frozen env active (seed and temperature fixed) |  |  |
| Post-Requisite | Canonical digests/critical artifacts remain stable across repeated runs |  |  |

| S. No | Action | Inputs | Expected Outcome |
|---|---|---|---|
| 1 | Execute benchmark run #1 | fixed input | Artifacts generated |
| 2 | Execute benchmark run #2 and #3 | same fixed input | Artifacts generated |
| 3 | Compare canonical outputs | digest/hash comparison | Digests match across runs for deterministic targets |
| 4 | Review trace exceptions | parity report | No unexpected drift in core contract fields |

### 6.6.26 Compose Resilience on Storage Failure

| Test Scenario ID | TS-026 | Test Case ID | TC-026 |
|---|---|---|---|
| Test Case Description | Verify compose resilience under storage upload failures |  |  |
| Test Priority | Medium |  |  |
| Prerequisite | Fault injection or simulated storage failure active |  |  |
| Post-Requisite | Compose completes with recorded storage_errors instead of hard crash |  |  |

| S. No | Action | Inputs | Expected Outcome |
|---|---|---|---|
| 1 | Trigger run with storage failure mode | controlled failure scenario | Pipeline executes |
| 2 | Observe compose step | compose execution | Run reaches compose completion path |
| 3 | Validate response payload | storage_errors list | Failure details captured explicitly |
| 4 | Validate auditability | traces/checkpoints | Failure is diagnosable without losing run context |

---

## 6.7 Results & Evaluation

The system was evaluated through unit, component, integration, and system-level testing with benchmark-driven reproducibility controls. The primary objective was to validate functional correctness, deterministic workflow behavior, and integration reliability under realistic run conditions.

### 6.7.1 Automated Test Evidence

- Backend phase10 regression suite evidence indicates strong stability.
- Dedicated benchmark regression tests were also used from `apps/api/tests/benchmark/`, covering run start, checkpoint sequence, replay, resume, and bundle integrity.
- Reported suite status in repository documentation:
  - 57 passed
  - 3 skipped (live-server dependent)

### 6.7.2 Evaluation Summary

| Evaluation Area | Observation |
|---|---|
| Functional Correctness | Core pipeline path from run start to compose is validated through staged tests |
| Determinism | Repeated/parity and replay-oriented tests included in suite |
| Reliability | Resume and replay paths covered through dedicated tests |
| Contract Safety | Schema-guarded outputs and validation checks reduce drift |
| Traceability | Checkpoint/thread/trace routes provide run explainability |
| Integration | Jira and Stitch flows covered through targeted endpoint and behavior tests |
| Benchmark Discipline | Frozen hospital benchmark plus `.env.benchmark` controls reused across sprints for before/after comparison |

### 6.7.3 Strengths Observed

- Testing spans component, unit, integration, and system levels.
- Recovery and reproducibility are explicitly tested, not assumed.
- Validation and gap loop behavior is tested as a first-class quality gate.
- Artifact and provenance consistency are part of test coverage.

### 6.7.4 Limitations and Improvement Points

- Some live/external dependency tests are skipped in offline or constrained environments.
- Frontend testing is currently more manual compared to backend automated depth.
- External provider latency can affect end-to-end timing consistency.

---

## 6.8 Conclusion

A systematic testing process was applied to validate AIMARES at multiple levels, from isolated component behavior to complete end-to-end execution. The test evidence supports that the system is functionally stable, deterministic in design intent, and operationally recoverable through checkpoints, replay, and resume. Integration testing further confirms practical interoperability with external services such as Jira and Stitch. Overall, Chapter 6 demonstrates that AIMARES has been verified using a structured and evidence-based testing approach suitable for academic and engineering evaluation, and is ready for controlled deployment with future improvements focused on scale/performance and deeper automated UI coverage.
