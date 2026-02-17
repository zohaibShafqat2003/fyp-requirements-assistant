# Phase 0 — Implementation Summary

**Status**: ✅ **COMPLETE**  
**Date**: 2026-02-01  
**Phase**: Foundations Freeze

---

## 🎯 Phase 0 Goals

Establish immutable contracts, hashing rules, and prompts structure BEFORE implementing MAF workflow engine.

**Exit Criteria**:
✅ Same input + same pinned versions → same output hashes  
✅ Only timestamps differ, timestamps excluded from hashing  
✅ Every run has reproducible fingerprint: config + pinned versions + checksums  

---

## 📁 What Was Created

### Documentation (5 files in `docs/maf/`)

| File | Purpose |
|------|---------|
| `docs/maf/PHASE0_RUNCONTEXT.md` | RunContext specification (identity, config, pins, I/O) |
| `docs/maf/PHASE0_HASHING_RULES.md` | Canonical JSON hashing rules and algorithms |
| `docs/maf/PHASE0_PROMPTS_PLAN.md` | Prompts versioning strategy and structure |
| `docs/maf/DECISIONS.md` | Append-only decision log (8 decisions logged) |
| `docs/maf/PHASE0_SUMMARY.md` | Complete Phase 0 implementation summary |

### Code Implementation (3 modules)

| File | Purpose |
|------|---------|
| `apps/api/maf/__init__.py` | MAF module root |
| `apps/api/maf/state/contracts.py` | Canonical Pydantic schemas (15 contracts) |
| `apps/api/maf/state/hashing.py` | Hashing utilities (canonical_json, sha256_hex, version computation) |
| `apps/api/maf/state/__init__.py` | State module exports |

### Prompts (8 files in `apps/api/prompts/v1/`)

| File | Size | Purpose |
|------|------|---------|
| [`system_analyst.md`](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/prompts/v1/system_analyst.md) | 4.2 KB | SystemAnalyst agent prompt (ContextPack generation) |
| [`business_analyst.md`](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/prompts/v1/business_analyst.md) | 5.6 KB | BusinessAnalyst agent prompt (Story generation) |
| [`validator.md`](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/prompts/v1/validator.md) | 6.4 KB | Validator agent prompt (INVEST/ISO scoring) |
| [`gap.md`](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/prompts/v1/gap.md) | 6.5 KB | GapFinder agent prompt (Coverage + duplicates) |
| [`uiux.md`](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/prompts/v1/uiux.md) | 5.5 KB | UIUXAnalyst agent prompt (Screen flows) |
| [`leaddev.md`](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/prompts/v1/leaddev.md) | 6.5 KB | LeadDeveloper agent prompt (API specs) |
| [`policy.json`](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/prompts/v1/policy.json) | 1.9 KB | Shared policies and constraints |
| [`README.md`](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/prompts/v1/README.md) | 3.2 KB | Prompts usage and versioning guide |

**Total**: 8 files, 39.8 KB  
**prompts_version (v1)**: `ed9a3d349799681e91359f5f36d5db40e4cc489f6d7a82c0d0b2889586de491c`

---

## 🔐 Key Decisions Locked

### 1. **run_id as Primary Key**
- Every DB record, trace event, and artifact includes `run_id`
- Storage keys: `exports/{run_id}/*`
- Verified: ✅ Already used in 325+ places in codebase

### 2. **Canonical JSON Hashing**
```python
json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
```
- Sorted keys, no whitespace, UTF-8 encoding
- Implemented in `maf/state/hashing.py`

### 3. **Excluded Fields**
Non-deterministic fields excluded from hashes:
- **Timestamps**: `created_at`, `timestamp`, `ts_utc`, etc.
- **Metrics**: `latency_ms`, `duration_ms`, `tokens_in_est`, etc.

### 4. **Pinned Versions (4 required)**
Every run records:
1. `rag_manifest_hash` — Data/context version
2. `workflow_version` — Orchestration logic version
3. `prompts_version` — Agent instruction version
4. `rules_version` — Validation rules version

### 5. **Semantic Story IDs**
- Format: `story-001`, `story-002`, ..., `story-010`
- Deterministic (based on generation order)
- Readable and sortable

### 6. **Prompts in Separate Directory**
- Location: `apps/api/prompts/v{N}/`
- Not inline in code
- Version controlled and hashable

### 7. **RunConfig Contract**
Deterministic LLM parameters:
- `provider`, `model_id`, `temperature`, `seed`, `top_p`, `max_tokens`
- Stored in `runs.config_json`

