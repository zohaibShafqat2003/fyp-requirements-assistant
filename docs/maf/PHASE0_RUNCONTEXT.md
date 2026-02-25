# Phase 0: RunContext Specification v1

**Purpose**: Define the canonical run context contract for deterministic, reproducible pipeline execution.

---

## 🆔 Identity

Every run has two immutable identifiers:

| Field | Type | Purpose |
|-------|------|---------|
| `session_id` | UUID (str) | Groups related runs (same brief, multiple attempts) |
| `run_id` | UUID (str) | **Primary key** - unique execution identifier |

**Rule**: `run_id` is the spine of the run across:
- Database records (`runs`, `trace_events`, `artifacts`, `stories`, `nfrs`, `apis`)
- Storage keys (`exports/{run_id}/*`)
- Trace events (every event includes `run_id`)
- Bundle manifest (`manifest.json` → `run_id`)

---

## ⚙️ RunConfig (Deterministic Parameters)

Every run records the exact LLM configuration used:

```python
class RunConfig(BaseModel):
    provider: str              # "gemini", "openai", "deepseek"
    model_id: str              # "gemini-2.5-flash", "gpt-4o-mini"
    temperature: float         # 0.0-0.2 (deterministic range)
    seed: int                  # Fixed integer seed
    top_p: float               # Nucleus sampling threshold
    max_tokens: int            # Max output tokens per agent call
```

**Persisted in**: `runs.config_json` (JSONB column)

**Example**:
```json
{
  "provider": "gemini",
  "model_id": "gemini-2.5-flash",
  "temperature": 0.0,
  "seed": 42,
  "top_p": 0.3,
  "max_tokens": 4096
}
```

---

## 📌 Pinned Versions (Reproducibility Fingerprints)

Every run locks 4 critical versions to guarantee same output for same input:

| Pin | Hash Source | Purpose |
|-----|-------------|---------|
| `rag_manifest_hash` | `rag/build/hospital/1.0.0/{timestamp}/manifest.sha256` | Data/context version |
| `workflow_version` | SHA-256 of workflow graph definition (nodes, edges, guards) | Orchestration logic version |
| `prompts_version` | SHA-256 of all prompt files in `prompts/v1/` | Agent instruction version |
| `rules_version` | SHA-256 of RULES.md + L4 thresholds + catalogs | Quality/validation rules version |

**Persisted in**: `runs.pins_json` (JSONB column) or separate columns

**Example**:
```json
{
  "rag_manifest_hash": "ac7db3bcb7f597d2809669a14a0c3272a055ce7a4d1f9eeb7b985386e87e132e",
  "workflow_version": "d5f2a1c8e9b4...",
  "prompts_version": "7a3b9c2d5e1f...",
  "rules_version": "2f8c4a6b9d3e..."
}
```

---

## 📥 Inputs

### Brief (Canonical)
```python
class Brief(BaseModel):
    title: str
    scope: str
    domain_hint: str | None
    constraints: list[str]
    target_tech: str | None
```

**Rule**: Brief is normalized before hashing (trim whitespace, sort constraints)

---

## 📤 Outputs

### Artifact List
Every run produces 9 artifact types, each with SHA-256 checksum:

| Artifact Kind | Filename | Content Type |
|---------------|----------|--------------|
| `stories_md` | `stories.md` | `text/markdown` |
| `stories_json` | `stories.json` | `application/json` |
| `srs_md` | `srs.md` | `text/markdown` |
| `traceability_csv` | `traceability.csv` | `text/csv` |
| `api_spec_md` | `api_spec.md` | `text/markdown` |
| `quality_json` | `quality.json` | `application/json` |
| `gaps_json` | `gaps.json` | `application/json` |
| `trace_jsonl` | `trace.jsonl` | `application/x-ndjson` |
| `bundle_zip` | `bundle.zip` | `application/zip` |

**Persisted in**: `artifacts` table + Supabase Storage

---

## 🕐 Non-Determinism Policy

### ✅ Allowed Non-Determinism (excluded from hashing)

**Timestamps**: All runtime-generated timestamps are non-deterministic and **excluded from checksums**:
- `created_at`, `updated_at`, `started_at`, `completed_at`
- `timestamp` (in trace events)
- `ts_utc` (in logs)

**Performance Metrics**: These vary by machine/load:
- `latency_ms`, `tokens_in_est`, `tokens_out_est`
- `duration_seconds`, `memory_usage_mb`

**Unique IDs** (if UUID v4): Replaced with semantic IDs or deterministic UUID v5

### ❌ Not Allowed

**Random Ordering**: Lists must be sorted deterministically:
- Stories sorted by `(journey, title, id)`
- Trace events sorted by `idx`
- NFRs sorted by `(category, id)`

**Nondeterministic Dict Keys**: Use `canonical_json()` with sorted keys

**Floating Point Precision**: Round to 2 decimals where appropriate

---

## 🎯 Reproducibility Guarantee

### Theorem
```
IF:
  - Same Brief (normalized)
  - Same RunConfig (provider, model, seed, temp, top_p)
  - Same rag_manifest_hash
  - Same workflow_version
  - Same prompts_version
  - Same rules_version

THEN:
  - Same stories (ids, titles, acceptance criteria)
  - Same quality scores (INVEST, ISO)
  - Same artifact checksums (excluding timestamps)
```

### Verification Method
1. **Golden Run Test**: Run same brief twice, compare SHA-256 of canonical outputs
2. **Replay Test**: Load checkpoints, re-execute from any step, verify identical results
3. **Cross-Machine Test**: Same inputs on different machines → same hashes

---

## 📊 Storage Key Convention (Frozen)

All artifacts use this deterministic path structure:

```
exports/{run_id}/
├── stories.md
├── stories.json
├── srs.md
├── traceability.csv
├── api_spec.md
├── quality.json
├── gaps.json
├── trace.jsonl
├── manifest.json
├── checksums.txt
└── bundle.zip
```

**Rule**: `run_id` is the **only** variable in storage keys.

---

## 🔍 Viva Demonstration Points

### What to Show
1. **Determinism**: Run same brief → show identical checksums (excluding timestamps)
2. **Traceability**: Given `run_id`, retrieve all artifacts, traces, and config
3. **Versioning**: Show how `prompts_version` change triggers new hash
4. **Replay**: Load checkpoint → resume → identical output

### What to Explain
- **Why pinned versions**: Prevents "it worked yesterday" bugs
- **Why canonical JSON**: Eliminates hash drift from key ordering
- **Why timestamps excluded**: Determinism ≠ bitwise identical (timestamps are metadata)

---

## 📝 Version History

| Version | Date | Changes |
|---------|------|---------|
| v1.0 | 2026-02-01 | Initial specification for MAF integration Phase 0 |

---

**Status**: ✅ **FROZEN** - Do not modify without updating `DECISIONS.md`
