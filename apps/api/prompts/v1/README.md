# Prompts v1 — Agent Instructions

This directory contains agent prompts for the MAF-integrated AIMARES pipeline.

## Version
**v1.0** — Initial prompts for Phase 0 (2026-02-01)

## Files

### Agent Prompts
- **`system_analyst.md`** — SystemAnalyst agent (generates ContextPack from brief)
- **`business_analyst.md`** — BusinessAnalyst agent (generates user stories)
- **`validator.md`** — ValidatorAgent (L4 quality validation) — **TODO: Phase 1**
- **`gap.md`** — GapFinderAgent (L4 coverage analysis) — **TODO: Phase 1**
- **`uiux.md`** — UIUXAnalyst (screen flows) — **TODO: Phase 1**
- **`leaddev.md`** — LeadDeveloper (API specs) — **TODO: Phase 1**

### Shared Config
- **`policy.json`** — Shared policies, constraints, and thresholds
- **`README.md`** — This file

## How to Use

### Load a Prompt
```python
from pathlib import Path

def load_prompt(agent: str, version: str = "v1") -> str:
    """Load agent prompt content."""
    path = Path(f"apps/api/prompts/{version}/{agent}.md")
    return path.read_text(encoding="utf-8")

# Example
system_analyst_prompt = load_prompt("system_analyst")
```

### Load Policy
```python
import json
from pathlib import Path

def load_policy(version: str = "v1") -> dict:
    """Load policy configuration."""
    path = Path(f"apps/api/prompts/{version}/policy.json")
    return json.loads(path.read_text(encoding="utf-8"))

# Example
policy = load_policy()
print(policy["guardrails"]["max_stories"])  # 10
```

## Rules

### DO
✅ Keep prompts concise and structured  
✅ Use markdown headings for sections  
✅ Provide JSON schema examples in `## Outputs`  
✅ Include few-shot examples where helpful  
✅ Reference `policy.json` for shared constraints  

### DON'T
❌ Inline prompts in Python code  
❌ Use dynamic prompt generation (breaks versioning)  
❌ Include timestamps or run-specific data in prompts  
❌ Hard-code API keys or secrets in prompts  

## Versioning

### When to Create v2
Create a new version when:
- ✅ Agent instructions change (e.g., add new quality criteria)
- ✅ JSON schema changes (e.g., add new required field)
- ✅ Guardrails change (e.g., increase max_stories from 10 to 15)
- ❌ **NOT** for typo fixes or clarifications (update in-place, document in DECISIONS.md)

### Migration Path
1. Copy `v1/` → `v2/`
2. Make changes in `v2/`
3. Update RunConfig to point to `v2`
4. Run golden tests to verify determinism within `v2`
5. Document change in `docs/maf/DECISIONS.md`

## Computing prompts_version

See `apps/api/maf/state/hashing.py` for implementation.

```python
from maf.state.hashing import compute_prompts_version
from pathlib import Path

prompts_dir = Path("apps/api/prompts/v1")
version_hash = compute_prompts_version(prompts_dir)
print(f"prompts_version: {version_hash}")
```

## Changelog

### v1.0 (2026-02-01)
- Initial prompts for Phase 0
  - `system_analyst.md` — ContextPack generation
  - `business_analyst.md` — Story generation
  - `policy.json` — Shared constraints
- Placeholders for Phase 1 agents (validator, gap, uiux, leaddev)

---

**Status**: ✅ Active  
**Last Updated**: 2026-02-01