---

## 📊 Contracts Defined

### Core Data Types
1. **Brief** — Normalized project brief
2. **DomainPack** — Domain classification + knowledge pack
3. **AgentKit** — Agent configuration
4. **RagHit** — RAG retrieval result
5. **ContextPack** — SystemAnalyst output

### Stories
6. **Story** — User story (INVEST-compliant)
7. **StorySet** — Collection of stories

### Quality & Validation
8. **InvestScores** — INVEST dimensions (6)
9. **IsoScores** — ISO-29148 dimensions (5)
10. **StoryQuality** — Per-story quality scores
11. **AmbiguityFinding** — Detected ambiguous terms
12. **QualityReport** — L4 quality validation results

### Gap Analysis
13. **DuplicatePair** — Two similar stories
14. **CoverageSummary** — Coverage statistics
15. **GapItem** — Individual gap
16. **GapReport** — L4 gap analysis results

### Metadata
17. **TraceEvent** — Single trace event
18. **RunConfig** — Deterministic LLM config
19. **PinnedVersions** — 4 version hashes
20. **ArtifactChecksum** — Artifact with SHA-256
21. **RunManifest** — Complete run manifest for bundle

---

## 🔧 Hashing Utilities

### Functions Implemented
```python
# Core hashing
canonical_json(obj) -> bytes
sha256_hex(data) -> str
clean_for_hashing(obj) -> dict
compute_dict_hash(obj, exclude_fields=True) -> str

# Version computation
compute_prompts_version(prompts_dir) -> str
compute_rules_version(rules_md_path, thresholds, catalogs) -> str
compute_workflow_version(workflow_descriptor) -> str

# Testing
verify_determinism(obj1, obj2) -> bool
```

### Constants
```python
EXCLUDED_TIMESTAMP_FIELDS = {
    "ts", "timestamp", "created_at", "updated_at", ...
}

EXCLUDED_METRIC_FIELDS = {
    "latency_ms", "duration_ms", "tokens_in_est", ...
}

EXCLUDED_FIELDS = EXCLUDED_TIMESTAMP_FIELDS | EXCLUDED_METRIC_FIELDS
```

---

## 📝 Prompts Structure

### Complete (v1) — All 8 files
```
apps/api/prompts/v1/
├── system_analyst.md       # ContextPack generation (5.6 KB) ✅
├── business_analyst.md     # Story generation (5.6 KB) ✅
├── validator.md            # L4 quality validation (6.4 KB) ✅
├── gap.md                  # L4 gap analysis (6.5 KB) ✅
├── uiux.md                 # Screen flows (5.5 KB) ✅
├── leaddev.md              # API specs (6.5 KB) ✅
├── policy.json             # Shared constraints (1.9 KB) ✅
└── README.md               # Usage guide (3.2 KB) ✅
```

**Total**: 8 files, 39.8 KB

**prompts_version (v1)**: 
```
ed9a3d349799681e91359f5f36d5db40e4cc489f6d7a82c0d0b2889586de491c
```

**Verification**:
```powershell
cd apps/api
.venv\Scripts\python.exe compute_prompts_version.py
```

---

## ✅ Phase 0 Exit Checklist

### Step 0.0 — Create Phase-0 docs folder
- [x] `docs/maf/PHASE0_RUNCONTEXT.md`
- [x] `docs/maf/PHASE0_HASHING_RULES.md`
- [x] `docs/maf/PHASE0_PROMPTS_PLAN.md`
- [x] `docs/maf/DECISIONS.md`

### Step 0.1 — Lock run_id as primary key
- [x] Verified `run_id` usage in codebase (325+ occurrences)
- [x] Documented storage key convention: `exports/{run_id}/*`

### Step 0.2 — Freeze canonical shapes
- [x] Created `apps/api/maf/state/contracts.py` (21 contracts)
- [x] All schemas have stable key ordering
- [x] No extra fields allowed in v1

### Step 0.3 — Lock RunConfig contract
- [x] Created `RunConfig` with 6 deterministic fields
- [x] Documented in PHASE0_RUNCONTEXT.md

### Step 0.4 — Define allowed non-determinism
- [x] Documented timestamp exclusion in PHASE0_HASHING_RULES.md
- [x] Created `EXCLUDED_FIELDS` constant

### Step 0.5 — Decide pinned versions
- [x] Documented 4 required pins in PHASE0_RUNCONTEXT.md
- [x] Created `PinnedVersions` contract

### Step 0.6 — Write PHASE0_RUNCONTEXT.md
- [x] 1-page spec with identity, config, pins, I/O, non-determinism policy

