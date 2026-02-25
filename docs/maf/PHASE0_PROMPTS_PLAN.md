# Phase 0: Prompts Versioning Plan v1

**Purpose**: Define the structure and versioning strategy for agent prompts to enable deterministic `prompts_version` hashing.

---

## 🎯 Goals

1. **Version Control**: Every prompt change creates a new `prompts_version` hash
2. **Auditability**: Historical prompts are preserved and traceable
3. **Separation of Concerns**: Prompts are separate from code (not inline)
4. **Testability**: Prompts can be tested independently

---

## 📁 Directory Structure

```
apps/api/prompts/
├── v1/                              # Version 1 prompts (current)
│   ├── system_analyst.md            # SystemAnalyst agent prompt
│   ├── business_analyst.md          # BusinessAnalyst agent prompt
│   ├── uiux.md                      # UIUXAnalyst agent prompt
│   ├── leaddev.md                   # LeadDeveloper agent prompt
│   ├── validator.md                 # ValidatorAgent agent prompt
│   ├── gap.md                       # GapFinderAgent agent prompt
│   ├── policy.json                  # Shared policies and constraints
│   └── README.md                    # Version 1 documentation
│
├── v2/                              # Version 2 (future, if prompts change)
│   └── ...
│
└── README.md                        # Prompt versioning guide
```

---

## 📝 Prompt File Format

### Agent Prompt Structure (Markdown)

Each agent prompt file follows this template:

```markdown
# {AgentName} — Agent Prompt v{version}

## Role
{Clear description of agent's role in the pipeline}

## Goal
{Primary objective of this agent}

## Inputs
{List of inputs this agent receives from previous steps}

## Outputs
{Exact JSON schema this agent must produce}

## Constraints
{Hard constraints and guardrails}

## Instructions
{Step-by-step instructions for the agent}

## Examples
{Few-shot examples showing input → output}

## Quality Criteria
{How to evaluate if output is good}
```

---

### Policy File (JSON)

**File**: `policy.json`

**Purpose**: Shared policies and constraints referenced by all agents

```json
{
  "determinism": {
    "temperature": 0.0,
    "top_p": 0.3,
    "seed": 42
  },
  "output_format": {
    "type": "json",
    "strict": true,
    "allow_markdown": false
  },
  "guardrails": {
    "max_stories": 10,
    "max_ac_per_story": 6,
    "max_iterations": 2
  },
  "thresholds": {
    "invest_min": 4.3,
    "iso_min": 3.5,
    "coverage_min": 0.7
  },
  "story_format": {
    "id_pattern": "story-\\\\d{3}",
    "required_fields": ["id", "journey", "persona", "title", "story", "objective", "flow", "ac"],
    "tags_max": 5
  }
}
```

---

## 🔄 Versioning Strategy

### When to Create v2

Create a new version when:
- ✅ Agent instructions change (e.g., add new quality criteria)
- ✅ JSON schema changes (e.g., add new required field)
- ✅ Guardrails change (e.g., increase max_stories from 10 to 15)
- ❌ **NOT** for typo fixes or clarifications (update in-place, document in DECISIONS.md)

### Migration Path

