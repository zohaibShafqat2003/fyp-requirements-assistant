# Phase 0: Hashing Rules v1

**Purpose**: Define canonical hashing rules to ensure deterministic checksums across machines and runs.

---

## 🎯 Core Principle

**Determinism**: Same logical content → same hash, regardless of:
- Machine/OS
- Timestamp
- Memory layout
- Dict iteration order

---

## 📏 Canonical JSON Specification

### Implementation Requirements

```python
def canonical_json(obj: Any) -> bytes:
    """
    Convert Python object to canonical JSON bytes.
    
    Rules:
    1. Sort all dict keys alphabetically
    2. Use UTF-8 encoding
    3. No whitespace (compact representation)
    4. Stable float precision (2 decimals for scores, no trailing zeros)
    5. Null handling: None → "null"
    6. Array ordering: preserve order (caller must pre-sort)
    """
    import json
    return json.dumps(
        obj,
        ensure_ascii=False,
        sort_keys=True,
        separators=(',', ':'),  # No whitespace
    ).encode('utf-8')
```

### Allowed Variations
- **Whitespace**: Canonicalization removes all whitespace, so `{"a": 1}` and `{"a":1}` hash the same
- **Key Order**: Always sorted, so `{"b":2,"a":1}` and `{"a":1,"b":2}` hash the same

### NOT Allowed
- Different encodings (only UTF-8)
- Different separators (only `,` and `:`)
- Unsorted keys

---

## 🚫 Non-Deterministic Fields (Excluded from Hashing)

### ✅ Timestamps (Always Excluded)

**Fields to exclude**:
```python
EXCLUDED_TIMESTAMP_FIELDS = {
    "ts", "timestamp", "ts_utc",
    "created_at", "updated_at", "deleted_at",
    "started_at", "completed_at", "finished_at",
    "last_modified", "expires_at",
}
```

**Why**: Timestamps vary by execution time and provide no semantic value for reproducibility.

**Example**:
```python
# Original
event = {
    "idx": 0,
    "agent": "SystemAnalyst",
    "type": "started",
    "data": {"message": "Analyzing..."},
    "timestamp": "2026-02-01T07:50:00Z"  # ← excluded
}

# For hashing
event_canonical = {
    "idx": 0,
    "agent": "SystemAnalyst",
    "type": "started",
    "data": {"message": "Analyzing..."}
}
```

---

### ✅ Performance Metrics (Always Excluded)

**Fields to exclude**:
```python
EXCLUDED_METRIC_FIELDS = {
    "latency_ms", "duration_ms", "duration_seconds",
    "tokens_in_est", "tokens_out_est",
    "memory_usage_mb", "cpu_percent",
    "wall_time", "execution_time",
}
```

**Why**: Performance varies by machine load, hardware, and network conditions.

---

### ✅ UUIDs (Conditional)

**Rule**: Only exclude if using UUID v4 (random). Use semantic IDs or UUID v5 (deterministic) instead.

**Migration strategy**:
- **Stories**: Use semantic IDs like `story-001`, `story-002` (deterministic)
- **Runs**: `run_id` is already deterministic (generated from session + timestamp + seed)
- **Sessions**: `session_id` can be UUID v4 (not hashed)

---

## ✅ Deterministic Sorting Rules

### Arrays That MUST Be Sorted

| Field | Sorting Key | Example |
|-------|-------------|---------|
| `stories[]` | `(journey, title, id)` | Stories grouped by journey, then alphabetically by title |
| `trace_events[]` | `idx` | Trace events in execution order (monotonic index) |
| `nfrs[]` | `(category, id)` | NFRs grouped by category |
| `apis[]` | `(method, path)` | APIs sorted by HTTP method, then path |
| `tags[]` | Alphabetical | Story tags sorted alphabetically |
| `acceptance_criteria[]` | Preserve order | AC order is semantically meaningful |

**Implementation**:
```python
def sort_stories(stories: list[Story]) -> list[Story]:
    return sorted(stories, key=lambda s: (s.journey, s.title, s.id))
```

---

## 🔐 Hash Functions

### SHA-256 (Primary)

**Use for**:
- Artifact checksums
- Version hashes (workflow, prompts, rules)
- Manifest hashes
- Bundle integrity

**Implementation**:
```python
import hashlib

def sha256_hex(data: bytes) -> str:
    """Compute SHA-256 hash and return as lowercase hex string."""
    return hashlib.sha256(data).hexdigest()
```

**Example**:
```python
content = canonical_json({"story_id": "story-001", "title": "Book appointment"})
checksum = sha256_hex(content)
# "a1b2c3d4e5f6..."
```

---

### Alternative: SHA-512 (Optional)

**Use if**: You need stronger cryptographic guarantees (e.g., long-term archival)

**Not recommended** for Phase 0 (SHA-256 is sufficient)

---

## 📦 Hashing Targets

### 1. `workflow_version`

**Input**: Workflow graph definition (nodes, edges, guards, parameters)

**Canonical Representation**:
```python
workflow_descriptor = {
    "nodes": [
        {"id": "bootstrap", "type": "sync", "params": {}},
        {"id": "dda_prepare", "type": "sync", "params": {}},
        {"id": "rag_search", "type": "sync", "params": {"k": 8}},
        # ... all nodes
    ],
    "edges": [
        {"from": "bootstrap", "to": "dda_prepare"},
        {"from": "dda_prepare", "to": "rag_search"},
        # ... all edges
    ],
    "guards": [
        {"after": "validator", "condition": "quality_score >= 0.8"},
        {"max_iterations": 2},
    ],
    "version": 1
}
```