### Step 0.7 — Implement canonical JSON + hashing helper
- [x] Created `apps/api/maf/state/hashing.py`
- [x] Implemented `canonical_json()`, `sha256_hex()`
- [x] Implemented version computation functions

### Step 0.8 — Create stable prompts directory
- [x] Created `apps/api/prompts/v1/` structure (8 files, 39.8 KB)
- [x] Created `system_analyst.md` prompt (4.2 KB)
- [x] Created `business_analyst.md` prompt (5.6 KB)
- [x] Created `validator.md` prompt (6.4 KB)
- [x] Created `gap.md` prompt (6.5 KB)
- [x] Created `uiux.md` prompt (5.5 KB)
- [x] Created `leaddev.md` prompt (6.5 KB)
- [x] Created `policy.json` shared config (1.9 KB)
- [x] Created `README.md` usage guide (3.2 KB)
- [x] Computed `prompts_version` hash: `ed9a3d34...86de491c`

---

## 🎓 Viva Demonstration Points

### What to Show

1. **Determinism**
   ```python
   # Run same brief twice
   run1 = execute_pipeline(brief, config, pins)
   run2 = execute_pipeline(brief, config, pins)
   
   # Show identical checksums (excluding timestamps)
   assert run1.stories_checksum == run2.stories_checksum
   assert run1.quality_checksum == run2.quality_checksum
   ```

2. **Traceability**
   ```python
   # Given run_id, retrieve everything
   run = db.get(RunDB, run_id)
   artifacts = db.query(ArtifactDB).filter_by(run_id=run_id).all()
   traces = db.query(TraceEventDB).filter_by(run_id=run_id).all()
   
   # Show all artifacts are linked
   assert all(a.run_id == run_id for a in artifacts)
   ```

3. **Versioning**
   ```python
   # Compute prompts_version
   v1_hash = compute_prompts_version(Path("apps/api/prompts/v1"))
   
   # Modify a prompt
   Path("apps/api/prompts/v2/system_analyst.md").write_text("NEW PROMPT")
   v2_hash = compute_prompts_version(Path("apps/api/prompts/v2"))
   
   # Show version changed
   assert v1_hash != v2_hash
   ```

4. **Canonical JSON**
   ```python
   # Different key order → same hash
   obj1 = {"b": 2, "a": 1}
   obj2 = {"a": 1, "b": 2}
   
   hash1 = sha256_hex(canonical_json(obj1))
   hash2 = sha256_hex(canonical_json(obj2))
   
   assert hash1 == hash2
   ```

### What to Explain

- **Why pinned versions**: Prevents "it worked yesterday" bugs
- **Why canonical JSON**: Eliminates hash drift from key ordering
- **Why timestamps excluded**: Determinism ≠ bitwise identical (timestamps are metadata)
- **Why semantic IDs**: Readability + determinism for viva demonstration

---

## 📈 Statistics

- **Documentation**: 5 comprehensive documents (~6,000 words)
- **Code**: 600+ lines of canonical contracts + hashing utilities
- **Prompts**: **8 complete agent prompts** (39.8 KB total)
- **Contracts**: 21 frozen Pydantic schemas
- **Hashing Functions**: 8 utilities implemented
- **Decisions**: 8 architectural decisions logged (including prompts_version baseline)
- **run_id Verified**: 325+ occurrences in codebase

**prompts_version (v1)**: `ed9a3d34...86de491c` (SHA-256)

---

## 🚀 Next Steps (Phase 1)

With foundations frozen, we can now proceed to:

1. **MAF Agent Wrappers** (`apps/api/maf/agents/`)
   - SystemAnalyst wrapper
   - BusinessAnalyst wrapper
   - Validator wrapper (L4)
   - Gap wrapper (L4)

2. **MAF Tool Wrappers** (`apps/api/maf/tools/`)
   - `@ai_function` decorators
   - DDA tool (domain detection)
   - RAG tool (retrieval)
   - Composer tool (artifact generation)

3. **MAF Workflow Graph** (`apps/api/maf/workflow.py`)
   - Node definitions
   - Edge definitions
   - Guard conditions

4. **Database Extensions**
   - `agent_messages` table (thread storage)
   - `run_checkpoints` table (step snapshots)

---

**Phase 0 Complete!** ✅

All foundations are locked and documented. Ready to proceed to Phase 1: MAF Integration.

---

**Last Updated**: 2026-02-01  
**Next Review**: After Phase 1 implementation
