# MAF Integration — Decision Log

**Purpose**: Append-only log of all architectural decisions, changes, and rationale during MAF integration.

**Rule**: Every change to contracts, hashing rules, prompts, or workflows MUST be logged here with date and justification.

---

## 📋 Format

Each decision entry follows this structure:

```markdown
### [YYYY-MM-DD] Decision Title

**Context**: Why this decision was needed

**Decision**: What was decided

**Rationale**: Why this approach was chosen

**Impact**: What components are affected

**Alternatives Considered**: Other options and why they were rejected

**Status**: ✅ Approved | 🔄 Under Review | ❌ Rejected
```

---

## 🗓️ Decision History

---

### [2026-02-19] AF Integration Principles Locked + Naming Rule

**Context**: Starting AF (Microsoft Agentic Framework) integration requires clear, immutable constraints so the system retains determinism, auditability, and Phase 10 replay/verification guarantees.

**Decision**:
- `workflow.py` remains the outer deterministic workflow authority (graph + guards + poison-pill).
- AF runs **inside workflow nodes** only (inner loop: think → tool → observe) and must not become the outer orchestrator.
- Database remains the source of truth (`RunDB`, checkpoints, artifacts).
- Bundle pipeline remains canonical (`manifest.json` + `checksums.txt` + `bundle.zip`).
- Naming: project orchestrator is **MAF**; Microsoft framework is **AF** internally.

**Rationale**:
- Preserves determinism and replayability while allowing AF to add structured tooling/middleware capabilities.
- Avoids confusing “two MAFs” (project vs Microsoft framework) in code, docs, and viva.

**Impact**:
- All AF code must live behind an explicit boundary (e.g., `apps/api/af/`) and be invoked from workflow nodes.
- Any change that weakens DB truth or the canonical bundle pipeline is out of scope for AF integration.

**Alternatives Considered**:
1. **Replace outer orchestrator with AF workflow engine**: Rejected - increases blast radius and risks determinism/replay guarantees.
2. **Allow AF to keep hidden in-memory state**: Rejected - violates DB truth and resume/replay requirements.

**Status**: ✅ Approved (2026-02-19)

---

### [2026-02-01] Phase 0 — Foundations Freeze

**Context**: Need to establish immutable contracts and hashing rules before implementing MAF workflow engine.

**Decision**: 
- Lock `run_id` as primary identifier across all systems
- Define canonical JSON hashing with sorted keys
- Exclude timestamps and metrics from hashes
- Version prompts in separate directory structure
- Pin 4 critical versions per run (RAG, workflow, prompts, rules)

**Rationale**:
- **Determinism**: Hashing requires stable, canonical representation
- **Reproducibility**: Pinned versions ensure same inputs → same outputs
- **Auditability**: Every run records exact configuration used
- **Testability**: Golden run tests verify determinism

**Impact**:
- Created 4 Phase 0 documents (RunContext, Hashing Rules, Prompts Plan, this log)
- All future artifacts must include `run_id`
- All hashing must use `canonical_json()` helper
- All prompts must live in `apps/api/prompts/v{N}/`

**Alternatives Considered**:
1. **Inline prompts in code**: Rejected - breaks versioning and auditability
2. **Include timestamps in hashes**: Rejected - breaks determinism
3. **Use run creation time as ID**: Rejected - not deterministic across machines
4. **Git commit hash as version**: Rejected - too coarse-grained

**Status**: ✅ **Approved** (2026-02-01)

---

### [2026-02-10] Phase 7 — DB Truth: Threads + Ordered Checkpoints

**Context**: Phase 6 added routing and iterative validation, but “what happened” during a run was not fully queryable/auditable from the database, and checkpoint ordering could be ambiguous under timestamp ties or non-deterministic inserts.

**Decision**:
- Add durable per-agent message history in `agent_messages` keyed by `(run_id, agent_name, idx)`.
- Extend `run_checkpoints` with a monotonic `idx` per `run_id` and an explicit `state_sha256` column (backfilled from existing `state_hash`).
- Update checkpoint persistence to be idempotent on `(run_id, node_id, state_hash)` and define “latest checkpoint” as highest `idx` (then tiebreak by `created_at`, `id`).

**Rationale**:
- **Auditability**: Threads provide a complete chronological view of each agent’s inputs/outputs and tool calls.
- **Determinism**: Monotonic indices remove ambiguity when timestamps collide.
- **Reliability**: Idempotent checkpoint writes avoid duplicates on retries/resumes.