1. **Copy v1/ → v2/**
2. **Make changes in v2/**
3. **Update RunConfig** to point to v2
4. **Run golden tests** to verify determinism within v2
5. **Document change** in `DECISIONS.md`

---

## 🔐 Computing `prompts_version`

### Algorithm

```python
from pathlib import Path
import hashlib

def compute_prompts_version(version: str = "v1") -> str:
    """
    Compute SHA-256 hash of all prompt files in deterministic order.
    
    Args:
        version: Prompt version directory (e.g., "v1", "v2")
    
    Returns:
        SHA-256 hex digest
    """
    prompts_dir = Path(f"apps/api/prompts/{version}")
    
    # Get all files in deterministic order (alphabetical)
    files = sorted(prompts_dir.glob("*.md"))
    files += sorted(prompts_dir.glob("*.json"))
    
    # Concatenate all file contents
    combined = b""
    for file in files:
        with open(file, 'rb') as f:
            combined += f.read()
    
    # Return SHA-256 hash
    return hashlib.sha256(combined).hexdigest()
```

### Example Output

```python
compute_prompts_version("v1")
# "7a3b9c2d5e1f4a6b8c0d9e3f5a7b1c2d4e6f8a0b2c4d6e8f0a1b3c5d7e9f1a3b"
```

---

## 📄 Individual Prompt Templates

### 1. system_analyst.md

**Role**: Analyze brief and generate ContextPack (goals, personas, journeys, assumptions, risks)

**Key Sections**:
- **Inputs**: Brief, DomainPack, AgentKit, RagHits
- **Outputs**: ContextPack JSON schema
- **Instructions**: 
  1. Identify system goals
  2. Identify user personas
  3. Map user journeys
  4. List assumptions
  5. Identify technical risks

---

### 2. business_analyst.md

**Role**: Generate user stories from ContextPack

**Key Sections**:
- **Inputs**: ContextPack, DomainPack
- **Outputs**: StorySet (list of Story objects)
- **Constraints**:
  - Max 10 stories
  - INVEST-compliant
  - Max 6 acceptance criteria per story
- **Instructions**:
  1. For each journey in ContextPack
  2. For each persona interaction
  3. Generate story with title, objective, flow, AC

---

### 3. uiux.md

**Role**: Generate UI/UX requirements (screen flows, interactions)

**Status**: 📦 **Planned for Phase 1**

---

### 4. leaddev.md

**Role**: Generate API specifications and data models

**Status**: 📦 **Planned for Phase 1**

---

### 5. validator.md

**Role**: Validate stories with INVEST/ISO scoring

**Key Sections**:
- **Inputs**: StorySet, ContextPack
- **Outputs**: QualityReport JSON
- **Thresholds**: From policy.json

---

### 6. gap.md

**Role**: Identify coverage gaps and suggest improvements

**Key Sections**:
- **Inputs**: StorySet, QualityReport, DomainPack
- **Outputs**: GapReport JSON

---

## 🧪 Testing Prompts

### Golden Prompt Test

**Test**: Same prompt → same agent output (given same input + config)

```python
def test_prompts_deterministic():
    # Load SystemAnalyst prompt
    prompt = load_prompt("v1", "system_analyst")
    
    # Run agent twice with same inputs
    output1 = run_agent(prompt, brief=test_brief, config=test_config)
    output2 = run_agent(prompt, brief=test_brief, config=test_config)
    
    # Outputs should be identical (excluding timestamps)
    assert canonicalize(output1) == canonicalize(output2)
```

---

### Prompt Completeness Test

**Test**: Prompt includes all required sections

```python
def test_prompt_completeness():
    required_sections = [
        "## Role",
        "## Goal",
        "## Inputs",
        "## Outputs",
        "## Instructions"
    ]
    
    prompt = load_prompt("v1", "system_analyst")
    
    for section in required_sections:
        assert section in prompt
```

---

## 📊 Prompt Change Log

### v1 Baseline (2026-02-01)

**Created**:
- `system_analyst.md` - Initial version
- `business_analyst.md` - Initial version
- `policy.json` - Initial constraints

**Hash**: `7a3b9c2d5e1f...` *(to be computed after creation)*

---

## 🚀 Implementation Steps (Phase 0.8)

### Step 1: Create Directory
```powershell
cd apps/api
mkdir prompts\v1
```

### Step 2: Create Agent Prompts
- [ ] `system_analyst.md`
- [ ] `business_analyst.md`
- [ ] `validator.md` (L4 integrated)
- [ ] `gap.md` (L4 integrated)
- [ ] `uiux.md` (placeholder for Phase 1)
- [ ] `leaddev.md` (placeholder for Phase 1)

### Step 3: Create Policy File
- [ ] `policy.json` with constraints

### Step 4: Create README
- [ ] `README.md` explaining prompt usage

### Step 5: Implement Loader
```python
# apps/api/maf/prompts/loader.py

def load_prompt(version: str, agent: str) -> str:
    """Load prompt file content."""
    path = Path(f"apps/api/prompts/{version}/{agent}.md")
    return path.read_text(encoding="utf-8")

def load_policy(version: str) -> dict:
    """Load policy JSON."""
    path = Path(f"apps/api/prompts/{version}/policy.json")
    return json.loads(path.read_text(encoding="utf-8"))
```

### Step 6: Compute Initial Hash
```python
initial_hash = compute_prompts_version("v1")
print(f"prompts_version (v1): {initial_hash}")
# Store in DECISIONS.md
```

---

## 📝 Rules

### DO
- ✅ Keep prompts concise and structured
- ✅ Use markdown headings for sections
- ✅ Provide JSON schema examples in `## Outputs`
- ✅ Include few-shot examples where helpful
- ✅ Reference policy.json for shared constraints

### DON'T
- ❌ Inline prompts in Python code
- ❌ Use dynamic prompt generation (breaks versioning)
- ❌ Include timestamps or run-specific data in prompts
- ❌ Hard-code API keys or secrets in prompts

---

## 📝 Version History

| Version | Date | Changes |
|---------|------|---------|
| v1.0 | 2026-02-01 | Initial prompts plan for MAF integration Phase 0 |

---

**Status**: ✅ **FROZEN** - Do not modify without updating `DECISIONS.md`
