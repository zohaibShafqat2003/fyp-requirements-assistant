# Phase 0 — Schema Fixes (Pre-Phase 1)

**Date**: 2026-02-01  
**Status**: ✅ **APPLIED**

---

## Issues Fixed

Before proceeding to Phase 1, we identified and fixed 3 critical schema mismatches:

---

### 1. ✅ TraceEvent Missing `ts` Field

**Problem**:
- `TraceEvent` schema had no timestamp field
- Actual trace emitter (L6) includes timestamps in `trace.jsonl` and DB
- Would cause schema mismatch when deserializing traces

**Fix**:
```python
class TraceEvent(BaseModel):
    idx: int
    agent: str
    type: str
    data: dict
    ts: str | None = Field(None, description="ISO 8601 timestamp (excluded from hashing)")
    # NOTE: ts/timestamp excluded from hashing (see PHASE0_HASHING_RULES.md)
```

**Impact**:
- ✅ TraceEvent now matches actual system output
- ✅ `ts` field already excluded in `EXCLUDED_TIMESTAMP_FIELDS` constant
- ✅ No breaking changes - field is optional

---

### 2. ✅ Story.flow Should Be `list[str]`, Not `str`

**Problem**:
- Contract used `flow: str` (single string)
- System standards use `flow: string[]` (list of steps)
- Would cause normalization issues and schema drift

**Fix**:
```python
class Story(BaseModel):
    # ... other fields ...
    flow: list[str] = Field(..., description="Step-by-step flow (ordered list of steps)")
    
    def normalize(self) -> "Story":
        return Story(
            # ... other fields ...
            flow=[step.strip() for step in self.flow],  # Preserve order, strip whitespace
        )
```

**Example**:
```python
# Before (wrong)
story = Story(
    flow="1. Select doctor\n2. Choose slot\n3. Confirm"
)

# After (correct)
story = Story(
    flow=["Select doctor", "Choose slot", "Confirm"]
)
```

**Impact**:
- ⚠️ **BREAKING**: Any code creating Story objects must use list format
- ✅ Matches L0/L5 multi-step flow format
- ✅ Enables deterministic normalization
- ✅ Aligns with BusinessAnalyst prompt (already specifies numbered flow)

---

### 3. ✅ `compute_prompts_version()` Not Recursive

**Problem**:
- Used `glob("*.md")` - only finds files in top-level directory
- If prompts organized in subfolders, they'd be excluded from hash
- Would make `prompts_version` unreliable

**Fix**:
```python
def compute_prompts_version(prompts_dir: Path) -> str:
    # Collect files recursively in deterministic order
    files = sorted(prompts_dir.rglob("*.md"))  # Recursive glob
    files += sorted(prompts_dir.rglob("*.json"))
    
    # ... rest of function
```

**Future Organization Supported**:
```
prompts/v1/
├── agents/
│   ├── system_analyst.md
│   └── business_analyst.md
├── policies/
│   └── policy.json
└── README.md  ← All files included in hash
```

**Impact**:
- ✅ Future-proofs for better organization
- ✅ Hash remains stable for current flat structure
- ✅ No breaking changes - still works with current layout

---

## Verification

**Contracts Updated**:
```powershell
# Check contracts syntax
cd apps/api
.venv\Scripts\python.exe -c "from maf.state import TraceEvent, Story; print('✅ Contracts valid')"
```

**Prompts Hash Unchanged**:
```powershell
cd apps/api
.venv\Scripts\python.exe compute_prompts_version.py
# Output: ed9a3d349799681e91359f5f36d5db40e4cc489f6d7a82c0d0b2889586de491c
# ✅ Same hash - prompts content unchanged
```

**Test Story Creation**:
```python
from maf.state import Story

# New format
story = Story(
    id="story-001",
    journey="OPD",
    persona="Patient",
    title="Book appointment",
    story="As a Patient, I want to book...",
    objective="Enable appointment booking",
    flow=["Select doctor", "Choose slot", "Confirm"],  # ← List format
    ac=["AC1", "AC2", "AC3"],
    tags=["appointment"]
)

# ✅ Valid
```

---

## Migration Guide

### For Story Objects

**Old Code** (will break):
```python
story = Story(
    flow="1. Step one\n2. Step two\n3. Step three"  # ❌ str
)
```

**New Code** (correct):
```python
story = Story(
    flow=["Step one", "Step two", "Step three"]  # ✅ list[str]
)
```

### For Prompts

No migration needed:
- BusinessAnalyst prompt already outputs numbered flows
- Parsing logic should split on newlines: `flow.split('\n')` → `list[str]`

---

## Decision Log Entry

**Decision ID**: D-009  
**Date**: 2026-02-01  
**Status**: ✅ Approved and Applied  
**Logged in**: [`docs/maf/DECISIONS.md`](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/docs/maf/DECISIONS.md)

---

## Summary

✅ **All 3 fixes applied**  
✅ **prompts_version unchanged** (`ed9a3d34...86de491c`)  
✅ **Contracts now match actual system**  
✅ **Ready for Phase 1**

**Next**: Phase 1 — MAF agents, tools, and workflow graph