**Impact**:
- DB migration adds `agent_messages` and extends `run_checkpoints` with `idx` and `state_sha256`.
- `apps/api/maf/state/checkpoints.py` now computes and persists `idx` and selects latest deterministically.
- `apps/api/maf/state/threads.py` provides append/load helpers for per-agent threads.
- Runner emits best-effort audit messages without breaking unit tests that use fake DB sessions.

**Alternatives Considered**:
1. **Keep audit logs only in trace files**: Rejected - not queryable as DB truth and complicates resume.
2. **Use timestamps only for ordering**: Rejected - not deterministic under ties and clock skew.
3. **ORM models for threads/checkpoints**: Rejected - unnecessary complexity; parameterized SQL is sufficient.

**Status**: ✅ **Approved** (2026-02-10)

---

### [2026-02-01] Storage Key Convention: `exports/{run_id}/*`

**Context**: Need deterministic, collision-free storage keys for artifacts.

**Decision**: All artifacts use path pattern: `exports/{run_id}/{filename}`

**Rationale**:
- **Uniqueness**: `run_id` is guaranteed unique (UUID)
- **Traceability**: Given `run_id`, can locate all artifacts
- **Simplicity**: Flat structure within run directory

**Impact**:
- Supabase Storage uses this pattern
- Artifact download URLs include `run_id`
- Bundle manifest references this pattern

**Alternatives Considered**:
1. **Include session_id in path**: Rejected - adds complexity, not needed
2. **Date-based hierarchy**: Rejected - harder to trace by ID
3. **Include domain in path**: Rejected - domain is metadata, not identifier

**Status**: ✅ **Approved** (2026-02-01)

---

### [2026-02-01] Hashing Exclusion: Timestamps + Metrics

**Context**: Timestamps vary by execution time, breaking hash determinism.

**Decision**: Exclude all timestamp and performance metric fields from hashing.

**Fields Excluded**:
```python
EXCLUDED_FIELDS = {
    # Timestamps
    "ts", "timestamp", "ts_utc",
    "created_at", "updated_at", "started_at", "completed_at",
    
    # Metrics
    "latency_ms", "duration_ms", "tokens_in_est", "tokens_out_est"
}
```

**Rationale**:
- **Determinism**: Same inputs should produce same hashes regardless of when run
- **Semantics**: Timestamps are metadata, not content
- **Practicality**: Impossible to reproduce exact timestamps

**Impact**:
- All hashing functions must strip excluded fields first
- Trace events hashed without timestamps
- Artifact checksums exclude creation time

**Alternatives Considered**:
1. **Require fixed timestamps**: Rejected - impractical, breaks real-time streaming
2. **Include rounded timestamps (e.g., to day)**: Rejected - still arbitrary
3. **Hash timestamps separately**: Rejected - adds complexity

**Status**: ✅ **Approved** (2026-02-01)

---

### [2026-02-01] Canonical JSON: Sorted Keys, No Whitespace

**Context**: Python dict iteration order can vary (pre-3.7) and JSON formatting is not standardized.

**Decision**: 
```python
json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
```

**Rationale**:
- **Consistency**: Same dict always produces same JSON string
- **Cross-platform**: Works regardless of Python version
- **Minimal**: No unnecessary whitespace

**Impact**:
- All hashing uses this exact `json.dumps()` configuration
- All checksums are reproducible across machines

**Alternatives Considered**:
1. **Pretty-printed JSON**: Rejected - whitespace variations break hashes
2. **YAML**: Rejected - less standardized than JSON
3. **Protocol Buffers**: Rejected - overkill for this use case

**Status**: ✅ **Approved** (2026-02-01)

---

### [2026-02-01] Pinned Versions: 4 Required Hashes

**Context**: Need to prove reproducibility by locking all variable inputs.

**Decision**: Every run records 4 version hashes:
1. `rag_manifest_hash` - Data/context version
2. `workflow_version` - Orchestration logic version
3. `prompts_version` - Agent instruction version
4. `rules_version` - Validation rules version

**Rationale**:
- **Completeness**: These 4 cover all sources of variation
- **Auditability**: Can trace any output change to a version change
- **Viva-ready**: Can demonstrate "same versions → same output"

**Impact**:
- `runs` table must store these 4 hashes (add `pins_json` column)
- Bundle manifest includes all 4 hashes
- Golden run tests verify hash stability

**Alternatives Considered**:
1. **Only pin RAG**: Rejected - ignores prompt/workflow changes
2. **Pin code commit hash**: Rejected - too coarse, includes unrelated changes
3. **Pin entire environment**: Rejected - overkill, includes OS/Python version

**Status**: ✅ **Approved** (2026-02-01)

---

### [2026-02-01] Prompts in Separate Directory (Not Inline)