**Hash**:
```python
workflow_version = sha256_hex(canonical_json(workflow_descriptor))
```

---

### 2. `prompts_version`

**Input**: All prompt files in `apps/api/prompts/v1/`

**Canonical Representation**:
```python
import os
from pathlib import Path

def compute_prompts_version(prompts_dir: Path) -> str:
    """Hash all prompt files in deterministic order."""
    files = sorted(prompts_dir.rglob("*.md"))  # Alphabetical
    files += sorted(prompts_dir.rglob("*.json"))
    
    combined = b""
    for file in files:
        with open(file, 'rb') as f:
            combined += f.read()
    
    return sha256_hex(combined)
```

**Example**:
```
prompts/v1/
├── business_analyst.md
├── gap.md
├── leaddev.md
├── policy.json
├── system_analyst.md
├── uiux.md
└── validator.md
```

Files concatenated in alphabetical order → SHA-256 hash

---

### 3. `rules_version`

**Input**: 
- `RULES.md` (engineering rules)
- L4 validation thresholds (INVEST, ISO, coverage)
- Domain catalogs (DDA)

**Canonical Representation**:
```python
rules_descriptor = {
    "rules_md_hash": sha256_hex(Path("RULES.md").read_bytes()),
    "thresholds": {
        "invest_min": 4.3,
        "iso_min": 3.5,
        "coverage_min": 0.7,
        "duplicate_threshold": 0.93,
    },
    "domain_catalogs": {
        "hospital": sha256_hex(Path("apps/api/dda/catalog/hospital_journeys.yaml").read_bytes()),
        "school": sha256_hex(Path("apps/api/dda/catalog/school_journeys.yaml").read_bytes()),
        "ecommerce": sha256_hex(Path("apps/api/dda/catalog/ecommerce_journeys.yaml").read_bytes()),
    },
    "version": 1
}
```

**Hash**:
```python
rules_version = sha256_hex(canonical_json(rules_descriptor))
```

---

### 4. `rag_manifest_hash`

**Input**: Already computed by L2 RAG builder (`manifest.sha256`)

**Location**: `apps/api/rag/build/hospital/1.0.0/{timestamp}/manifest.sha256`

**Example**:
```
ac7db3bcb7f597d2809669a14a0c3272a055ce7a4d1f9eeb7b985386e87e132e
```

**Rule**: This hash is **copied** from RAG manifest, not recomputed.

---

## 🧪 Testing Hashing Determinism

### Test 1: Same Content → Same Hash
```python
import pytest

def test_canonical_json_deterministic():
    obj1 = {"b": 2, "a": 1}
    obj2 = {"a": 1, "b": 2}
    
    hash1 = sha256_hex(canonical_json(obj1))
    hash2 = sha256_hex(canonical_json(obj2))
    
    assert hash1 == hash2
```

### Test 2: Timestamp Exclusion
```python
def test_timestamp_excluded():
    event1 = {"idx": 0, "agent": "SA", "timestamp": "2026-01-01T00:00:00Z"}
    event2 = {"idx": 0, "agent": "SA", "timestamp": "2026-01-02T00:00:00Z"}
    
    event1_clean = {k: v for k, v in event1.items() if k not in EXCLUDED_TIMESTAMP_FIELDS}
    event2_clean = {k: v for k, v in event2.items() if k not in EXCLUDED_TIMESTAMP_FIELDS}
    
    hash1 = sha256_hex(canonical_json(event1_clean))
    hash2 = sha256_hex(canonical_json(event2_clean))
    
    assert hash1 == hash2
```

### Test 3: Array Sorting
```python
def test_story_sorting():
    stories = [
        {"id": "story-002", "journey": "opd", "title": "Book appointment"},
        {"id": "story-001", "journey": "billing", "title": "Pay bill"},
    ]
    
    sorted_stories = sort_stories(stories)
    
    # Should be sorted by (journey, title)
    assert sorted_stories[0]["id"] == "story-001"  # billing comes before opd
```

---

## 🚨 Common Pitfalls to Avoid

### ❌ Wrong: Unsorted Dict Keys
```python
# BAD
json.dumps({"b": 2, "a": 1})  # May produce "{"b":2,"a":1}" or "{"a":1,"b":2}"
```

### ✅ Correct: Always Sort Keys
```python
# GOOD
json.dumps({"b": 2, "a": 1}, sort_keys=True)  # Always "{"a":1,"b":2}"
```

---

### ❌ Wrong: Including Timestamps
```python
# BAD
sha256_hex(canonical_json(trace_event))  # Includes "timestamp" field
```

### ✅ Correct: Exclude Before Hashing
```python
# GOOD
event_clean = {k: v for k, v in trace_event.items() if k not in EXCLUDED_TIMESTAMP_FIELDS}
sha256_hex(canonical_json(event_clean))
```

---

### ❌ Wrong: Random UUIDs
```python
# BAD
import uuid
story_id = str(uuid.uuid4())  # Different every time
```

### ✅ Correct: Semantic IDs
```python
# GOOD
story_id = f"story-{idx:03d}"  # story-001, story-002, ...
```

---

## 📝 Version History

| Version | Date | Changes |
|---------|------|---------|
| v1.0 | 2026-02-01 | Initial hashing rules for MAF integration Phase 0 |

---

**Status**: ✅ **FROZEN** - Do not modify without updating `DECISIONS.md`