**Context**: Inline prompts in code make versioning and auditing impossible.

**Decision**: All prompts live in `apps/api/prompts/v{N}/` directory structure.

**Structure**:
```
apps/api/prompts/
├── v1/
│   ├── system_analyst.md
│   ├── business_analyst.md
│   ├── policy.json
│   └── README.md
```

**Rationale**:
- **Version Control**: Easy to see prompt changes in git diffs
- **Auditability**: Prompts are independent artifacts
- **Testing**: Can test prompts in isolation
- **Hashing**: Simple concatenation + SHA-256

**Impact**:
- Agents must load prompts from files (not hardcoded)
- `prompts_version` computed from file contents
- Changing a prompt creates new version hash

**Alternatives Considered**:
1. **Store prompts in database**: Rejected - harder to version control
2. **YAML format**: Rejected - Markdown is more readable
3. **One file for all prompts**: Rejected - harder to manage

**Status**: ✅ **Approved** (2026-02-01)

---

### [2026-02-01] Semantic Story IDs: `story-{NNN}`

**Context**: UUID v4 story IDs are non-deterministic, break reproducibility.

**Decision**: Use semantic IDs with zero-padded integers:
- `story-001`, `story-002`, ..., `story-010`

**Rationale**:
- **Determinism**: Same stories always get same IDs (based on generation order)
- **Readability**: Easier to reference in viva ("story 3" vs "story-7a3b9c2d...")
- **Sorting**: Natural alphabetical order

**Impact**:
- BusinessAnalyst agent must generate sequential IDs
- Story hashing includes stable ID
- UI can display numeric story count

**Alternatives Considered**:
1. **UUID v5 (deterministic)**: Rejected - still unreadable
2. **Hash-based IDs**: Rejected - collision risk, unstable order
3. **No IDs**: Rejected - can't reference stories

**Status**: ✅ **Approved** (2026-02-01)

---

### [2026-02-01] Prompts v1 Baseline Hash

**Context**: Need to establish the initial `prompts_version` hash for v1 prompts.

**Decision**: 
Computed SHA-256 hash of all 8 files in `apps/api/prompts/v1/`:
```
prompts_version (v1): ed9a3d349799681e91359f5f36d5db40e4cc489f6d7a82c0d0b2889586de491c
Short reference: ed9a3d34...86de491c
```

**Files included** (alphabetically sorted, 39.8 KB total):
1. `business_analyst.md` (5.6 KB)
2. `gap.md` (6.5 KB)
3. `leaddev.md` (6.5 KB)
4. `README.md` (3.2 KB)
5. `system_analyst.md` (4.2 KB)
6. `uiux.md` (5.5 KB)
7. `validator.md` (6.4 KB)
8. `policy.json` (1.9 KB)

**Rationale**:
- **Baseline**: This v1 hash serves as the reference for all Phase 0 runs
- **Verification**: Script `compute_prompts_version.py` verifies reproducibility
- **Traceability**: Any prompt change will produce a different hash

**Impact**:
- All runs using v1 prompts will record this hash in `pins.prompts_version`
- Changing any prompt file requires creating v2 and documenting in this log
- Golden run tests can verify prompt stability

**Verification**:
```powershell
cd apps/api
.venv\Scripts\python.exe compute_prompts_version.py
# Output: ed9a3d349799681e91359f5f36d5db40e4cc489f6d7a82c0d0b2889586de491c
```

**Status**: ✅ **Approved** (2026-02-01)

---

### [2026-02-01] Phase 0 Schema Fixes (Pre-Phase 1)

**Context**: Before proceeding to Phase 1, discovered 3 critical schema mismatches that would cause issues with actual system integration.

**Decision**: Fixed 3 schema issues:

1. **TraceEvent missing `ts` field**
   - **Problem**: Schema didn't include timestamp field, but actual trace emitter (L6) includes it
   - **Fix**: Added `ts: str | None = Field(None, description="ISO 8601 timestamp")`
   - **Hashing**: Field already excluded in `EXCLUDED_TIMESTAMP_FIELDS`

2. **Story.flow should be `list[str]`, not `str`**
   - **Problem**: Contract used `flow: str`, but system standards use `flow: string[]` (list of steps)
   - **Fix**: Changed to `flow: list[str] = Field(..., description="Step-by-step flow (ordered list of steps)")`
   - **Normalization**: Updated `Story.normalize()` to strip each step while preserving order
   - **Why**: Enables deterministic normalization and matches L0/L5 multi-step flow format

3. **compute_prompts_version() not recursive**
   - **Problem**: Used `glob("*.md")` which only finds files in top-level directory
   - **Fix**: Changed to `rglob("*.md")` for recursive search
   - **Why**: Future-proofs for subfolder organization (e.g., `prompts/v1/agents/`, `prompts/v1/policies/`)

**Rationale**:
- **Compatibility**: TraceEvent must match actual DB schema and trace.jsonl format
- **Consistency**: Story.flow aligns with deterministic object shapes policy
- **Future-proof**: Recursive prompts search supports better organization

**Impact**:
- **contracts.py**: Updated TraceEvent and Story schemas
- **hashing.py**: Updated compute_prompts_version() to use rglob()
- **prompts_version**: Hash unchanged (`ed9a3d34...86de491c`) - prompts content didn't change
- **Breaking**: Story contract now requires `flow: list[str]` instead of `flow: str`

**Migration**:
- Any code creating Story objects must pass `flow` as list: `flow=["Step 1", "Step 2", "Step 3"]`
- BusinessAnalyst prompt already specifies flow as numbered list, matches new contract

**Verification**:
```powershell
cd apps/api
.venv\Scripts\python.exe compute_prompts_version.py
# Still outputs: ed9a3d349799681e91359f5f36d5db40e4cc489f6d7a82c0d0b2889586de491c
```

**Status**: ✅ **Approved** (2026-02-01)

---

### [2026-02-02] Pins Optional in RunState, Required in Manifest

**Context**: Phase 2 stateflow needs to instantiate `RunState` before all version pins are computed. However, exported artifacts must still enforce complete pinned versions for reproducibility.

**Decision**: Make `PinnedVersions` fields optional (`None` allowed) for workflow state, and introduce a separate required contract `PinnedVersionsFrozen` for exported manifests.

**Rationale**:
- **Practicality**: Workflow state is built incrementally (pins are computed at different steps)
- **Safety**: Exported manifests remain strict to prevent missing reproducibility metadata

**Impact**:
- `apps/api/maf/state/contracts.py`: `PinnedVersions` now optional; `RunManifest.pins` uses `PinnedVersionsFrozen`
- Added regression tests to prevent regressions

**Alternatives Considered**:
1. Keep `PinnedVersions` required and force placeholder values: Rejected (would corrupt reproducibility semantics)
2. Make `RunState.pins` nullable: Rejected (more null checks, less ergonomic)

**Status**: ✅ Approved

---

### [2026-02-10] Normalize `quality_score` to 0–1 and document scale

**Context**: `quality_score` was previously interpreted inconsistently (some checkpoints/outputs contained raw composite values up to 11, e.g., 10.4), which made guard thresholds and audit interpretation ambiguous.

**Decision**:
- Treat `quality_score` as a **normalized 0–1** metric.
- Define the composite formula as: `(avg_invest[0..6] + avg_iso[0..5]) / 11`.
- Update documentation examples to reflect the normalized scale (e.g., `quality_score >= 0.8` instead of raw-sum thresholds).

**Rationale**:
- **Clarity**: A 0–1 scale is easier to interpret in UI, reports, and viva.
- **Guard correctness**: Delta-based guards (`MAF_MIN_QUALITY_DELTA`) should operate in a consistent scale.
- **Backward compatibility**: Existing stored checkpoints may contain raw values; runtime auto-normalization preserves resume behavior while converging on the new semantics.

**Impact**:
- Runner stores/compares normalized values; guard deltas operate on normalized values.
- Composer manifest/traces explicitly declare the scale and formula.
- Documentation updated:
   - `docs/maf/PHASE0_HASHING_RULES.md` (guard condition example)
   - `docs/maf/PHASE6_SUMMARY.md` (quality score semantics)
   - `docs/layers/L4-QUALITY.md` (distinguish avg INVEST threshold vs composite metric)
   - `docs/MAF-INTEGRATION-PLAN-v2.md` (guard description)

**Alternatives Considered**:
1. Keep raw 0–11 and document it everywhere: Rejected (too easy to misread).
2. Normalize to 0–100: Rejected (adds needless scaling and formatting concerns).

**Status**: ✅ Approved

---

## 📝 Future Decisions (Template)

Use this template for new entries:

```markdown
### [YYYY-MM-DD] Decision Title

**Context**: 

**Decision**: 

**Rationale**: 

**Impact**: 

**Alternatives Considered**: 

**Status**: 🔄 Under Review
```

---

## 📊 Statistics

- **Total Decisions**: 9
- **Approved**: 9
- **Under Review**: 0
- **Rejected**: 0

---

**Last Updated**: 2026-02-10  
**Next Review**: After Phase 1 implementation
